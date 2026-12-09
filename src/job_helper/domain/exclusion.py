"""Filtro de exclusión: dice si una oferta se descarta y con qué regla."""

from collections.abc import Iterable
from dataclasses import dataclass

from .criteria import Criteria
from .job_offer import JobOffer, ListingStatus, TrustSignal
from .languages import mentions_unaccepted_language
from .modality import Modality
from .text_match import contains_term


@dataclass(frozen=True, slots=True, kw_only=True)
class ExclusionDecision:
    discarded: bool
    rule: str


_KEPT = ExclusionDecision(discarded=False, rule="")


def _discard(rule: str) -> ExclusionDecision:
    return ExclusionDecision(discarded=True, rule=rule)


def _matches_any(text: str | None, terms: Iterable[str]) -> bool:
    if not text:
        return False
    return any(contains_term(text, term) for term in terms)


def exclude_card(card: JobOffer, criteria: Criteria) -> ExclusionDecision:
    """Primer filtro, con los datos de la tarjeta: solo reglas claras.

    Aplica `title_words` al título y `companies` a la empresa. El resto de
    reglas espera a `exclude_offer`, que ya ve la descripción.
    """
    exclusions = criteria.exclusions
    if _matches_any(card.title, exclusions.title_words):
        return _discard("title_words")
    if _matches_any(card.company, exclusions.companies):
        return _discard("companies")
    return _KEPT


def exclude_unreliable(offer: JobOffer) -> ExclusionDecision:
    """Descarta la oferta cerrada o publicada por una consultora o agencia.

    Se aplica antes de `exclude_offer`. Una oferta «por verificar» pasa.
    """
    if offer.listing_status is ListingStatus.CLOSED:
        return _discard("closed")
    if TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY in offer.company_trust_signals:
        return _discard("agency")
    return _KEPT


def exclude_offer(offer: JobOffer, criteria: Criteria) -> ExclusionDecision:
    """Evalúa las reglas de exclusión en orden y devuelve la primera que coincide."""
    exclusions = criteria.exclusions
    title = offer.title
    description = offer.description

    if _matches_any(title, exclusions.title_words):
        return _discard("title_words")
    if _matches_any(description, exclusions.description_words):
        return _discard("description_words")
    if (
        criteria.must_mention
        and description
        and not _matches_any(title, criteria.must_mention)
        and not _matches_any(description, criteria.must_mention)
    ):
        return _discard("must_mention")
    if _matches_any(title, exclusions.technologies) or _matches_any(
        description, exclusions.technologies
    ):
        return _discard("technologies")
    if _matches_any(offer.seniority, exclusions.seniority):
        return _discard("seniority")
    if _matches_any(offer.company, exclusions.companies):
        return _discard("companies")
    if _matches_any(offer.sector, exclusions.sectors):
        return _discard("sectors")
    if _matches_any(offer.contract_type, exclusions.contract_types):
        return _discard("contract_types")
    if any(
        mentions_unaccepted_language(text, criteria.accepted_languages)
        for text in (title, description or "")
    ):
        return _discard("language")
    if offer.modality in (Modality.ONSITE, Modality.HYBRID):
        location = offer.location or ""
        if not any(
            contains_term(location, city) for city in criteria.preferences.locations
        ):
            return _discard("modality")
    salary = offer.salary
    if (
        salary is not None
        and salary.maximum is not None
        and salary.maximum < criteria.preferences.salary.minimum
    ):
        return _discard("salary")
    return _KEPT
