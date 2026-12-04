"""Consulta estructurada sobre las ofertas guardadas y validación de su entrada."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from .errors import fail
from .text_match import normalize

MAX_QUESTION_LENGTH = 500


class Period(StrEnum):
    TODAY = "today"
    THIS_WEEK = "this_week"
    THIS_MONTH = "this_month"
    LAST_7_DAYS = "last_7_days"
    LAST_30_DAYS = "last_30_days"
    ANY = "any"


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferQuery:
    period: Period
    terms: tuple[str, ...]


def check_question(text: str) -> str:
    """Recorta la pregunta y falla si queda vacía o pasa de 500 caracteres."""
    if not isinstance(text, str):
        fail("question", "empty")
    cleaned = text.strip()
    if not cleaned:
        fail("question", "empty")
    if len(cleaned) > MAX_QUESTION_LENGTH:
        fail("question", "too_long")
    return cleaned


def _build_period(value: object) -> Period:
    if value is None:
        return Period.ANY
    if not isinstance(value, str):
        fail("query", "invalid")
    try:
        return Period(value)
    except ValueError:
        fail("query", "invalid")


def _build_terms(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list | tuple):
        fail("query", "invalid")
    terms: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            fail("query", "invalid")
        term = item.strip()
        if not term:
            fail("query", "invalid")
        key = normalize(term)
        if key not in seen:
            seen.add(key)
            terms.append(term)
    return tuple(terms)


def build_offer_query(raw: object) -> OfferQuery:
    """Valida la salida del modelo; cualquier otra forma es `query.invalid`."""
    if not isinstance(raw, Mapping) or not set(raw) <= {"period", "terms"}:
        fail("query", "invalid")
    return OfferQuery(
        period=_build_period(raw.get("period")),
        terms=_build_terms(raw.get("terms")),
    )
