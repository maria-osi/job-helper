"""Deduplicación de ofertas por ID de LinkedIn."""

from collections.abc import Iterable, Set

from .job_offer import JobOffer


def deduplicate_offers(
    offers: Iterable[JobOffer], seen_ids: Set[str]
) -> tuple[JobOffer, ...]:
    emitted: set[str] = set()
    kept: list[JobOffer] = []
    for offer in offers:
        if offer.linkedin_id in seen_ids or offer.linkedin_id in emitted:
            continue
        emitted.add(offer.linkedin_id)
        kept.append(offer)
    return tuple(kept)
