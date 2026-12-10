"""Puerto de los documentos de una candidatura y de sus borradores."""

from dataclasses import dataclass
from typing import Protocol

from job_helper.domain.application_document import CvContent, LetterContent


class ApplicationFilesError(Exception):
    """Fallo con los ficheros. El mensaje nombra el fichero, no su contenido."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ApplicationTexts:
    """Fuente `.tex` completa del CV y de la carta de una candidatura."""

    cv: str
    letter: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ApplicationContent:
    """Lo que se vuelca en las plantillas: contenido del modelo y datos locales."""

    cv: CvContent
    letter: LetterContent
    company_name: str
    job_title: str
    date_text: str


class ApplicationFiles(Protocol):
    def exists(self, external_id: str) -> bool:
        """Dice si ya hay un documento de esa oferta."""
        ...

    def write(self, external_id: str, content: ApplicationContent) -> bool:
        """Escribe los `.tex` finales y los borradores sin contacto sustituido.

        Reemplaza lo que hubiera. No deja ficheros parciales si falla.
        Devuelve `True` si en un final queda algún marcador `%%NOMBRE%%`.
        """
        ...

    def read_drafts(self, external_id: str) -> ApplicationTexts:
        """Lee los borradores, con el contacto sin sustituir."""
        ...

    def read_final(self, external_id: str) -> ApplicationTexts:
        """Lee los `.tex` finales tal como los dejó la persona."""
        ...
