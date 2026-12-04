"""Búsqueda y orden deterministas de las ofertas guardadas."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from .cataloged_offer import CatalogedOffer
from .offer_query import OfferQuery, Period
from .retention import is_blocked
from .text_match import contains_term


def period_start(period: Period, now: datetime) -> datetime | None:
    """Inicio del periodo; `None` si no hay límite."""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    match period:
        case Period.TODAY:
            return midnight
        case Period.THIS_WEEK:
            return midnight - timedelta(days=now.weekday())
        case Period.THIS_MONTH:
            return midnight.replace(day=1)
        case Period.LAST_7_DAYS:
            return now - timedelta(days=7)
        case Period.LAST_30_DAYS:
            return now - timedelta(days=30)
        case Period.ANY:
            return None


def _matches(
    offer: CatalogedOffer, query: OfferQuery, start: datetime | None, now: datetime
) -> bool:
    saved_at = offer.saved_at
    if saved_at.tzinfo is None or is_blocked(saved_at, now):
        return False
    if start is not None and saved_at < start:
        return False
    text = (
        offer.title
        if offer.description is None
        else (f"{offer.title}\n{offer.description}")
    )
    return all(contains_term(text, term) for term in query.terms)


def select_offers(
    offers: Iterable[CatalogedOffer], query: OfferQuery, now: datetime
) -> tuple[CatalogedOffer, ...]:
    """Ofertas no bloqueadas dentro del periodo y con todos los términos.

    Orden: total descendente, fecha de visto descendente y ID. Una fecha sin
    zona horaria cuenta como bloqueada.
    """
    start = period_start(query.period, now)
    found = [offer for offer in offers if _matches(offer, query, start, now)]
    found.sort(key=lambda o: o.linkedin_id)
    found.sort(key=lambda o: o.saved_at, reverse=True)
    found.sort(key=lambda o: o.total, reverse=True)
    return tuple(found)
