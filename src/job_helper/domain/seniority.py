"""Nivel de seniority de una oferta y de las preferencias."""

from enum import StrEnum

from .text_match import contains_term


class Seniority(StrEnum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"


_WORDS: tuple[tuple[Seniority, tuple[str, ...]], ...] = (
    (Seniority.JUNIOR, ("junior", "jr")),
    (Seniority.MID, ("mid",)),
    (Seniority.SENIOR, ("senior", "sr")),
)


def detect_seniority(text: str) -> Seniority | None:
    """Reconoce el nivel por palabras completas; `None` si el texto no lo dice."""
    for level, words in _WORDS:
        if any(contains_term(text, word) for word in words):
            return level
    return None
