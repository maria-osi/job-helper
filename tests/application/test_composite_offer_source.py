"""Combinación ordenada de fuentes y deduplicación global."""

from collections.abc import Callable

from job_helper.application.composite_offer_source import CompositeOfferSource
from job_helper.application.offer_source import CollectionResult
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_origin import OfferOrigin
from job_helper.domain.volume_budget import VolumeBudget


def budget(searches: int, offers: int) -> VolumeBudget:
    return VolumeBudget(
        searches=searches,
        offers_opened=offers,
        profiles_visited=0,
        max_searches=3,
        max_offers_opened=30,
        max_profiles_visited=3,
    )


class FakeSource:
    def __init__(
        self, offers: tuple[JobOffer, ...], result_budget: VolumeBudget
    ) -> None:
        self.offers = offers
        self.result_budget = result_budget
        self.seen: list[frozenset[str]] = []

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        self.seen.append(seen_ids)
        return CollectionResult(offers=self.offers, budget=self.result_budget)


def test_combines_in_source_order_and_removes_identity_and_url_duplicates(
    criteria: Callable[..., Criteria], offer: Callable[..., JobOffer]
) -> None:
    linkedin = offer()
    infojobs = offer(
        linkedin_id="ij-1",
        external_id="ij-1",
        source=OfferOrigin.INFOJOBS,
        url="https://example.test/jobs/one/?tracking=1",
    )
    same_url = offer(
        linkedin_id="ash-1",
        external_id="ash-1",
        source=OfferOrigin.ASHBY,
        url="https://EXAMPLE.test/jobs/one#details",
    )
    repeated_identity = offer(
        linkedin_id="ij-1",
        external_id="ij-1",
        source=OfferOrigin.INFOJOBS,
        url="https://example.test/jobs/other",
    )
    first = FakeSource((linkedin, infojobs), budget(1, 2))
    second = FakeSource((same_url, repeated_identity), budget(2, 2))

    result = CompositeOfferSource((first, second)).collect(
        criteria(), frozenset({"linkedin:old"})
    )

    assert result.offers == (linkedin, infojobs)
    assert second.seen == [
        frozenset({"linkedin:old", *[o.identity for o in (linkedin, infojobs)]})
    ]
    assert result.budget.searches == 3
    assert result.budget.offers_opened == 4
    assert result.budget.max_searches == 6
