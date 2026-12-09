"""Lectura y reemplazo de párrafos de un DOCX, compartidos por los adaptadores."""

from collections.abc import Iterator, Mapping, Sequence

from docx.document import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph

from job_helper.domain.application_text import fill_placeholders


def paragraph_texts(document: DocxDocument) -> tuple[str, ...]:
    return tuple(paragraph.text for paragraph in document.paragraphs)


def replace_paragraph_texts(document: DocxDocument, texts: Sequence[str]) -> bool:
    """Reemplaza el texto párrafo a párrafo sobre el primer run, sin tocar estilos.

    Devuelve `False` si el número de párrafos no coincide con el de textos.
    """
    paragraphs = document.paragraphs
    if len(paragraphs) != len(texts):
        return False
    for paragraph, text in zip(paragraphs, texts, strict=True):
        runs = paragraph.runs
        if not runs:
            paragraph.add_run(text)
            continue
        runs[0].text = text
        for run in runs[1:]:
            run.text = ""
    return True


def _table_paragraphs(table: Table) -> Iterator[Paragraph]:
    for row in table.rows:
        for cell in row.cells:
            yield from cell.paragraphs
            for nested in cell.tables:
                yield from _table_paragraphs(nested)


def extra_paragraphs(document: DocxDocument) -> Iterator[Paragraph]:
    """Párrafos fuera del cuerpo: tablas, cabeceras y pies, con sus tablas."""
    for table in document.tables:
        yield from _table_paragraphs(table)
    for section in document.sections:
        for part in (
            section.header,
            section.first_page_header,
            section.even_page_header,
            section.footer,
            section.first_page_footer,
            section.even_page_footer,
        ):
            if part.is_linked_to_previous:
                continue
            yield from part.paragraphs
            for table in part.tables:
                yield from _table_paragraphs(table)


def fill_extra_paragraphs(document: DocxDocument, values: Mapping[str, str]) -> bool:
    """Rellena los marcadores fuera del cuerpo, en local.

    Devuelve `True` si tras rellenar queda algún marcador sin sustituir.
    """
    leftover = False
    for paragraph in extra_paragraphs(document):
        text = paragraph.text
        filled = fill_placeholders(text, values)
        if filled != text:
            runs = paragraph.runs
            runs[0].text = filled
            for run in runs[1:]:
                run.text = ""
        leftover = leftover or any(marker in filled for marker in values)
    return leftover
