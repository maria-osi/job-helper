"""Memoria semántica y su conservación sobre Mem0 y Qdrant.

Importar este módulo no crea ficheros ni carga `mem0`. Mem0 se llama sin
inferencia: solo guarda el texto y calcula su embedding. A la API solo van el
perfil y el título y la descripción de cada oferta. Los errores se relanzan sin
la causa encadenada, para que ninguna traza muestre la clave ni los textos.
"""

import os
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from job_helper.application.semantic_memory import (
    MemorizedOffer,
    OfferMemoryRetention,
    SemanticMemory,
    SemanticMemoryError,
    StoredOffer,
)
from job_helper.infrastructure.ai.settings import (
    EMBEDDING_MODEL,
    AiSettings,
    validate_ai_settings,
)

USER_ID = "job-helper"
COLLECTION_NAME = "job_helper"
EMBEDDING_DIMS = 1536
HISTORY_FILE_NAME = "mem0_history.db"
MEM0_DIR_NAME = "mem0"
QDRANT_DATA_DIR_NAME = "mem0-qdrant"
_LIST_LIMIT = 100_000


def build_mem0_config(settings: AiSettings, data_dir: Path) -> dict[str, Any]:
    """Configuración de Mem0, sin crear nada. Qdrant es un servidor local."""
    qdrant = urlparse(settings.qdrant_url)
    api = {"api_key": settings.api_key, "openai_base_url": settings.api_base_url}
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
                **api,
            },
        },
        "history_db_path": str(data_dir.resolve() / HISTORY_FILE_NAME),
    }


def _create_client(config: dict[str, Any], mem0_dir: Path) -> Any:
    os.environ["MEM0_TELEMETRY"] = "False"
    mem0_dir.mkdir(parents=True, exist_ok=True)
    os.environ["MEM0_DIR"] = str(mem0_dir)
    from mem0 import Memory

    return Memory.from_config(config)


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
            "linkedin_id": offer.linkedin_id,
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
        result = self._client().vector_store.list(
            filters={"user_id": USER_ID, **extra}, top_k=_LIST_LIMIT
        )
        return list(result[0] if isinstance(result, tuple) else result)

    def _ids(self, extra: dict[str, Any]) -> list[str]:
        return [str(point.id) for point in self._points(extra)]

    def _delete(self, memory_ids: tuple[str, ...]) -> None:
        """Quita el vector y las filas del historial; sin historial no falla."""
        for memory_id in memory_ids:
            self._client().vector_store.delete(vector_id=memory_id)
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
