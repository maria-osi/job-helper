"""Almacén JSONL de pares de voz."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from job_helper.application.correction_store import CorrectionStoreError
from job_helper.domain.voice_example import DocumentKind, VoiceExample
from job_helper.infrastructure.storage.voice_corrections_file import (
    VoiceCorrectionsFile,
)

SECRET = "SECRETO-ALMACEN-777"


def example(n: int, kind: DocumentKind = DocumentKind.CV) -> VoiceExample:
    return VoiceExample(
        external_id=str(n),
        kind=kind,
        draft=f"borrador {n} {{EMAIL}}",
        final=f"final {n}",
        saved_at=datetime(2026, 12, n),
    )


def test_absent_file_is_empty_and_not_created(tmp_path: Path) -> None:
    store = VoiceCorrectionsFile(tmp_path / "voice.jsonl")
    assert store.recent(DocumentKind.CV, 3) == ()
    assert not (tmp_path / "voice.jsonl").exists()


def test_roundtrip_and_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "voice.jsonl"
    store = VoiceCorrectionsFile(path)
    store.save(example(1))
    store.save(example(2, DocumentKind.COVER_LETTER))

    assert store.recent(DocumentKind.CV, 3) == (example(1),)
    assert store.recent(DocumentKind.COVER_LETTER, 3) == (
        example(2, DocumentKind.COVER_LETTER),
    )
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert set(json.loads(lines[0])) == {
        "external_id",
        "kind",
        "draft",
        "final",
        "saved_at",
    }

    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"{{roto {SECRET}\n")
    with pytest.raises(CorrectionStoreError) as caught:
        store.recent(DocumentKind.CV, 3)
    assert caught.value.__cause__ is None
    assert SECRET not in str(caught.value)


def test_recent_returns_latest_first_with_limit(tmp_path: Path) -> None:
    store = VoiceCorrectionsFile(tmp_path / "voice.jsonl")
    for n in (3, 1, 5, 2, 4):
        store.save(example(n))
    recent = store.recent(DocumentKind.CV, 3)
    assert [e.external_id for e in recent] == ["5", "4", "3"]


@pytest.mark.parametrize(
    "line",
    [
        '{"external_id": 1, "kind": "cv", "draft": "a", "final": "b", '
        '"saved_at": "2026-12-01T00:00:00"}',
        '{"external_id": "1", "kind": "otro", "draft": "a", "final": "b", '
        '"saved_at": "2026-12-01T00:00:00"}',
        '{"external_id": "1", "kind": "cv", "draft": "a", "final": "b"}',
        "[]",
    ],
)
def test_invalid_lines_raise_fixed_error(tmp_path: Path, line: str) -> None:
    path = tmp_path / "voice.jsonl"
    path.write_text(line + "\n", encoding="utf-8")
    with pytest.raises(CorrectionStoreError) as caught:
        VoiceCorrectionsFile(path).recent(DocumentKind.CV, 3)
    assert caught.value.__cause__ is None


def test_save_failure_raises_fixed_error_without_cause(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text(SECRET, encoding="utf-8")
    store = VoiceCorrectionsFile(blocker / "voice.jsonl")
    with pytest.raises(CorrectionStoreError) as caught:
        store.save(example(1))
    assert caught.value.__cause__ is None
    assert str(tmp_path) not in str(caught.value)
    assert SECRET not in str(caught.value)
