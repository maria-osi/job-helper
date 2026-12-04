"""Puerto que redacta la respuesta sobre las ofertas encontradas."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality
from job_helper.domain.offer_summary import OfferSummary
from job_helper.domain.scoring import Subscores


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferForWriter:
    """Lo único que ve el modelo de una oferta: sin descripción, URL ni contacto."""

    linkedin_id: str
    title: str
    company: str
    modality: Modality
    salary: AnnualSalary | None
    total: int
    subscores: Subscores


@dataclass(frozen=True, slots=True, kw_only=True)
class DraftAnswer:
    """Borrador del modelo: resumen y una frase por ID de oferta."""

    summary_text: str | None
    reasons: Mapping[str, str]


class AnswerWriter(Protocol):
    def write(
        self,
        question: str,
        offers: tuple[OfferForWriter, ...],
        summary: OfferSummary,
    ) -> DraftAnswer:
        """Un fallo del modelo lanza `OfferChatModelError`."""
        ...
