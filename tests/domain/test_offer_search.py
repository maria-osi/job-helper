"""Búsqueda y orden de las ofertas guardadas."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_query import OfferQuery, Period
from job_helper.domain.offer_search import period_start, select_offers
from job_helper.domain.scoring import Subscores

NOW = datetime(2030, 6, 12, 15, 30, tzinfo=UTC)  # miércoles
DAY = timedelta(days=1)


@pytest.fixture
def cataloged() -> Callable[..., CatalogedOffer]:
    def build(**changes: Any) -> CatalogedOffer:
        fields: dict[str, Any] = {
            "linkedin_id": "1",
            "title": "Desarrollador backend",
            "company": "Ejemplo S.L.",
            "url": "https://www.linkedin.com/jobs/view/1",
            "modality": Modality.REMOTE,
            "salary": None,
            "description": "APIs en Python.",
            "subscores": Subscores(
                stack_fit=1,
                seniority=1,
                modality_and_location=1,
                salary=1,
                company_trust=1,
                company_size=1,
            ),
            "total": 80,
            "saved_at": NOW - timedelta(hours=1),
        }
        fields.update(changes)
        return CatalogedOffer(**fields)

    return build


def query(period: Period = Period.ANY, *terms: str) -> OfferQuery:
    return OfferQuery(period=period, terms=terms)


def test_period_starts() -> None:
    midnight = datetime(2030, 6, 12, tzinfo=UTC)
    assert period_start(Period.TODAY, NOW) == midnight
    assert period_start(Period.THIS_WEEK, NOW) == midnight - 2 * DAY
    assert period_start(Period.THIS_MONTH, NOW) == datetime(2030, 6, 1, tzinfo=UTC)
    assert period_start(Period.LAST_7_DAYS, NOW) == NOW - 7 * DAY
    assert period_start(Period.LAST_30_DAYS, NOW) == NOW - 30 * DAY
    assert period_start(Period.ANY, NOW) is None


def test_select_filters_by_period_and_term(
    cataloged: Callable[..., CatalogedOffer],
) -> None:
    inside = cataloged(linkedin_id="1", saved_at=datetime(2030, 6, 3, tzinfo=UTC))
    before_month = cataloged(
        linkedin_id="2", saved_at=datetime(2030, 5, 31, 23, tzinfo=UTC)
    )
    other_term = cataloged(
        linkedin_id="3",
        description="Java",
        saved_at=datetime(2030, 6, 3, tzinfo=UTC),
    )

    found = select_offers(
        [inside, before_month, other_term], query(Period.THIS_MONTH, "python"), NOW
    )

    assert found == (inside,)


def test_select_requires_every_term(
    cataloged: Callable[..., CatalogedOffer],
) -> None:
    both = cataloged(linkedin_id="1", description="Python y FastAPI")
    one = cataloged(linkedin_id="2", description="Python")

    assert select_offers([both, one], query(Period.ANY, "python", "fastapi"), NOW) == (
        both,
    )


def test_select_without_terms_filters_only_by_period(
    cataloged: Callable[..., CatalogedOffer],
) -> None:
    today = cataloged(linkedin_id="1", saved_at=NOW - timedelta(hours=2))
    old = cataloged(linkedin_id="2", saved_at=NOW - 3 * DAY)

    assert select_offers([today, old], query(Period.TODAY), NOW) == (today,)
    assert set(select_offers([today, old], query(Period.ANY), NOW)) == {today, old}


def test_select_orders_by_total_then_saved_at_then_id(
    cataloged: Callable[..., CatalogedOffer],
) -> None:
    high = cataloged(linkedin_id="9", total=90)
    newer = cataloged(linkedin_id="8", total=80, saved_at=NOW - timedelta(hours=1))
    older_b = cataloged(linkedin_id="7", total=80, saved_at=NOW - timedelta(hours=2))
    older_a = cataloged(linkedin_id="6", total=80, saved_at=NOW - timedelta(hours=2))

    found = select_offers([older_b, newer, high, older_a], query(), NOW)

    assert found == (high, newer, older_a, older_b)


def test_select_excludes_blocked_offers(
    cataloged: Callable[..., CatalogedOffer],
) -> None:
    limit = cataloged(linkedin_id="1", saved_at=NOW - 30 * DAY)
    blocked = cataloged(linkedin_id="2", saved_at=NOW - 30 * DAY - timedelta(seconds=1))

    assert select_offers([limit, blocked], query(), NOW) == (limit,)


def test_offer_without_description_is_searched_by_title_only(
    cataloged: Callable[..., CatalogedOffer],
) -> None:
    offer = cataloged(title="Ingeniero Python", description=None)
    miss = cataloged(linkedin_id="2", title="Ingeniero", description=None)

    assert select_offers([offer, miss], query(Period.ANY, "python"), NOW) == (offer,)


def test_naive_saved_at_counts_as_blocked(
    cataloged: Callable[..., CatalogedOffer],
) -> None:
    naive = cataloged(saved_at=datetime(2030, 6, 12, 14, 0))

    assert select_offers([naive], query(), NOW) == ()


def test_no_offers_gives_empty_tuple() -> None:
    assert select_offers([], query(), NOW) == ()
