"""`LatexApplicationFiles` con plantillas ficticias en `tmp_path`."""

from pathlib import Path

import pytest

from job_helper.application.application_files import (
    ApplicationContent,
    ApplicationFilesError,
)
from job_helper.domain.application_document import (
    CvContent,
    LetterContent,
)
from job_helper.infrastructure.documents.latex_application_files import (
    CV_DRAFT_FILE,
    CV_FILE,
    LETTER_DRAFT_FILE,
    LETTER_FILE,
    LatexApplicationFiles,
    contact_values,
)

CV_TEMPLATE = (
    "\\name{Ana Ficticia}\n%%EMAIL%% | %%PHONE%%\n%%SUMMARY%%\n"
    "%%TECHNICAL_SKILLS%%\n%%PROJECTS%%\n%%EXPERIENCE%%\n%%EDUCATION%%\n"
)
LETTER_TEMPLATE = (
    "%%CONTACT%%\n%%DATE%%\n%%COMPANY_NAME%% %%JOB_TITLE%%\n"
    "%%OPENING%%\n%%RELEVANCE%%\n%%MOTIVATION%%\nSincerely, Ana\n"
)
EMAIL = "ana_f%1@example.com"
PHONE = "+34 600 000 000"


def content(opening: str = "Hello") -> ApplicationContent:
    return ApplicationContent(
        cv=CvContent(
            summary=("Summary %%EMAIL%%",),
            skills=(),
            projects=(),
            experience=(),
            education=(),
        ),
        letter=LetterContent(opening=opening, relevance="rel", motivation="mot"),
        company_name="Acme & Sons",
        job_title="Dev_Ops",
        date_text="10 December 2026",
    )


def make(tmp_path: Path, cv: str = CV_TEMPLATE, letter: str = LETTER_TEMPLATE):
    (tmp_path / "cv_template.tex").write_text(cv, encoding="utf-8")
    (tmp_path / "letter_template.tex").write_text(letter, encoding="utf-8")
    return LatexApplicationFiles(
        tmp_path / "output",
        tmp_path / "cv_template.tex",
        tmp_path / "letter_template.tex",
        contact_values(EMAIL, PHONE),
    )


def test_contact_values_put_contact_first_and_escape() -> None:
    values = contact_values(EMAIL, PHONE)

    assert next(iter(values)) == "%%CONTACT%%"
    assert values["%%EMAIL%%"] == "ana\\_f\\%1@example.com"
    assert values["%%CONTACT%%"].startswith("\\href{mailto:ana\\_f\\%1@example.com}")


def test_write_creates_final_and_draft_files(tmp_path: Path) -> None:
    files = make(tmp_path)

    unfilled = files.write("123", content())

    folder = tmp_path / "output" / "123"
    assert sorted(p.name for p in folder.iterdir()) == sorted(
        [CV_FILE, LETTER_FILE, CV_DRAFT_FILE, LETTER_DRAFT_FILE]
    )
    assert [p.name for p in (tmp_path / "output").iterdir()] == ["123"]
    assert unfilled is False
    cv = (folder / CV_FILE).read_text(encoding="utf-8")
    letter = (folder / LETTER_FILE).read_text(encoding="utf-8")
    assert "\\name{Ana Ficticia}" in cv
    assert "%%" not in cv
    assert "ana\\_f\\%1@example.com | +34 600 000 000" in cv
    assert "Summary \\%\\%EMAIL\\%\\%" in cv
    assert "10 December 2026" in letter
    assert "Acme \\& Sons Dev\\_Ops" in letter
    assert "\\href{mailto:" in letter
    assert "Sincerely, Ana" in letter


def test_drafts_keep_contact_markers(tmp_path: Path) -> None:
    files = make(tmp_path)
    files.write("123", content())

    drafts = files.read_drafts("123")
    final = files.read_final("123")

    assert "%%EMAIL%% | %%PHONE%%" in drafts.cv
    assert "%%CONTACT%%" in drafts.letter
    assert "ana" not in drafts.cv.replace("Ana", "")
    assert EMAIL not in final.cv
    assert "Summary" in final.cv


