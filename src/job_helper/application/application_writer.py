"""Puerto del modelo que redacta y revisa el CV y la carta."""

from dataclasses import dataclass
from typing import Protocol

from job_helper.domain.application_document import CvContent, LetterContent
from job_helper.domain.voice_example import VoiceExample


class ApplicationWriterError(Exception):
    """Fallo del modelo o forma inválida. Mensaje fijo, sin causa ni textos."""


@dataclass(frozen=True, slots=True, kw_only=True)
class WriteRequest:
    """Lo único que sale hacia el modelo.

    No tiene campo para el email, el teléfono, el contacto ni la URL de la oferta.
    """

    title: str
    company: str
    description: str | None
    cv_text: str
    profile_text: str
    facts: tuple[str, ...]
    claim_limit: str
    style_rules: tuple[str, ...]
    cv_examples: tuple[VoiceExample, ...]
    letter_examples: tuple[VoiceExample, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Draft:
    cv: CvContent
    letter: LetterContent


class ApplicationWriter(Protocol):
    def write(self, request: WriteRequest) -> Draft:
        """Redacta el contenido del CV adaptado y de la carta."""
        ...

    def review(self, draft: Draft, request: WriteRequest) -> Draft:
        """Revisa el borrador con las reglas de estilo y devuelve el final."""
        ...
