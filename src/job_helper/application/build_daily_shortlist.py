"""Caso de uso mínimo: recoge, puntúa y publica la shortlist diaria."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from job_helper.domain.criteria import Criteria
from job_helper.domain.volume_budget import VolumeBudget

from .daily_shortlist import select_daily_shortlist
from .offer_source import OfferSource
from .shortlist import ShortlistItem
from .shortlist_publisher import ShortlistPublisher


@dataclass(frozen=True, slots=True, kw_only=True)
class DailyShortlistResult:
    items: tuple[ShortlistItem, ...]
    budget: VolumeBudget


def build_daily_shortlist(
    source: OfferSource,
    publisher: ShortlistPublisher,
) -> Callable[[Criteria, frozenset[str], str, date], DailyShortlistResult]:
    """Devuelve `execute`; los puertos concretos entran en la composición."""

    def execute(
        criteria: Criteria,
        seen_ids: frozenset[str],
        profile_text: str,
        day: date,
    ) -> DailyShortlistResult:
        collected = source.collect(criteria, seen_ids)
        items = select_daily_shortlist(collected.offers, profile_text, criteria)
        publisher.publish(items, day)
        return DailyShortlistResult(items=items, budget=collected.budget)

    return execute
