"""Hechos agregados de un lote de ofertas guardadas."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from .cataloged_offer import CatalogedOffer
from .modality import Modality


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferSummary:
    count: int
    companies: tuple[str, ...]
    modalities: tuple[tuple[Modality, int], ...]
    salary_minimum: int | None
    salary_maximum: int | None


def summarize_offers(offers: Iterable[CatalogedOffer]) -> OfferSummary:
    """Cuenta ofertas, empresas y modalidades y calcula el rango salarial."""
    batch = tuple(offers)
    companies = tuple(sorted({offer.company for offer in batch}, key=str.casefold))
    counts = Counter(offer.modality for offer in batch)
    modalities = tuple((m, counts[m]) for m in Modality if counts[m])
    minimums = [
        o.salary.minimum for o in batch if o.salary and o.salary.minimum is not None
    ]
    maximums = [
        o.salary.maximum for o in batch if o.salary and o.salary.maximum is not None
    ]
    return OfferSummary(
        count=len(batch),
        companies=companies,
        modalities=modalities,
        salary_minimum=min(minimums) if minimums else None,
        salary_maximum=max(maximums) if maximums else None,
    )
