"""Par (borrador, versión final) que enseña la voz de la persona."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class DocumentKind(StrEnum):
    CV = "cv"
    COVER_LETTER = "cover_letter"


@dataclass(frozen=True, slots=True, kw_only=True)
class VoiceExample:
    external_id: str
    kind: DocumentKind
    draft: str
    final: str
    saved_at: datetime


def select_recent_examples(
    examples: Iterable[VoiceExample], kind: DocumentKind, limit: int = 3
) -> tuple[VoiceExample, ...]:
    """Los `limit` pares más recientes de un tipo, del más reciente al más antiguo."""
    same_kind = [e for e in examples if e.kind == kind]
    same_kind.sort(key=lambda e: e.saved_at, reverse=True)
    return tuple(same_kind[: max(limit, 0)])
