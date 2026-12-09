"""Memoria semántica y su conservación sobre Mem0 y Qdrant.

Importar este módulo no crea ficheros ni carga `mem0`. Mem0 se llama sin
inferencia: solo guarda el texto y calcula su embedding con Ollama local, así
que el perfil y las ofertas no salen del ordenador: los clientes de Qdrant y
Ollama ignoran los proxies del entorno. La colección anterior, si existe, solo
se lee y se borra. Los errores se relanzan sin la causa
encadenada, para que ninguna traza muestre la clave ni los textos.
"""

import os
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue, PointIdsList

from job_helper.application.semantic_memory import (
    MemorizedOffer,
    OfferMemoryRetention,
    SemanticMemory,
    SemanticMemoryError,
    StoredOffer,
)
from job_helper.infrastructure.ai.groq_client import GROQ_API_URL
from job_helper.infrastructure.ai.settings import (
    EMBEDDING_MODEL,
    AiSettings,
    validate_ai_settings,
)

USER_ID = "job-helper"
COLLECTION_NAME = "job_helper_qwen3"
LEGACY_COLLECTION_NAME = "job_helper"
EMBEDDING_DIMS = 1024
HISTORY_FILE_NAME = "mem0_history.db"
MEM0_DIR_NAME = "mem0"
QDRANT_DATA_DIR_NAME = "mem0-qdrant"
_LIST_LIMIT = 100_000
# El cliente compatible con OpenAI exige una clave; Ollama la ignora.
_OLLAMA_API_KEY = "ollama"


def build_mem0_config(settings: AiSettings, data_dir: Path) -> dict[str, Any]:
    """Configuración de Mem0, sin crear nada. Qdrant es un servidor local."""
    qdrant = urlparse(settings.qdrant_url)
    # Mem0 exige un LLM; sin inferencia no se llama.
    api = {"api_key": settings.api_key, "openai_base_url": GROQ_API_URL}
    return {
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "collection_name": COLLECTION_NAME,
                "embedding_model_dims": EMBEDDING_DIMS,
                "host": qdrant.hostname,
                "port": qdrant.port,
            },
        },
        "llm": {"provider": "openai", "config": {"model": settings.chat_model, **api}},
        "embedder": {
            "provider": "openai",
            "config": {
                "model": EMBEDDING_MODEL,
                "embedding_dims": EMBEDDING_DIMS,
                "api_key": _OLLAMA_API_KEY,
                "openai_base_url": settings.ollama_url,
            },
        },
        "history_db_path": str(data_dir.resolve() / HISTORY_FILE_NAME),
    }


