"""Caso de uso: encontrar en el catálogo las ofertas que pide una pregunta."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from job_helper.application.answer_writer import AnswerWriter, OfferForWriter
from job_helper.application.offer_catalog import OfferCatalog
from job_helper.application.question_interpreter import QuestionInterpreter
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.offer_query import OfferQuery, build_offer_query, check_question
from job_helper.domain.offer_search import select_offers
from job_helper.domain.offer_summary import OfferSummary, summarize_offers

FIND_OFFERS_SIZE = 5


@dataclass(frozen=True, slots=True, kw_only=True)
class FoundOffer:
    offer: CatalogedOffer
    reason: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class FoundOffers:
    query: OfferQuery
    offers: tuple[FoundOffer, ...]
    summary: OfferSummary
    summary_text: str | None


def _for_writer(offer: CatalogedOffer) -> OfferForWriter:
    return OfferForWriter(
        external_id=offer.external_id,
        title=offer.title,
        company=offer.company,
        modality=offer.modality,
        salary=offer.salary,
        total=offer.total,
        subscores=offer.subscores,
    )


def build_find_offers(
    *,
    catalog: OfferCatalog,
    interpreter: QuestionInterpreter,
    writer: AnswerWriter,
    clock: Callable[[], datetime],
) -> Callable[[str], FoundOffers]:
    def execute(question: str) -> FoundOffers:
        cleaned = check_question(question)
        now = clock()
        query = build_offer_query(interpreter.interpret(cleaned, now.date()))
        matches = select_offers(catalog.list_offers(), query, now)
        summary = summarize_offers(matches)
        if not matches:
            return FoundOffers(
                query=query, offers=(), summary=summary, summary_text=None
            )
        shown = matches[:FIND_OFFERS_SIZE]
        draft = writer.write(cleaned, tuple(_for_writer(o) for o in shown), summary)
        return FoundOffers(
            query=query,
            offers=tuple(
                FoundOffer(offer=o, reason=draft.reasons.get(o.external_id))
                for o in shown
            ),
            summary=summary,
            summary_text=draft.summary_text,
        )

    return execute
