"""Combinación ordenada de varias fuentes de ofertas."""

from urllib.parse import urlsplit, urlunsplit

from job_helper.application.offer_source import CollectionResult, OfferSource
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.volume_budget import VolumeBudget


class CompositeOfferSource:
    """Ejecuta fuentes en orden y elimina ofertas repetidas entre ellas."""

    def __init__(self, sources: tuple[OfferSource, ...]) -> None:
        self._sources = sources

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        offers: list[JobOffer] = []
        identities = set(seen_ids)
        urls: set[str] = set()
        budgets: list[VolumeBudget] = []

        for source in self._sources:
            result = source.collect(criteria, frozenset(identities))
            budgets.append(result.budget)
            for offer in result.offers:
                canonical_url = _canonical_url(offer.url)
                if offer.identity in identities or canonical_url in urls:
                    continue
                identities.add(offer.identity)
                urls.add(canonical_url)
                offers.append(offer)

        return CollectionResult(
            offers=tuple(offers),
            budget=_combine_budgets(budgets),
        )


def _canonical_url(url: str) -> str:
    parsed = urlsplit(url)
    path = parsed.path.rstrip("/") or "/"
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), path, "", ""))


def _combine_budgets(budgets: list[VolumeBudget]) -> VolumeBudget:
    """Suma consumo y topes: cada fuente conserva su presupuesto explícito."""
    return VolumeBudget(
        searches=sum(item.searches for item in budgets),
        offers_opened=sum(item.offers_opened for item in budgets),
        profiles_visited=sum(item.profiles_visited for item in budgets),
        max_searches=sum(item.max_searches for item in budgets),
        max_offers_opened=sum(item.max_offers_opened for item in budgets),
        max_profiles_visited=sum(item.max_profiles_visited for item in budgets),
    )
