"""DOCX reales en `tmp_path`: lectura, relleno de marcadores y escritura."""

from pathlib import Path

import pytest
from docx import Document

from job_helper.application.application_files import (
    ApplicationFilesError,
    ApplicationTexts,
)
from job_helper.application.cv_source import CvSourceError
from job_helper.infrastructure.documents.docx_application_files import (
    DocxApplicationFiles,
)
from job_helper.infrastructure.documents.docx_cv_source import DocxCvSource

CV_PARAGRAPHS = ("Ana Ficticia", "{EMAIL} | {TELEFONO}", "", "Python y SQL")
SECRET = "SECRETO-CONTENIDO-123"


def make_cv(path: Path, paragraphs: tuple[str, ...] = CV_PARAGRAPHS) -> Path:
    document = Document()
    for index, text in enumerate(paragraphs):
        paragraph = document.add_paragraph()
        if text:
            run = paragraph.add_run(text)
            run.bold = index == 0
    document.save(str(path))
    return path


def texts(cv: tuple[str, ...], letter: tuple[str, ...] = ("Hola", "Adiós")):
    return ApplicationTexts(cv=cv, letter=letter)


@pytest.fixture
def files(tmp_path: Path) -> DocxApplicationFiles:
    template = make_cv(tmp_path / "cv.docx")
    return DocxApplicationFiles(tmp_path / "output", template)


def test_cv_source_reads_paragraphs_in_order(tmp_path: Path) -> None:
    cv = DocxCvSource(make_cv(tmp_path / "cv.docx")).read()
    assert cv.paragraphs == CV_PARAGRAPHS


def test_cv_source_missing_and_corrupt_have_fixed_message(tmp_path: Path) -> None:
    with pytest.raises(CvSourceError) as missing:
        DocxCvSource(tmp_path / "cv.docx").read()
    assert missing.value.__cause__ is None

    bad = tmp_path / "bad.docx"
    bad.write_text(SECRET, encoding="utf-8")
    with pytest.raises(CvSourceError) as corrupt:
        DocxCvSource(bad).read()
    assert corrupt.value.__cause__ is None
    assert SECRET not in str(corrupt.value)
    assert "bad.docx" in str(corrupt.value)


def test_cv_keeps_paragraph_structure(
    files: DocxApplicationFiles, tmp_path: Path
) -> None:
    new = ("Ana Ficticia", "ana@example.com | 600000000", "", "Python, SQL y dbt")
    files.write("123", texts(new), texts(CV_PARAGRAPHS))

    final = Document(str(tmp_path / "output" / "123" / "cv.docx"))
    assert tuple(p.text for p in final.paragraphs) == new
    assert final.paragraphs[0].runs[0].bold is True
    assert len(final.paragraphs) == len(CV_PARAGRAPHS)
    # La plantilla base no cambia.
    original = Document(str(tmp_path / "cv.docx"))
    assert tuple(p.text for p in original.paragraphs) == CV_PARAGRAPHS


def test_write_creates_letter_and_drafts_with_placeholders(
    files: DocxApplicationFiles, tmp_path: Path
) -> None:
    final = texts(("a", "b", "", "d"), ("Carta uno", "Carta dos"))
    drafts = texts(("a", "{EMAIL}", "", "d"), ("Carta {TELEFONO}", "dos"))
    files.write("123", final, drafts)

    folder = tmp_path / "output" / "123"
    assert sorted(p.name for p in folder.iterdir()) == [
        "cover_letter.docx",
        "cv.docx",
        "drafts.json",
    ]
    assert files.exists("123")
    assert files.read_drafts("123") == drafts
    assert files.read_final("123") == final


def test_read_final_reflects_manual_edit(
    files: DocxApplicationFiles, tmp_path: Path
) -> None:
    files.write("9", texts(("a", "b", "", "d")), texts(("a", "b", "", "d")))
    letter_path = tmp_path / "output" / "9" / "cover_letter.docx"
    edited = Document()
    edited.add_paragraph("Editada a mano")
    edited.save(str(letter_path))

    assert files.read_final("9").letter == ("Editada a mano",)


def test_write_replaces_existing_and_leaves_no_staging(
    files: DocxApplicationFiles, tmp_path: Path
) -> None:
    files.write("1", texts(("a", "b", "", "d"), ("x",)), texts(("a", "b", "", "d")))
    files.write("1", texts(("e", "f", "", "h"), ("y",)), texts(("e", "f", "", "h")))

    assert files.read_final("1").letter == ("y",)
    assert [p.name for p in (tmp_path / "output").iterdir()] == ["1"]


def test_failed_write_keeps_previous_documents_and_no_partials(
    files: DocxApplicationFiles, tmp_path: Path
) -> None:
    ok = texts(("a", "b", "", "d"), ("x",))
    files.write("1", ok, ok)

    # Número de párrafos distinto: falla antes de tocar la carpeta final.
    with pytest.raises(ApplicationFilesError) as caught:
        files.write("1", texts(("solo uno",)), ok)
    assert caught.value.__cause__ is None
    assert files.read_final("1").letter == ("x",)
    assert [p.name for p in (tmp_path / "output").iterdir()] == ["1"]

    with pytest.raises(ApplicationFilesError):
        files.write("2", texts(("solo uno",)), ok)
    assert [p.name for p in (tmp_path / "output").iterdir()] == ["1"]


