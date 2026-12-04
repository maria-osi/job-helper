"""Deduplicación de ofertas por identidad global."""

from collections.abc import Callable

from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_origin import OfferOrigin


def test_deduplicate_by_linkedin_id(offer: Callable[..., JobOffer]) -> None:
    batch = [
        offer(linkedin_id="1", title="Backend"),
        offer(linkedin_id="1", title="Otro"),
        offer(linkedin_id="2", title="Backend"),
    ]
    seen = {"3"}

    kept = deduplicate_offers(batch, seen)

    assert [kept_offer.linkedin_id for kept_offer in kept] == ["1", "2"]
    assert seen == {"3"}

    kept_with_two_seen = deduplicate_offers(batch, {"2"})

    assert [kept_offer.linkedin_id for kept_offer in kept_with_two_seen] == ["1"]
    assert deduplicate_offers([], set()) == ()


def test_same_raw_id_from_another_source_is_not_a_linkedin_duplicate(
    offer: Callable[..., JobOffer],
) -> None:
    infojobs = offer(
        linkedin_id="2",
        external_id="2",
        source=OfferOrigin.INFOJOBS,
        url="https://www.infojobs.net/oferta/2",
    )

    assert deduplicate_offers((infojobs,), {"2"}) == (infojobs,)
    assert deduplicate_offers((infojobs,), {"infojobs:2"}) == ()
