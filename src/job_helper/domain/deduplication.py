"""Deduplicación de ofertas por su identidad global de fuente."""

from collections.abc import Iterable, Set

from .job_offer import JobOffer
from .offer_origin import OfferOrigin


def deduplicate_offers(
    offers: Iterable[JobOffer], seen_ids: Set[str]
) -> tuple[JobOffer, ...]:
    emitted: set[str] = set()
    kept: list[JobOffer] = []
    for offer in offers:
        legacy_linkedin_seen = (
            offer.source is OfferOrigin.LINKEDIN and offer.source_id in seen_ids
        )
        if (
            offer.identity in seen_ids
            or legacy_linkedin_seen
            or offer.identity in emitted
        ):
            continue
        emitted.add(offer.identity)
        kept.append(offer)
    return tuple(kept)
