"""Lee `master_cv.md` y entrega solo el cuerpo, sin la cabecera de contacto."""

from pathlib import Path

from job_helper.application.cv_source import CvSource, CvSourceError, CvText

MASTER_CV_FILE = "master_cv.md"
_SECTION_PREFIX = "## "


class MasterCvFile(CvSource):
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def read(self) -> CvText:
        if not self._path.is_file():
            raise CvSourceError(f"No existe el CV maestro {self._path}.")
        try:
            lines = self._path.read_text(encoding="utf-8").splitlines(keepends=True)
        except (OSError, UnicodeDecodeError):
            raise CvSourceError(
                f"No se puede leer el CV maestro {self._path}."
            ) from None
        for index, line in enumerate(lines):
            if line.startswith(_SECTION_PREFIX):
                return CvText(text="".join(lines[index:]))
        raise CvSourceError(f"El CV maestro {self._path} no tiene secciones «## ».")
