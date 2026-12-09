"""Texto de una candidatura: marcadores, cifras, cambios y reglas de estilo."""

import re
from collections.abc import Iterable, Mapping

EMAIL_MARKER = "{EMAIL}"
PHONE_MARKER = "{TELEFONO}"

STYLE_RULES: tuple[str, ...] = (
    "Escribe en español natural, en primera persona y con frases cortas.",
    "Evita los rastros de IA: sin fórmulas hechas, sin adjetivos vacíos, sin "
    "listas de tres elementos por costumbre y sin guiones largos.",
    "Cuenta hechos concretos del CV y del perfil; no exageres ni rellenes.",
    "No repitas el texto del CV en la carta.",
)

_FIGURE = re.compile(r"\d+(?:[.,]\d+)*")


def fill_placeholders(text: str, values: Mapping[str, str]) -> str:
    """Sustituye cada marcador por su valor. No falla si el texto no lo trae."""
    for marker, value in values.items():
        text = text.replace(marker, value)
    return text


def restore_placeholders(text: str, values: Mapping[str, str]) -> str:
    """Inversa de `fill_placeholders`: devuelve el marcador donde está el valor."""
    for marker, value in values.items():
        if value:
            text = text.replace(value, marker)
    return text


def _figures(text: str) -> set[str]:
    return {match.rstrip(".,") for match in _FIGURE.findall(text)}


def find_unsupported_figures(text: str, sources: Iterable[str]) -> tuple[str, ...]:
    """Años y cifras del texto que no aparecen en ninguna fuente, sin repetir."""
    supported: set[str] = set()
    for source in sources:
        supported |= _figures(source)
    found: list[str] = []
    for match in _FIGURE.findall(text):
        figure = match.rstrip(".,")
        if figure not in supported and figure not in found:
            found.append(figure)
    return tuple(found)


def has_changes(draft: str, final: str) -> bool:
    """Compara sin espacios sobrantes."""
    return " ".join(draft.split()) != " ".join(final.split())
