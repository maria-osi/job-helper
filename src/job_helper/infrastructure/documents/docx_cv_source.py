"""Lee los párrafos de `cv.docx`. Los errores nombran el fichero, no su texto."""

from pathlib import Path

from docx import Document

from job_helper.application.cv_source import CvSource, CvSourceError, CvText
from job_helper.infrastructure.documents.docx_paragraphs import (
    extra_paragraphs,
    paragraph_texts,
)


class DocxCvSource(CvSource):
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def read(self) -> CvText:
        if not self._path.is_file():
            raise CvSourceError(f"No existe el CV {self._path}.")
        try:
            document = Document(str(self._path))
            return CvText(
                paragraphs=paragraph_texts(document),
                extra_paragraphs=tuple(p.text for p in extra_paragraphs(document)),
            )
        except Exception:
            raise CvSourceError(f"No se puede leer el CV {self._path}.") from None
