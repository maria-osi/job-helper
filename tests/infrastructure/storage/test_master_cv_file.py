"""`MasterCvFile`: entrega el cuerpo desde la primera sección `## `."""

from pathlib import Path

import pytest

from job_helper.application.cv_source import CvSourceError
from job_helper.infrastructure.storage.master_cv_file import MasterCvFile

HEADER = "# Ana Ficticia\nana@example.com | +34 600 000 000\n\n"
BODY = "## Experience\n- Built things\n\n### Sub\ntext\n"


def test_header_is_dropped(tmp_path: Path) -> None:
    path = tmp_path / "master_cv.md"
    path.write_text(HEADER + BODY, encoding="utf-8")

    text = MasterCvFile(path).read().text

    assert text == BODY
    assert "ana@example.com" not in text


def test_missing_file_names_the_file(tmp_path: Path) -> None:
    path = tmp_path / "master_cv.md"
    with pytest.raises(CvSourceError, match="master_cv.md"):
        MasterCvFile(path).read()


def test_no_sections_names_the_file_without_content(tmp_path: Path) -> None:
    path = tmp_path / "master_cv.md"
    path.write_text("# Solo cabecera SECRETO\n### no cuenta\n", encoding="utf-8")

    with pytest.raises(CvSourceError) as caught:
        MasterCvFile(path).read()

    assert "master_cv.md" in str(caught.value)
    assert "SECRETO" not in str(caught.value)


def test_unreadable_file_raises_without_cause(tmp_path: Path) -> None:
    path = tmp_path / "master_cv.md"
    path.write_bytes(b"\xff\xfe\x00## x")

    with pytest.raises(CvSourceError) as caught:
        MasterCvFile(path).read()

    assert caught.value.__cause__ is None
