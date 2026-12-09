"""Puerto de los documentos de una candidatura y de sus borradores."""

from dataclasses import dataclass
from typing import Protocol


class ApplicationFilesError(Exception):
    """Fallo con los ficheros. El mensaje nombra el fichero, no su contenido."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ApplicationTexts:
    """Texto por párrafos del CV y de la carta de una candidatura."""

    cv: tuple[str, ...]
    letter: tuple[str, ...]


class ApplicationFiles(Protocol):
    def exists(self, external_id: str) -> bool:
        """Dice si ya hay un documento de esa oferta."""
        ...

    def write(
        self, external_id: str, final: ApplicationTexts, drafts: ApplicationTexts
    ) -> bool:
        """Escribe los DOCX finales y guarda los borradores sin rellenar.

        Reemplaza lo que hubiera. No deja ficheros parciales si falla.
        Devuelve `True` si en el CV queda algún marcador sin sustituir.
        """
        ...

    def read_drafts(self, external_id: str) -> ApplicationTexts:
        """Lee los borradores guardados, con los marcadores sin rellenar."""
        ...

    def read_final(self, external_id: str) -> ApplicationTexts:
        """Lee los DOCX tal como los dejó la persona."""
        ...
