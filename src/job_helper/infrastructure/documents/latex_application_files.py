"""`.tex` de una candidatura en `output/<external_id>/` y sus borradores.

El CV y la carta salen de las plantillas de la persona: se rellenan los huecos
`%%NOMBRE%%` y lo estático no se toca. Los borradores llevan el contacto sin
sustituir. Los errores nombran el fichero o el hueco, no su contenido, y no
encadenan la causa.
"""

import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path

from job_helper.application.application_files import (
    ApplicationContent,
    ApplicationFiles,
    ApplicationFilesError,
    ApplicationTexts,
)
from job_helper.domain.application_text import (
    CONTACT_MARKER,
    EMAIL_MARKER,
    PHONE_MARKER,
)
from job_helper.infrastructure.documents.latex_escape import escape_latex
from job_helper.infrastructure.documents.latex_render import (
    COMPANY_SLOT,
    CV_SLOTS,
    DATE_SLOT,
    JOB_TITLE_SLOT,
    LETTER_SLOTS,
    SLOT_PATTERN,
    fill_slots,
    render_cv,
    render_letter,
)

CV_FILE = "cv.tex"
LETTER_FILE = "cover_letter.tex"
CV_DRAFT_FILE = "cv.draft.tex"
LETTER_DRAFT_FILE = "cover_letter.draft.tex"


def contact_values(email: str, phone: str) -> dict[str, str]:
    """Valores LaTeX de los marcadores de contacto, con `CONTACT_MARKER` primero.

    El contacto compuesto contiene al email: va antes para que el registro de
    correcciones lo devuelva a su marcador sin partirlo.
    """
    safe_email = escape_latex(email)
    safe_phone = escape_latex(phone)
    return {
        CONTACT_MARKER: (
            f"\\href{{mailto:{safe_email}}}{{{safe_email}}}"
            f" \\quad | \\quad {safe_phone}"
        ),
        EMAIL_MARKER: safe_email,
        PHONE_MARKER: safe_phone,
    }


class LatexApplicationFiles(ApplicationFiles):
    def __init__(
        self,
        output_dir: str | Path,
        cv_template: str | Path,
        letter_template: str | Path,
        placeholder_values: Mapping[str, str],
    ) -> None:
        self._output = Path(output_dir)
        self._cv_template = Path(cv_template)
        self._letter_template = Path(letter_template)
        self._values = dict(placeholder_values)

    def _folder(self, external_id: str) -> Path:
        if external_id in ("", ".", "..") or Path(external_id).name != external_id:
            raise ApplicationFilesError("El identificador de la oferta no es válido.")
        return self._output / external_id

    def exists(self, external_id: str) -> bool:
        folder = self._folder(external_id)
        return (folder / CV_FILE).exists() or (folder / LETTER_FILE).exists()

    @staticmethod
    def _template(path: Path, slots: tuple[str, ...]) -> str:
        if not path.is_file():
            raise ApplicationFilesError(f"No existe la plantilla {path}.")
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            raise ApplicationFilesError(
                f"No se puede leer la plantilla {path}."
            ) from None
        for slot in slots:
            if slot not in text:
                raise ApplicationFilesError(
                    f"La plantilla {path} no tiene el hueco {slot}."
                )
        return text

    def write(self, external_id: str, content: ApplicationContent) -> bool:
        folder = self._folder(external_id)
        cv_template = self._template(self._cv_template, CV_SLOTS)
        letter_template = self._template(self._letter_template, LETTER_SLOTS)

        cv_values = render_cv(content.cv)
        letter_values = {
            **render_letter(content.letter),
            DATE_SLOT: escape_latex(content.date_text),
            COMPANY_SLOT: escape_latex(content.company_name),
            JOB_TITLE_SLOT: escape_latex(content.job_title),
        }
        files = {
            CV_DRAFT_FILE: fill_slots(cv_template, cv_values),
            LETTER_DRAFT_FILE: fill_slots(letter_template, letter_values),
            CV_FILE: fill_slots(cv_template, {**cv_values, **self._values}),
            LETTER_FILE: fill_slots(letter_template, {**letter_values, **self._values}),
        }
        unfilled = any(
            SLOT_PATTERN.search(files[name]) for name in (CV_FILE, LETTER_FILE)
        )
        self._publish(folder, files)
        return unfilled

    def _publish(self, folder: Path, files: Mapping[str, str]) -> None:
        staging: Path | None = None
        backup: Path | None = None
        try:
            self._output.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=".tmp-", dir=self._output))
            for name, text in files.items():
                (staging / name).write_text(text, encoding="utf-8")
            if folder.exists():
                backup = Path(tempfile.mkdtemp(prefix=".old-", dir=self._output))
                folder.rename(backup / folder.name)
            try:
                staging.rename(folder)
            except Exception:
                if backup is not None:
                    (backup / folder.name).rename(folder)
                    backup = None
                raise
            staging = None
        except Exception:
            raise ApplicationFilesError(
                f"No se pueden escribir los documentos en {folder}."
            ) from None
        finally:
            for leftover in (staging, backup):
                if leftover is not None:
                    shutil.rmtree(leftover, ignore_errors=True)

    def _read(self, external_id: str, names: tuple[str, str]) -> ApplicationTexts:
        folder = self._folder(external_id)
        texts: list[str] = []
        for name in names:
            path = folder / name
            if not path.is_file():
                raise ApplicationFilesError(f"No existe el documento {path}.")
            try:
                texts.append(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                raise ApplicationFilesError(
                    f"No se puede leer el documento {path}."
                ) from None
        return ApplicationTexts(cv=texts[0], letter=texts[1])

    def read_drafts(self, external_id: str) -> ApplicationTexts:
        return self._read(external_id, (CV_DRAFT_FILE, LETTER_DRAFT_FILE))

    def read_final(self, external_id: str) -> ApplicationTexts:
        return self._read(external_id, (CV_FILE, LETTER_FILE))