def test_unknown_marker_is_reported(tmp_path: Path) -> None:
    files = make(tmp_path, letter=LETTER_TEMPLATE + "%%FOO%%\n")

    assert files.write("123", content()) is True


def test_missing_template_writes_nothing(tmp_path: Path) -> None:
    files = make(tmp_path)
    (tmp_path / "cv_template.tex").unlink()

    with pytest.raises(ApplicationFilesError, match="cv_template.tex"):
        files.write("123", content())
    assert not (tmp_path / "output").exists()


def test_missing_slot_names_template_and_slot(tmp_path: Path) -> None:
    files = make(tmp_path, cv=CV_TEMPLATE.replace("%%EDUCATION%%", ""))

    with pytest.raises(ApplicationFilesError) as caught:
        files.write("123", content())

    assert "cv_template.tex" in str(caught.value)
    assert "%%EDUCATION%%" in str(caught.value)
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize("external_id", ["", ".", "..", "a/b"])
def test_invalid_external_id_does_not_touch_disk(
    tmp_path: Path, external_id: str
) -> None:
    files = make(tmp_path)

    with pytest.raises(ApplicationFilesError):
        files.write(external_id, content())
    assert not (tmp_path / "output").exists()


def test_write_replaces_previous_folder(tmp_path: Path) -> None:
    files = make(tmp_path)
    files.write("123", content("First"))
    (tmp_path / "output" / "123" / "extra.txt").write_text("x")

    files.write("123", content("Second"))

    folder = tmp_path / "output" / "123"
    assert not (folder / "extra.txt").exists()
    assert "Second" in (folder / LETTER_FILE).read_text(encoding="utf-8")
    assert [p.name for p in (tmp_path / "output").iterdir()] == ["123"]


def test_exists(tmp_path: Path) -> None:
    files = make(tmp_path)
    assert files.exists("123") is False
    files.write("123", content())
    assert files.exists("123") is True


def test_failed_write_keeps_previous_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = make(tmp_path)
    files.write("123", content("First"))
    original = Path.write_text

    def boom(self: Path, *args: object, **kwargs: object) -> int:
        if self.name == LETTER_FILE:
            raise OSError("disco SECRETO")
        return original(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "write_text", boom)
    with pytest.raises(ApplicationFilesError) as caught:
        files.write("123", content("Second"))

    assert caught.value.__cause__ is None
    assert "SECRETO" not in str(caught.value)
    monkeypatch.undo()
    assert "First" in (tmp_path / "output" / "123" / LETTER_FILE).read_text(
        encoding="utf-8"
    )
    assert [p.name for p in (tmp_path / "output").iterdir()] == ["123"]


def test_reading_missing_files_names_them(tmp_path: Path) -> None:
    files = make(tmp_path)

    with pytest.raises(ApplicationFilesError, match=CV_DRAFT_FILE):
        files.read_drafts("123")
    with pytest.raises(ApplicationFilesError, match=CV_FILE):
        files.read_final("123")


def test_missing_letter_slot_names_template_and_slot(tmp_path: Path) -> None:
    files = make(tmp_path, letter=LETTER_TEMPLATE.replace("%%MOTIVATION%%", ""))

    with pytest.raises(ApplicationFilesError) as caught:
        files.write("123", content())

    assert "letter_template.tex" in str(caught.value)
    assert "%%MOTIVATION%%" in str(caught.value)
    assert not (tmp_path / "output").exists()


def test_missing_letter_template_writes_nothing(tmp_path: Path) -> None:
    files = make(tmp_path)
    (tmp_path / "letter_template.tex").unlink()

    with pytest.raises(ApplicationFilesError, match="letter_template.tex"):
        files.write("123", content())
    assert not (tmp_path / "output").exists()
