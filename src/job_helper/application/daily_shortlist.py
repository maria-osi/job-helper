"""Selección estable de hasta cinco ofertas filtradas y puntuadas."""

from collections.abc import Iterable

from job_helper.domain.criteria import Criteria
from job_helper.domain.exclusion import exclude_offer
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.scoring import extract_profile_terms, score_offer

from .shortlist import ShortlistItem


def select_daily_shortlist(
    offers: Iterable[JobOffer], profile_text: str, criteria: Criteria
) -> tuple[ShortlistItem, ...]:
    """Filtra, puntúa y conserva las cinco mejores con desempate estable."""
    profile = extract_profile_terms(profile_text)
    candidates: list[ShortlistItem] = []
    for offer in offers:
        if exclude_offer(offer, criteria).discarded:
            continue
        score = score_offer(offer, criteria, profile)
        if score.total >= criteria.limits.fit_threshold:
            candidates.append(ShortlistItem(offer=offer, score=score))
    candidates.sort(key=lambda item: item.score.total, reverse=True)
    return tuple(candidates[:5])
