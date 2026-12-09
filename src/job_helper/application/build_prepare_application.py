"""Caso de uso: preparar el CV y la carta de una oferta del catálogo."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from job_helper.application.application_files import (
    ApplicationFiles,
    ApplicationTexts,
)
from job_helper.application.application_writer import (
    ApplicationWriter,
    ApplicationWriterError,
    Draft,
    WriteRequest,
)
from job_helper.application.correction_store import CorrectionStore
from job_helper.application.cv_source import CvSource
from job_helper.application.offer_catalog import OfferCatalog
from job_helper.application.placeholder_values import check_placeholder_values
from job_helper.application.profile_source import ProfileSource
from job_helper.domain.application_text import (
    STYLE_RULES,
    fill_placeholders,
    find_unsupported_figures,
)
from job_helper.domain.candidate_facts import CLAIM_LIMIT, FIXED_FACTS
from job_helper.domain.errors import fail
from job_helper.domain.profile_terms import extract_matter_text
from job_helper.domain.voice_example import DocumentKind

PROFILE_HEADINGS = (
    "Resumen",
    "Experiencia",
    "Stack",
    "Dominado",
    "En aprendizaje",
    "Idiomas",
)
VOICE_EXAMPLES = 3


@dataclass(frozen=True, slots=True, kw_only=True)
class PreparedApplication:
    external_id: str
    written: bool
    """`False` si ya había documentos y no se pidió reemplazarlos."""
    cv_without_placeholders: bool
    """`True` si el CV base no trae ningún marcador (CB-02)."""
    unfilled_placeholders: bool = False
    """`True` si tras rellenar queda algún marcador en el CV (CB-02)."""


def _check_shape(draft: Draft, cv_paragraphs: int) -> None:
    if len(draft.cv) != cv_paragraphs or not draft.letter:
        raise ApplicationWriterError("El modelo devolvió una forma inválida.")


def build_prepare_application(
    *,
    catalog: OfferCatalog,
    profile: ProfileSource,
    cv_source: CvSource,
    store: CorrectionStore,
    writer: ApplicationWriter,
    files: ApplicationFiles,
    placeholder_values: Mapping[str, str],
) -> Callable[..., PreparedApplication]:
    def execute(external_id: str, replace: bool = False) -> PreparedApplication:
        check_placeholder_values(placeholder_values)
        offer = next(
            (o for o in catalog.list_offers() if o.external_id == external_id), None
        )
        if offer is None:
            fail("offer", "not_found")
        if files.exists(external_id) and not replace:
            return PreparedApplication(
                external_id=external_id, written=False, cv_without_placeholders=False
            )
        cv = cv_source.read()
        without_markers = not any(
            marker in paragraph
            for paragraph in (*cv.paragraphs, *cv.extra_paragraphs)
            for marker in placeholder_values
        )
        profile_text = extract_matter_text(profile.read(), PROFILE_HEADINGS)
        request = WriteRequest(
            title=offer.title,
            company=offer.company,
            description=offer.description,
            cv=cv.paragraphs,
            profile_text=profile_text,
            facts=FIXED_FACTS,
            claim_limit=CLAIM_LIMIT,
            style_rules=STYLE_RULES,
            cv_examples=store.recent(DocumentKind.CV, VOICE_EXAMPLES),
            letter_examples=store.recent(DocumentKind.COVER_LETTER, VOICE_EXAMPLES),
        )
        draft = writer.write(request)
        _check_shape(draft, len(cv.paragraphs))
        reviewed = writer.review(draft, request)
        _check_shape(reviewed, len(cv.paragraphs))
        sources = (*cv.paragraphs, profile_text)
        text = "\n".join((*reviewed.cv, *reviewed.letter))
        if find_unsupported_figures(text, sources):
            fail("application", "figures_unsupported")
        drafts = ApplicationTexts(cv=reviewed.cv, letter=reviewed.letter)
        final = ApplicationTexts(
            cv=tuple(fill_placeholders(p, placeholder_values) for p in reviewed.cv),
            letter=tuple(
                fill_placeholders(p, placeholder_values) for p in reviewed.letter
            ),
        )
        unfilled = bool(files.write(external_id, final, drafts))
        return PreparedApplication(
            external_id=external_id,
            written=True,
            cv_without_placeholders=without_markers,
            unfilled_placeholders=unfilled,
        )

    return execute
