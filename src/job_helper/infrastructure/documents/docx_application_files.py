"""DOCX de una candidatura en `output/<external_id>/` y sus borradores.

El CV final es una copia del CV base con el texto reemplazado párrafo a párrafo.
Los marcadores de tablas, cabeceras y pies se rellenan aquí, en local.
La carta sale de un documento vacío. Los borradores, con los marcadores sin
rellenar, van en `drafts.json` junto a los DOCX. Los errores nombran el fichero,
no su contenido, y no encadenan la causa.
"""

import json
import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path

from docx import Document

from job_helper.application.application_files import (
    ApplicationFiles,
    ApplicationFilesError,
    ApplicationTexts,
)
from job_helper.infrastructure.documents.docx_paragraphs import (
    fill_extra_paragraphs,
    paragraph_texts,
    replace_paragraph_texts,
)

CV_FILE = "cv.docx"
LETTER_FILE = "cover_letter.docx"
DRAFTS_FILE = "drafts.json"


class DocxApplicationFiles(ApplicationFiles):
    def __init__(
        self,
        output_dir: str | Path,
        cv_template: str | Path,
        placeholder_values: Mapping[str, str] | None = None,
    ) -> None:
        self._output = Path(output_dir)
        self._template = Path(cv_template)
        self._values = dict(placeholder_values or {})

    def _folder(self, external_id: str) -> Path:
        if external_id in ("", ".", "..") or Path(external_id).name != external_id:
            raise ApplicationFilesError("El identificador de la oferta no es válido.")
        return self._output / external_id

    def exists(self, external_id: str) -> bool:
        folder = self._folder(external_id)
        return (folder / CV_FILE).exists() or (folder / LETTER_FILE).exists()

    def write(
        self, external_id: str, final: ApplicationTexts, drafts: ApplicationTexts
    ) -> bool:
        folder = self._folder(external_id)
        if not self._template.is_file():
            raise ApplicationFilesError(f"No existe el CV {self._template}.")
        staging: Path | None = None
        unfilled = False
        try:
            self._output.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=".tmp-", dir=self._output))
            unfilled = self._write_cv(staging / CV_FILE, final.cv)
            letter = Document()
            for text in final.letter:
                letter.add_paragraph(text)
            letter.save(str(staging / LETTER_FILE))
            (staging / DRAFTS_FILE).write_text(
                json.dumps(
                    {"cv": list(drafts.cv), "letter": list(drafts.letter)},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            if folder.exists():
                shutil.rmtree(folder)
            staging.rename(folder)
            staging = None
            return unfilled
        except ApplicationFilesError:
            raise
        except Exception:
            raise ApplicationFilesError(
                f"No se pueden escribir los documentos en {folder}."
            ) from None
        finally:
            if staging is not None:
                shutil.rmtree(staging, ignore_errors=True)

    def _write_cv(self, target: Path, texts: tuple[str, ...]) -> bool:
        document = Document(str(self._template))
        if not replace_paragraph_texts(document, texts):
            raise ApplicationFilesError(
                f"El CV {self._template} no tiene los párrafos esperados."
            )
        unfilled = fill_extra_paragraphs(document, self._values)
        document.save(str(target))
        return unfilled

    def read_drafts(self, external_id: str) -> ApplicationTexts:
        path = self._folder(external_id) / DRAFTS_FILE
        if not path.is_file():
            raise ApplicationFilesError(f"No existe el borrador {path}.")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            cv, letter = data["cv"], data["letter"]
            if not all(isinstance(p, str) for p in (*cv, *letter)):
                raise ValueError
            return ApplicationTexts(cv=tuple(cv), letter=tuple(letter))
        except Exception:
            raise ApplicationFilesError(
                f"No se puede leer el borrador {path}."
            ) from None

    def read_final(self, external_id: str) -> ApplicationTexts:
        folder = self._folder(external_id)
        texts: list[tuple[str, ...]] = []
        for name in (CV_FILE, LETTER_FILE):
            path = folder / name
            if not path.is_file():
                raise ApplicationFilesError(f"No existe el documento {path}.")
            try:
                texts.append(paragraph_texts(Document(str(path))))
            except Exception:
                raise ApplicationFilesError(
                    f"No se puede leer el documento {path}."
                ) from None
        return ApplicationTexts(cv=texts[0], letter=texts[1])
