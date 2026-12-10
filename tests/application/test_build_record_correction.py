"""Registrar correcciones: pares por documento, solo con cambios, sin contacto."""

from datetime import UTC, datetime

import pytest

from job_helper.application.application_files import (
    ApplicationContent,
    ApplicationFilesError,
    ApplicationTexts,
)
from job_helper.application.build_record_correction import build_record_correction
from job_helper.application.placeholder_values import PlaceholderValueError
from job_helper.domain.voice_example import DocumentKind, VoiceExample

EMAIL, PHONE = "ana_b%c@example.test", "600 000 000"
CONTACT = f"\\href{{mailto:{EMAIL}}}{{{EMAIL}}} | {PHONE}"
VALUES = {"%%CONTACT%%": CONTACT, "%%EMAIL%%": EMAIL, "%%PHONE%%": PHONE}
NOW = datetime(2030, 5, 1, tzinfo=UTC)
DRAFTS = ApplicationTexts(
    cv="Ana\n%%EMAIL%% | %%PHONE%%\nPython", letter="Hello.\n%%CONTACT%%\nBye."
)


class FakeFiles:
    def __init__(self, final: ApplicationTexts, error: bool = False) -> None:
        self.final = final
        self.error = error

    def exists(self, external_id: str) -> bool:
        return True

    def write(self, external_id: str, content: ApplicationContent) -> bool:
        return False

    def read_drafts(self, external_id: str) -> ApplicationTexts:
        if self.error:
            raise ApplicationFilesError("Falta cv.draft.tex.")
        return DRAFTS

    def read_final(self, external_id: str) -> ApplicationTexts:
        return self.final


class FakeStore:
    def __init__(self) -> None:
        self.saved: list[VoiceExample] = []

    def save(self, example: VoiceExample) -> None:
        self.saved.append(example)

    def recent(self, kind: DocumentKind, limit: int) -> tuple[VoiceExample, ...]:
        raise AssertionError("aprender no consulta ejemplos")


def record(final: ApplicationTexts, error: bool = False):
    store = FakeStore()
    execute = build_record_correction(
        files=FakeFiles(final, error),
        store=store,
        placeholder_values=VALUES,
        clock=lambda: NOW,
    )
    return execute, store


def test_record_saves_pair_only_with_changes() -> None:
    final = ApplicationTexts(
        cv=f"Ana\n{EMAIL} | {PHONE}\nPython",
        letter=f"Hello there.\n{CONTACT}\nBye.",
    )
    execute, store = record(final)

    recorded = execute("o1")

    assert recorded == (DocumentKind.COVER_LETTER,)
    [pair] = store.saved
    assert pair.kind is DocumentKind.COVER_LETTER
    assert pair.external_id == "o1" and pair.saved_at == NOW
    assert pair.draft == "Hello.\n%%CONTACT%%\nBye."
    assert pair.final == "Hello there.\n%%CONTACT%%\nBye."
    assert EMAIL not in repr(store.saved) and PHONE not in repr(store.saved)


def test_record_both_documents_when_both_change() -> None:
    final = ApplicationTexts(cv=f"Ana P.\n{EMAIL} | {PHONE}\nPython", letter="Other.")
    execute, store = record(final)

    assert execute("o1") == (DocumentKind.CV, DocumentKind.COVER_LETTER)
    assert len(store.saved) == 2
    assert store.saved[0].final == "Ana P.\n%%EMAIL%% | %%PHONE%%\nPython"


def test_record_nothing_without_differences() -> None:
    final = ApplicationTexts(
        cv=f"Ana\n{EMAIL} | {PHONE}\nPython", letter=f"Hello.\n{CONTACT}\n Bye. "
    )
    execute, store = record(final)

    assert execute("o1") == ()
    assert store.saved == []


def test_missing_draft_propagates_fixed_error() -> None:
    execute, store = record(DRAFTS, error=True)

    with pytest.raises(ApplicationFilesError, match="cv.draft.tex"):
        execute("o1")

    assert store.saved == []


def test_missing_placeholder_value_stops() -> None:
    store = FakeStore()
    execute = build_record_correction(
        files=FakeFiles(DRAFTS),
        store=store,
        placeholder_values={**VALUES, "%%EMAIL%%": ""},
        clock=lambda: NOW,
    )

    with pytest.raises(PlaceholderValueError, match="CV_EMAIL"):
        execute("o1")
