"""Selección de los pares de voz más recientes."""

from datetime import UTC, datetime

from job_helper.domain.voice_example import (
    DocumentKind,
    VoiceExample,
    select_recent_examples,
)


def example(name: str, day: int, kind: DocumentKind) -> VoiceExample:
    return VoiceExample(
        external_id=name,
        kind=kind,
        draft="borrador",
        final="final",
        saved_at=datetime(2030, 1, day, tzinfo=UTC),
    )


def test_three_most_recent_by_kind() -> None:
    letters = [
        example(f"l{day}", day, DocumentKind.COVER_LETTER) for day in (3, 1, 5, 2, 4)
    ]
    cv = example("cv", 9, DocumentKind.CV)

    picked = select_recent_examples([*letters, cv], DocumentKind.COVER_LETTER)

    assert [e.external_id for e in picked] == ["l5", "l4", "l3"]
    assert select_recent_examples([cv], DocumentKind.COVER_LETTER) == ()
    assert select_recent_examples(letters, DocumentKind.COVER_LETTER, limit=0) == ()
