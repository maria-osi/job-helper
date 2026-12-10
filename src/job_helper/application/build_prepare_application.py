"""Caso de uso: preparar el CV y la carta de una oferta del catálogo."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime

from job_helper.application.application_files import (
    ApplicationContent,
    ApplicationFiles,
)
from job_helper.application.application_writer import (
    ApplicationWriter,
    WriteRequest,
)
from job_helper.application.correction_store import CorrectionStore
from job_helper.application.cv_source import CvSource
from job_helper.application.offer_catalog import OfferCatalog
from job_helper.application.placeholder_values import check_placeholder_values
from job_helper.application.profile_source import ProfileSource
from job_helper.domain.application_text import (
    STYLE_RULES,
    find_unsupported_figures,
    format_letter_date,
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
    unfilled_placeholders: bool = False
    """`True` si tras rellenar queda algún marcador `%%NOMBRE%%` (CB-02)."""


def build_prepare_application(
    *,
    catalog: OfferCatalog,
    profile: ProfileSource,
    cv_source: CvSource,
    store: CorrectionStore,
    writer: ApplicationWriter,
    files: ApplicationFiles,
    placeholder_values: Mapping[str, str],
    clock: Callable[[], datetime],
) -> Callable[..., PreparedApplication]:
    def execute(external_id: str, replace: bool = False) -> PreparedApplication:
        check_placeholder_values(placeholder_values)
        offer = next(
            (o for o in catalog.list_offers() if o.external_id == external_id), None
        )
        if offer is None:
            fail("offer", "not_found")
        if files.exists(external_id) and not replace:
            return PreparedApplication(external_id=external_id, written=False)
        cv = cv_source.read()
        profile_text = extract_matter_text(profile.read(), PROFILE_HEADINGS)
        request = WriteRequest(
            title=offer.title,
            company=offer.company,
            description=offer.description,
            cv_text=cv.text,
            profile_text=profile_text,
            facts=FIXED_FACTS,
            claim_limit=CLAIM_LIMIT,
            style_rules=STYLE_RULES,
            cv_examples=store.recent(DocumentKind.CV, VOICE_EXAMPLES),
            letter_examples=store.recent(DocumentKind.COVER_LETTER, VOICE_EXAMPLES),
        )
        reviewed = writer.review(writer.write(request), request)
        sources = (cv.text, profile_text, *FIXED_FACTS)
        text = "\n".join((*reviewed.cv.texts(), *reviewed.letter.texts()))
        if find_unsupported_figures(text, sources):
            fail("application", "figures_unsupported")
        unfilled = files.write(
            external_id,
            ApplicationContent(
                cv=reviewed.cv,
                letter=reviewed.letter,
                company_name=offer.company,
                job_title=offer.title,
                date_text=format_letter_date(clock().date()),
            ),
        )
        return PreparedApplication(
            external_id=external_id, written=True, unfilled_placeholders=bool(unfilled)
        )

    return execute
