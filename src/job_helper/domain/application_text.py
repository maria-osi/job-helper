"""Texto de una candidatura: marcadores, cifras, cambios y reglas de estilo."""

import difflib
import re
from collections.abc import Iterable, Mapping
from datetime import date

EMAIL_MARKER = "%%EMAIL%%"
PHONE_MARKER = "%%PHONE%%"
CONTACT_MARKER = "%%CONTACT%%"

_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

STYLE_RULES: tuple[str, ...] = (
    "Write in natural English, in the first person and with short sentences.",
    "Avoid traces of AI: no stock phrases, no empty adjectives, no lists of "
    "three items out of habit and no long dashes.",
    "Tell concrete facts from the master CV and the profile; do not exaggerate or pad.",
    "Do not repeat the CV text in the cover letter.",
    "Write plain text: no LaTeX markup and no Markdown.",
    "Claim only what the facts, the master CV, the profile and the offer support.",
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


def format_letter_date(day: date) -> str:
    """Fecha de la carta en inglés, p. ej. `10 December 2026`, sin usar el locale."""
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def changed_fragments(draft: str, final: str) -> tuple[tuple[str, str], ...]:
    """Pares (antes, después) de cada tramo de líneas que difiere; vacío sin cambios."""
    before = draft.splitlines()
    after = final.splitlines()
    matcher = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
    return tuple(
        ("\n".join(before[i1:i2]), "\n".join(after[j1:j2]))
        for tag, i1, i2, j1, j2 in matcher.get_opcodes()
        if tag != "equal"
    )
