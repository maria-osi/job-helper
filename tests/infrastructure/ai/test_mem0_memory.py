"""Memoria sobre Mem0 con un cliente falso: sin red, sin Qdrant."""

import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from job_helper.application.build_purge_old_offers import build_purge_old_offers
from job_helper.application.semantic_memory import MemorizedOffer, SemanticMemoryError
from job_helper.infrastructure.ai.groq_client import GROQ_API_URL
from job_helper.infrastructure.ai.mem0_memory import (
    Mem0SemanticMemory,
    build_mem0_config,
)
from job_helper.infrastructure.ai.settings import AiSettings

SETTINGS = AiSettings(api_key="k", chat_model="modelo-x")
NOW = datetime(2026, 12, 6, tzinfo=UTC)
EXPIRED = "2000-01-01T00:00:00Z"
RECENT = "2026-12-05T00:00:00Z"
NEW = "job_helper_qwen3"
LEGACY = "job_helper"


class FakeClient:
    def __init__(self) -> None:
        self.added: list[tuple[str, dict[str, Any]]] = []

    def add(self, text: str, **kwargs: Any) -> None:
        self.added.append((text, kwargs))


class FakeQdrant:
    """Colecciones en memoria. No sabe crear ni escribir: solo leer y borrar."""

    def __init__(self, collections: dict[str, dict[str, dict[str, Any]]]) -> None:
        self.collections = collections

    def collection_exists(self, collection_name: str) -> bool:
        return collection_name in self.collections

    def scroll(
        self, collection_name: str, scroll_filter: Any, limit: int, **_: Any
    ) -> tuple[list[SimpleNamespace], None]:
        wanted = {c.key: c.match.value for c in scroll_filter.must}
        found = [
            SimpleNamespace(id=point_id, payload=payload)
            for point_id, payload in self.collections[collection_name].items()
            if wanted.items() <= payload.items()
        ]
        return found[:limit], None

    def delete(self, collection_name: str, points_selector: Any) -> None:
        for point_id in points_selector.points:
            self.collections[collection_name].pop(point_id, None)


class FakeVectorStore:
    def __init__(self, client: FakeQdrant) -> None:
        self.client = client

    def list(self, filters: dict[str, Any], top_k: int) -> tuple[list[Any], None]:
        found = [
            SimpleNamespace(id=point_id, payload=payload)
            for point_id, payload in self.client.collections[NEW].items()
            if filters.items() <= payload.items()
        ]
        return found[:top_k], None

    def delete(self, vector_id: str) -> None:
        self.client.collections[NEW].pop(vector_id, None)


class FakeMem0:
    """Mem0 con la colección nueva ya creada; `add` escribe solo en ella."""

    def __init__(
        self,
        collections: dict[str, dict[str, dict[str, Any]]],
        failure: Exception | None = None,
    ) -> None:
        self.vector_store = FakeVectorStore(FakeQdrant({NEW: {}, **collections}))
        self.failure = failure

    @property
    def collections(self) -> dict[str, dict[str, dict[str, Any]]]:
        return self.vector_store.client.collections

    def add(
        self, text: str, user_id: str, metadata: dict[str, Any], infer: bool
    ) -> None:
        if self.failure is not None:
            raise self.failure
        points = self.collections[NEW]
        points[f"new-{len(points)}"] = {"user_id": user_id, "data": text, **metadata}


class FakeCatalog:
    def suppress_before(self, cutoff: datetime) -> None:
        pass


def _point(kind: str, saved_at: str | None = None, user_id: str = "job-helper"):
    payload = {"user_id": user_id, "kind": kind}
    if saved_at is not None:
        payload["saved_at"] = saved_at
    return payload


def _write_history(data_dir: Path, memory_ids: tuple[str, ...]) -> None:
    with closing(sqlite3.connect(data_dir / "mem0_history.db")) as db, db:
        db.execute("CREATE TABLE history (memory_id TEXT)")
        db.executemany("INSERT INTO history VALUES (?)", [(i,) for i in memory_ids])


def _history_ids(data_dir: Path) -> set[str]:
    with closing(sqlite3.connect(data_dir / "mem0_history.db")) as db:
        return {row[0] for row in db.execute("SELECT memory_id FROM history")}


def test_config_and_payload_without_hiring_contact(tmp_path: Path) -> None:
    config = build_mem0_config(SETTINGS, tmp_path)
    client = FakeClient()
    memory = Mem0SemanticMemory(SETTINGS, tmp_path, lambda *_: client)

    memory.save_offer(
        MemorizedOffer(
            external_id="1",
            title="Backend",
            company="Acme",
            url="https://www.linkedin.com/jobs/view/1",
            description="APIs",
            total=80,
        )
    )

    assert config["vector_store"]["config"]["port"] == 6334
    text, kwargs = client.added[0]
    assert kwargs["infer"] is False
    assert "hiring_contact" not in kwargs["metadata"]
    assert kwargs["metadata"]["saved_at"].endswith("Z")
    assert "hiring_contact" not in MemorizedOffer.__dataclass_fields__


