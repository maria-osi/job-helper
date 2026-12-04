"""Términos de «Dominado» y «En aprendizaje» del perfil."""

import re
from dataclasses import dataclass

from .text_match import normalize

MASTERED_HEADING = "Dominado"
LEARNING_HEADING = "En aprendizaje"

_HEADING = re.compile(r"^\s*#{1,6}\s+(.*?)\s*#*\s*$")
_SEPARATOR = re.compile(r",|(?<!\w)y(?!\w)", re.IGNORECASE)


@dataclass(frozen=True, slots=True, kw_only=True)
class ProfileTerms:
    mastered: tuple[str, ...]
    learning: tuple[str, ...]


def _terms(lines: list[str]) -> tuple[str, ...]:
    found: list[str] = []
    for part in _SEPARATOR.split("\n".join(lines)):
        term = part.strip().strip(".;:").strip().casefold()
        if term and term not in found:
            found.append(term)
    return tuple(found)


def extract_profile_terms(profile: str) -> ProfileTerms:
    """Lee las secciones «Dominado» y «En aprendizaje» del perfil.

    Un encabezado Markdown abre sección y el siguiente la cierra. Los términos
    se separan por comas y por «y», en minúsculas. No modifica el perfil.
    """
    wanted = {
        normalize(MASTERED_HEADING): "mastered",
        normalize(LEARNING_HEADING): "learning",
    }
    sections: dict[str, list[str]] = {"mastered": [], "learning": []}
    current: str | None = None
    for line in profile.splitlines():
        heading = _HEADING.match(line)
        if heading:
            current = wanted.get(normalize(heading.group(1)))
            continue
        if current is not None:
            sections[current].append(line)
    mastered = _terms(sections["mastered"])
    learning = tuple(t for t in _terms(sections["learning"]) if t not in mastered)
    return ProfileTerms(mastered=mastered, learning=learning)
