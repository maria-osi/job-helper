"""Ajustes de la API de OpenCode y de Qdrant para la memoria semántica.

Los errores nombran la variable o el campo, nunca su valor: la clave es un
secreto. Este módulo no lee el entorno por sí mismo ni abre red.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_CHAT_MODEL = "opencode-go/hy4-flash"
DEFAULT_QDRANT_URL = "http://127.0.0.1:6334"
EMBEDDING_MODEL = "text-embedding-3-small"
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})


class AiConfigError(Exception):
    """Configuración no válida. `field` es la variable o el campo afectado."""

    def __init__(self, field: str) -> None:
        super().__init__(f"Configuración de IA no válida: {field}.")
        self.field = field


@dataclass(frozen=True, slots=True, kw_only=True)
class AiSettings:
    api_base_url: str
    api_key: str = field(repr=False)
    chat_model: str = DEFAULT_CHAT_MODEL
    qdrant_url: str = DEFAULT_QDRANT_URL


def load_ai_settings(env: Mapping[str, str]) -> AiSettings:
    """Construye los ajustes con el mapa que recibe, sin validarlos."""
    return AiSettings(
        api_base_url=env.get("OPENCODE_BASE_URL", ""),
        api_key=env.get("OPENCODE_API_KEY", ""),
        chat_model=env.get("OPENCODE_CHAT_MODEL") or DEFAULT_CHAT_MODEL,
    )


def _http_url(value: str) -> tuple[str, int | None] | None:
    try:
        parsed = urlparse(value)
        port = parsed.port
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    return parsed.hostname, port


def validate_ai_settings(settings: AiSettings, data_dir: Path) -> None:
    """Lanza `AiConfigError` con el primer campo no válido."""
    if _http_url(settings.api_base_url) is None:
        raise AiConfigError("OPENCODE_BASE_URL")
    if not settings.api_key.strip():
        raise AiConfigError("OPENCODE_API_KEY")
    if not settings.chat_model.strip():
        raise AiConfigError("OPENCODE_CHAT_MODEL")
    qdrant = _http_url(settings.qdrant_url)
    if qdrant is None or qdrant[1] is None or qdrant[0] not in _LOOPBACK_HOSTS:
        raise AiConfigError("qdrant_url")
    if not str(data_dir).strip() or data_dir.is_file():
        raise AiConfigError("data_dir")
