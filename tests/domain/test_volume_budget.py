"""Presupuesto de volumen: cuentas, máximos y señales de límite."""

from collections.abc import Callable

from job_helper.domain.criteria import Criteria
from job_helper.domain.volume_budget import VolumeBudget, volume_budget


def _counts(budget: VolumeBudget) -> tuple[int, int, int]:
    return budget.searches, budget.offers_opened, budget.profiles_visited


def _signals(budget: VolumeBudget) -> tuple[bool, bool, bool]:
    return (
        budget.search_limit_reached,
        budget.offer_limit_reached,
        budget.profile_limit_reached,
    )


def test_volume_budget_signals_each_limit(
    criteria: Callable[..., Criteria],
) -> None:
    born = volume_budget(criteria().limits)

    assert _counts(born) == (0, 0, 0)
    assert (born.max_searches, born.max_offers_opened, born.max_profiles_visited) == (
        3,
        30,
        3,
    )
    assert _signals(born) == (False, False, False)
    assert not hasattr(born, "fit_threshold")

    one_search = born.record_search()

    assert born.searches == 0
    assert one_search.searches == 1
    assert one_search.search_limit_reached is False

    three_searches = one_search.record_search().record_search()

    assert _signals(three_searches) == (True, False, False)

    four_searches = three_searches.record_search()

    assert four_searches.searches == 4
    assert four_searches.search_limit_reached is True

    offers = born
    for _ in range(29):
        offers = offers.record_offer_opened()

    assert offers.offers_opened == 29
    assert offers.offer_limit_reached is False

    offers = offers.record_offer_opened()

    assert offers.offers_opened == 30
    assert offers.offer_limit_reached is True
    assert offers.search_limit_reached is False

    profiles = born
    for _ in range(3):
        profiles = profiles.record_profile_visited()

    assert profiles.profiles_visited == 3
    assert _signals(profiles) == (False, False, True)