def test_payload_keeps_linkedin_id_key_with_external_id(tmp_path: Path) -> None:
    client = FakeClient()
    memory = Mem0SemanticMemory(SETTINGS, tmp_path, lambda *_: client)

    memory.save_offer(
        MemorizedOffer(
            external_id="abc-9",
            title="Backend",
            company="Acme",
            url="https://example.com/jobs/9",
            description="APIs",
            total=80,
        )
    )

    metadata = client.added[0][1]["metadata"]
    assert metadata["linkedin_id"] == "abc-9"
    assert "external_id" not in metadata


def test_config_uses_local_ollama_embeddings(tmp_path: Path) -> None:
    settings = AiSettings(api_key="clave-externa", chat_model="modelo-x")

    config = build_mem0_config(settings, tmp_path)

    embedder = config["embedder"]
    # El proveedor `openai` de Mem0 no descarga modelos; el de `ollama`, sí.
    assert embedder["provider"] == "openai"
    assert embedder["config"]["openai_base_url"] == "http://127.0.0.1:11434/v1"
    assert embedder["config"]["model"] == "qwen3-embedding:0.6b"
    assert embedder["config"]["embedding_dims"] == 1024
    assert embedder["config"]["api_key"]
    assert "clave-externa" not in embedder["config"].values()
    store = config["vector_store"]["config"]
    assert store["collection_name"] == NEW
    assert store["embedding_model_dims"] == 1024
    # Mem0 exige un LLM: apunta a Groq, aunque sin inferencia no se llama.
    assert config["llm"]["config"]["openai_base_url"] == GROQ_API_URL
    assert config["llm"]["config"]["model"] == "modelo-x"
    assert list(tmp_path.iterdir()) == []


def test_legacy_collection_is_purged_and_not_written(tmp_path: Path) -> None:
    client = FakeMem0(
        {
            LEGACY: {
                "old-expired": _point("offer", EXPIRED),
                "old-recent": _point("offer", RECENT),
                "old-profile": _point("profile"),
                "other-user": _point("offer", EXPIRED, user_id="otra-persona"),
            }
        }
    )
    _write_history(tmp_path, ("old-expired", "old-recent", "old-profile"))
    memory = Mem0SemanticMemory(SETTINGS, tmp_path, lambda *_: client)
    purge = build_purge_old_offers(
        retention=memory, catalog=FakeCatalog(), clock=lambda: NOW
    )

    purged = purge()
    memory.save_profile("perfil nuevo")

    assert purged == 1
    assert set(client.collections[LEGACY]) == {"old-recent", "other-user"}
    assert _history_ids(tmp_path) == {"old-recent"}
    assert [p["data"] for p in client.collections[NEW].values()] == ["perfil nuevo"]


def test_new_collection_is_still_purged_next_to_legacy(tmp_path: Path) -> None:
    client = FakeMem0(
        {
            NEW: {
                "new-expired": _point("offer", EXPIRED),
                "new-recent": _point("offer", RECENT),
            },
            LEGACY: {"old-expired": _point("offer", EXPIRED)},
        }
    )
    memory = Mem0SemanticMemory(SETTINGS, tmp_path, lambda *_: client)
    purge = build_purge_old_offers(
        retention=memory, catalog=FakeCatalog(), clock=lambda: NOW
    )

    assert purge() == 2
    assert set(client.collections[NEW]) == {"new-recent"}
    assert client.collections[LEGACY] == {}


def test_without_legacy_collection_nothing_creates_it(tmp_path: Path) -> None:
    client = FakeMem0(
        {
            NEW: {
                "new-expired": _point("offer", EXPIRED),
                "new-profile": _point("profile"),
            }
        }
    )
    memory = Mem0SemanticMemory(SETTINGS, tmp_path, lambda *_: client)
    purge = build_purge_old_offers(
        retention=memory, catalog=FakeCatalog(), clock=lambda: NOW
    )

    assert purge() == 1
    memory.save_profile("perfil nuevo")

    assert set(client.collections) == {NEW}
    assert [p["data"] for p in client.collections[NEW].values()] == ["perfil nuevo"]


@pytest.mark.parametrize("operation", ["profile", "offer"])
def test_embedding_failure_is_memory_error_without_texts(
    tmp_path: Path, operation: str
) -> None:
    secret = "texto-sensible-123"
    client = FakeMem0(
        {LEGACY: {"old-profile": _point("profile")}},
        failure=ConnectionError(f"Ollama no responde: {secret}"),
    )
    memory = Mem0SemanticMemory(SETTINGS, tmp_path, lambda *_: client)
    offer = MemorizedOffer(
        external_id="1",
        title=secret,
        company="Acme",
        url="https://www.linkedin.com/jobs/view/1",
        description=secret,
        total=80,
    )

    with pytest.raises(SemanticMemoryError) as caught:
        if operation == "profile":
            memory.save_profile(secret)
        else:
            memory.save_offer(offer)

    assert secret not in str(caught.value)
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__
    # Sin copia nueva, la anterior se conserva.
    assert set(client.collections[LEGACY]) == {"old-profile"}


def test_import_creates_no_files(tmp_path: Path) -> None:
    code = (
        "import sys, job_helper.infrastructure.ai.mem0_memory;"
        "sys.exit(1 if 'mem0' in sys.modules else 0)"
    )

    result = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []
