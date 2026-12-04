"""Presupuesto de volumen de búsquedas, ofertas abiertas y perfiles visitados."""

from dataclasses import dataclass, replace

from .criteria import Limits

HARD_MAX_SEARCHES = 3
HARD_MAX_OFFERS_OPENED = 30
HARD_MAX_PROFILES_VISITED = 3


@dataclass(frozen=True, slots=True, kw_only=True)
class VolumeBudget:
    searches: int
    offers_opened: int
    profiles_visited: int
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int

    def record_search(self) -> "VolumeBudget":
        return replace(self, searches=self.searches + 1)

    def record_offer_opened(self) -> "VolumeBudget":
        return replace(self, offers_opened=self.offers_opened + 1)

    def record_profile_visited(self) -> "VolumeBudget":
        return replace(self, profiles_visited=self.profiles_visited + 1)

    @property
    def search_limit_reached(self) -> bool:
        return self.searches >= self.max_searches

    @property
    def offer_limit_reached(self) -> bool:
        return self.offers_opened >= self.max_offers_opened

    @property
    def profile_limit_reached(self) -> bool:
        return self.profiles_visited >= self.max_profiles_visited


def volume_budget(limits: Limits) -> VolumeBudget:
    return VolumeBudget(
        searches=0,
        offers_opened=0,
        profiles_visited=0,
        max_searches=limits.max_searches,
        max_offers_opened=limits.max_offers_opened,
        max_profiles_visited=limits.max_profiles_visited,
    )


def cap_limits(limits: Limits) -> Limits:
    """Acota cada tope a su máximo duro; un valor negativo vale 0."""
    return replace(
        limits,
        max_searches=min(max(limits.max_searches, 0), HARD_MAX_SEARCHES),
        max_offers_opened=min(max(limits.max_offers_opened, 0), HARD_MAX_OFFERS_OPENED),
        max_profiles_visited=min(
            max(limits.max_profiles_visited, 0), HARD_MAX_PROFILES_VISITED
        ),
    )
