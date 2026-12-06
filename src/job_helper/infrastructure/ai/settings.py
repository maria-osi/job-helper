"""Ajustes de Groq y, para la memoria semántica, de Qdrant y Ollama.

Los errores nombran la variable o el campo, nunca su valor: la clave es un
secreto. Este módulo no lee el entorno por sí mismo ni abre red.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_QDRANT_URL = "http://127.0.0.1:6334"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434/v1"
EMBEDDING_MODEL = "qwen3-embedding:0.6b"
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})


class AiConfigError(Exception):
    """Configuración no válida. `field` es la variable o el campo afectado."""

    def __init__(self, field: str) -> None:
        super().__init__(f"Configuración de IA no válida: {field}.")
        self.field = field


@dataclass(frozen=True, slots=True, kw_only=True)
class AiSettings:
    api_key: str = field(repr=False)
    chat_model: str
    qdrant_url: str = DEFAULT_QDRANT_URL
    ollama_url: str = DEFAULT_OLLAMA_URL


def load_ai_settings(env: Mapping[str, str]) -> AiSettings:
    """Construye los ajustes con el mapa que recibe, sin validarlos."""
    return AiSettings(
        api_key=env.get("AI_API_KEY", ""),
        chat_model=env.get("AI_CHAT_MODEL", ""),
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


def _is_loopback_url(value: str) -> bool:
    """URL HTTP con puerto explícito hacia este ordenador."""
    url = _http_url(value)
    return url is not None and url[1] is not None and url[0] in _LOOPBACK_HOSTS


def validate_groq_settings(settings: AiSettings) -> None:
    """Lanza `AiConfigError` con la primera variable de Groq vacía."""
    if not settings.api_key.strip():
        raise AiConfigError("AI_API_KEY")
    if not settings.chat_model.strip():
        raise AiConfigError("AI_CHAT_MODEL")


def validate_ai_settings(settings: AiSettings, data_dir: Path) -> None:
    """Lanza `AiConfigError` con el primer campo no válido."""
    validate_groq_settings(settings)
    if not _is_loopback_url(settings.qdrant_url):
        raise AiConfigError("qdrant_url")
    if not _is_loopback_url(settings.ollama_url):
        raise AiConfigError("ollama_url")
    if not str(data_dir).strip() or data_dir.is_file():
        raise AiConfigError("data_dir")