def test_missing_template_fails_with_fixed_message(tmp_path: Path) -> None:
    files = DocxApplicationFiles(tmp_path / "output", tmp_path / "no.docx")
    with pytest.raises(ApplicationFilesError) as caught:
        files.write("1", texts(("a",)), texts(("a",)))
    assert "no.docx" in str(caught.value)
    assert not (tmp_path / "output" / "1").exists()


@pytest.mark.parametrize("bad_id", ["", "../x", "a/b", "/abs", "..", "."])
def test_invalid_external_id_is_rejected(
    files: DocxApplicationFiles, bad_id: str, tmp_path: Path
) -> None:
    ok = texts(("a", "b", "", "d"))
    for action in (
        lambda: files.exists(bad_id),
        lambda: files.write(bad_id, ok, ok),
        lambda: files.read_drafts(bad_id),
        lambda: files.read_final(bad_id),
    ):
        with pytest.raises(ApplicationFilesError) as caught:
            action()
        assert caught.value.__cause__ is None
    assert not (tmp_path / "x").exists()


def test_reads_fail_when_missing_or_corrupt(
    files: DocxApplicationFiles, tmp_path: Path
) -> None:
    assert not files.exists("7")
    with pytest.raises(ApplicationFilesError):
        files.read_drafts("7")
    with pytest.raises(ApplicationFilesError):
        files.read_final("7")

    ok = texts(("a", "b", "", "d"))
    files.write("7", ok, ok)
    folder = tmp_path / "output" / "7"
    (folder / "drafts.json").write_text(f'{{"cv": [1], "x": "{SECRET}"}}')
    with pytest.raises(ApplicationFilesError) as drafts:
        files.read_drafts("7")
    assert drafts.value.__cause__ is None
    assert SECRET not in str(drafts.value)

    (folder / "cv.docx").write_text(SECRET, encoding="utf-8")
    with pytest.raises(ApplicationFilesError) as final:
        files.read_final("7")
    assert final.value.__cause__ is None
    assert SECRET not in str(final.value)


def test_tables_headers_and_footers_are_filled_locally(tmp_path: Path) -> None:
    document = Document()
    document.add_paragraph("Cuerpo {EMAIL}")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Tabla {TELEFONO}"
    document.sections[0].header.paragraphs[0].text = "Cabecera {EMAIL}"
    document.sections[0].footer.paragraphs[0].text = "Pie {TELEFONO}"
    path = tmp_path / "cv.docx"
    document.save(str(path))
    values = {"{EMAIL}": "ana@example.com", "{TELEFONO}": "600000000"}

    assert DocxCvSource(path).read().paragraphs == ("Cuerpo {EMAIL}",)

    files = DocxApplicationFiles(tmp_path / "output", path, values)
    unfilled = files.write(
        "1", texts(("Cuerpo ana@example.com",)), texts(("Cuerpo {EMAIL}",))
    )
    final = Document(str(tmp_path / "output" / "1" / "cv.docx"))
    assert unfilled is False
    assert final.paragraphs[0].text == "Cuerpo ana@example.com"
    assert final.tables[0].cell(0, 0).text == "Tabla 600000000"
    assert final.sections[0].header.paragraphs[0].text == "Cabecera ana@example.com"
    assert final.sections[0].footer.paragraphs[0].text == "Pie 600000000"


def test_unfilled_marker_is_reported(tmp_path: Path) -> None:
    document = Document()
    document.add_paragraph("Cuerpo")
    document.add_table(rows=1, cols=1).cell(0, 0).text = "Tabla {EMAIL}"
    path = tmp_path / "cv.docx"
    document.save(str(path))

    files = DocxApplicationFiles(
        tmp_path / "output", path, {"{TELEFONO}": "6", "{EMAIL}": "a{TELEFONO}"}
    )

    assert files.write("1", texts(("Cuerpo",)), texts(("Cuerpo",))) is True


def test_nested_table_markers_are_filled_and_reported(tmp_path: Path) -> None:
    document = Document()
    document.add_paragraph("Cuerpo")
    outer = document.add_table(rows=1, cols=1)
    inner = outer.cell(0, 0).add_table(rows=1, cols=2)
    inner.cell(0, 0).text = "Anidada {EMAIL}"
    inner.cell(0, 1).text = "Otra {TELEFONO}"
    path = tmp_path / "cv.docx"
    document.save(str(path))

    full = DocxApplicationFiles(
        tmp_path / "out1", path, {"{EMAIL}": "a@b.c", "{TELEFONO}": "600"}
    )
    assert full.write("1", texts(("Cuerpo",)), texts(("Cuerpo",))) is False
    result = Document(str(tmp_path / "out1" / "1" / "cv.docx"))
    nested = result.tables[0].cell(0, 0).tables[0]
    assert nested.cell(0, 0).text == "Anidada a@b.c"
    assert nested.cell(0, 1).text == "Otra 600"

    partial = DocxApplicationFiles(
        tmp_path / "out2", path, {"{TELEFONO}": "6", "{EMAIL}": "a{TELEFONO}"}
    )
    assert partial.write("1", texts(("Cuerpo",)), texts(("Cuerpo",))) is True


@pytest.mark.parametrize("bad_id", ["..", "."])
def test_dot_ids_delete_nothing_outside_output(
    files: DocxApplicationFiles, bad_id: str, tmp_path: Path
) -> None:
    ok = texts(("a", "b", "", "d"))
    files.write("1", ok, ok)
    sentinel = tmp_path / "sentinel.txt"
    sentinel.write_text("x")
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))

    with pytest.raises(ApplicationFilesError):
        files.write(bad_id, ok, ok)

    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before
