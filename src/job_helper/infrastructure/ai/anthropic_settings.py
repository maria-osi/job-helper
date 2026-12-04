"""Ajustes de Claude (API de Anthropic) para el chatbot de ofertas.

Los errores nombran la variable, nunca su valor: la clave es un secreto. Este
módulo no lee el entorno por sí mismo ni abre red. El modelo no tiene valor por
defecto: lo elige la persona en `ANTHROPIC_MODEL`.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field


class AnthropicConfigError(Exception):
    """Configuración no válida. `field` es la variable afectada."""

    def __init__(self, field: str) -> None:
        super().__init__(f"Configuración de Claude no válida: {field}.")
        self.field = field


@dataclass(frozen=True, slots=True, kw_only=True)
class AnthropicSettings:
    api_key: str = field(repr=False)
    model: str


def load_anthropic_settings(env: Mapping[str, str]) -> AnthropicSettings:
    """Construye los ajustes con el mapa que recibe, sin validarlos."""
    return AnthropicSettings(
        api_key=env.get("ANTHROPIC_API_KEY", ""),
        model=env.get("ANTHROPIC_MODEL", ""),
    )


def validate_anthropic_settings(settings: AnthropicSettings) -> None:
    """Lanza `AnthropicConfigError` con la primera variable vacía."""
    if not settings.api_key.strip():
        raise AnthropicConfigError("ANTHROPIC_API_KEY")
    if not settings.model.strip():
        raise AnthropicConfigError("ANTHROPIC_MODEL")