def _create_client(config: dict[str, Any], mem0_dir: Path) -> Any:
    os.environ["MEM0_TELEMETRY"] = "False"
    mem0_dir.mkdir(parents=True, exist_ok=True)
    os.environ["MEM0_DIR"] = str(mem0_dir)
    from mem0 import Memory
    from openai import DefaultHttpxClient

    # `trust_env=False`: con `HTTP_PROXY` definido, los textos irían al proxy.
    # La comprobación de versión de Qdrant no admite esa opción: se desactiva.
    store = config["vector_store"]
    qdrant = QdrantClient(
        host=store["config"]["host"],
        port=store["config"]["port"],
        trust_env=False,
        check_compatibility=False,
    )
    memory = Memory.from_config(
        {
            **config,
            "vector_store": {**store, "config": {**store["config"], "client": qdrant}},
        }
    )
    embedder = memory.embedding_model
    embedder.client = embedder.client.with_options(
        http_client=DefaultHttpxClient(trust_env=False, follow_redirects=False)
    )
    return memory


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _parse_saved_at(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


class Mem0SemanticMemory(SemanticMemory, OfferMemoryRetention):
    def __init__(
        self,
        settings: AiSettings,
        data_dir: Path,
        client_factory: Callable[[dict[str, Any], Path], Any] = _create_client,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        validate_ai_settings(settings, data_dir)
        self._config = build_mem0_config(settings, data_dir)
        self._mem0_dir = data_dir.resolve() / MEM0_DIR_NAME
        self._history_path = Path(self._config["history_db_path"])
        self._client_factory = client_factory
        self._clock = clock
        self._client_cache: Any = None

    def _client(self) -> Any:
        if self._client_cache is None:
            try:
                self._client_cache = self._client_factory(self._config, self._mem0_dir)
            except Exception:
                raise SemanticMemoryError("No se pudo abrir la memoria.") from None
        return self._client_cache

    def save_profile(self, text: str) -> None:
        try:
            previous = tuple(self._ids({"kind": "profile"}))
            self._client().add(
                text,
                user_id=USER_ID,
                metadata={"kind": "profile"},
                infer=False,
            )
            self._delete(previous)
        except SemanticMemoryError:
            raise
        except Exception:
            raise SemanticMemoryError("No se pudo guardar el perfil.") from None

    def save_offer(self, offer: MemorizedOffer) -> None:
        text = f"{offer.title}\n\n{offer.description or ''}".strip()
        metadata = {
            "kind": "offer",
            # Se conserva la clave `linkedin_id` de los recuerdos ya guardados.
            "linkedin_id": offer.external_id,
            "title": offer.title,
            "company": offer.company,
            "url": offer.url,
            "total": offer.total,
            "saved_at": self._clock().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        try:
            self._client().add(text, user_id=USER_ID, metadata=metadata, infer=False)
        except SemanticMemoryError:
            raise
        except Exception:
            raise SemanticMemoryError("No se pudo guardar la oferta.") from None

    def list_saved_offers(self) -> tuple[StoredOffer, ...]:
        try:
            points = self._points({"kind": "offer"})
            return tuple(
                StoredOffer(
                    memory_id=str(point.id),
                    saved_at=_parse_saved_at((point.payload or {}).get("saved_at")),
                )
                for point in points
            )
        except SemanticMemoryError:
            raise
        except Exception:
            raise SemanticMemoryError("No se pudieron listar las ofertas.") from None

    def suppress(self, memory_ids: tuple[str, ...]) -> None:
        try:
            self._delete(memory_ids)
        except SemanticMemoryError:
            raise
        except Exception:
            raise SemanticMemoryError("No se pudieron suprimir las ofertas.") from None

    def _points(self, extra: dict[str, Any]) -> list[Any]:
        """Puntos de la colección actual y, si existe, de la anterior."""
        filters = {"user_id": USER_ID, **extra}
        store = self._client().vector_store
        result = store.list(filters=filters, top_k=_LIST_LIMIT)
        points = list(result[0] if isinstance(result, tuple) else result)
        if store.client.collection_exists(LEGACY_COLLECTION_NAME):
            legacy, _ = store.client.scroll(
                collection_name=LEGACY_COLLECTION_NAME,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(key=key, match=MatchValue(value=value))
                        for key, value in filters.items()
                    ]
                ),
                limit=_LIST_LIMIT,
                with_payload=True,
                with_vectors=False,
            )
            points.extend(legacy)
        return points

    def _ids(self, extra: dict[str, Any]) -> list[str]:
        return [str(point.id) for point in self._points(extra)]

    def _delete(self, memory_ids: tuple[str, ...]) -> None:
        """Quita el vector y las filas del historial; sin historial no falla."""
        if not memory_ids:
            return
        store = self._client().vector_store
        has_legacy = store.client.collection_exists(LEGACY_COLLECTION_NAME)
        for memory_id in memory_ids:
            store.delete(vector_id=memory_id)
            if has_legacy:
                store.client.delete(
                    collection_name=LEGACY_COLLECTION_NAME,
                    points_selector=PointIdsList(points=[memory_id]),
                )
            self._delete_history(memory_id)

    def _delete_history(self, memory_id: str) -> None:
        if not self._history_path.exists():
            return
        connection = sqlite3.connect(self._history_path)
        try:
            with connection:
                connection.execute(
                    "DELETE FROM history WHERE memory_id = ?", (memory_id,)
                )
        except sqlite3.OperationalError as error:
            if "no such table" not in str(error):
                raise
        finally:
            connection.close()
