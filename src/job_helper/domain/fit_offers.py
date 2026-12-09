"""Ofertas del catálogo que alcanzan el umbral de encaje."""

from collections.abc import Iterable

from .cataloged_offer import CatalogedOffer


def select_fit_offers(
    offers: Iterable[CatalogedOffer], threshold: int
) -> tuple[CatalogedOffer, ...]:
    """Las ofertas con `total` igual o mayor que `threshold`, de mayor a menor.

    El orden entre ofertas con el mismo `total` es el de entrada.
    """
    fit = (offer for offer in offers if offer.total >= threshold)
    return tuple(sorted(fit, key=lambda offer: offer.total, reverse=True))
