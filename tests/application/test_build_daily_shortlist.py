"""Caso de uso de recolección, scoring y publicación."""

from collections.abc import Callable
from dataclasses import replace
from datetime import date

from job_helper.application.build_daily_shortlist import build_daily_shortlist
from job_helper.application.offer_source import CollectionResult
from job_helper.application.shortlist import ShortlistItem
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.volume_budget import VolumeBudget

DAY = date(2026, 12, 4)
BUDGET = VolumeBudget(
    searches=1,
    offers_opened=1,
    profiles_visited=0,
    max_searches=3,
    max_offers_opened=30,
    max_profiles_visited=3,
)


class FakeSource:
    def __init__(self, offers: tuple[JobOffer, ...]) -> None:
        self.offers = offers
        self.calls: list[tuple[Criteria, frozenset[str]]] = []

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        self.calls.append((criteria, seen_ids))
        return CollectionResult(offers=self.offers, budget=BUDGET)


class FakePublisher:
    def __init__(self) -> None:
        self.calls: list[tuple[tuple[ShortlistItem, ...], date]] = []

    def publish(self, items: tuple[ShortlistItem, ...], day: date) -> None:
        self.calls.append((items, day))


def test_collects_selects_and_publishes_the_same_result(
    offer: Callable[..., JobOffer], criteria: Callable[..., Criteria]
) -> None:
    selected = offer(title="Python backend")
    source = FakeSource((selected,))
    publisher = FakePublisher()
    base = criteria()
    current = replace(base, limits=replace(base.limits, fit_threshold=0))

    result = build_daily_shortlist(source, publisher)(
        current,
        frozenset({"linkedin:old"}),
        "### Dominado\n\nPython",
        DAY,
    )

    assert source.calls == [(current, frozenset({"linkedin:old"}))]
    assert result.budget == BUDGET
    assert len(result.items) == 1
    assert result.items[0].offer is selected
    assert publisher.calls == [(result.items, DAY)]


def test_empty_result_is_published_without_error(
    criteria: Callable[..., Criteria],
) -> None:
    source = FakeSource(())
    publisher = FakePublisher()

    result = build_daily_shortlist(source, publisher)(criteria(), frozenset(), "", DAY)

    assert result.items == ()
    assert publisher.calls == [((), DAY)]
