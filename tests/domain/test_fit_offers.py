"""Filtro de ofertas por umbral de encaje: límites, orden y empates."""

from datetime import UTC, datetime

from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.fit_offers import select_fit_offers
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores


def make(external_id: str, total: int) -> CatalogedOffer:
    return CatalogedOffer(
        external_id=external_id,
        title="Backend",
        company="Acme",
        url=f"https://example.test/{external_id}",
        modality=Modality.REMOTE,
        salary=None,
        description="Hacemos X.",
        subscores=Subscores(
            stack_fit=1,
            seniority=1,
            modality_and_location=1,
            salary=1,
            company_trust=1,
            company_size=1,
        ),
        total=total,
        saved_at=datetime(2030, 1, 1, tzinfo=UTC),
    )


def ids(offers: tuple[CatalogedOffer, ...]) -> list[str]:
    return [offer.external_id for offer in offers]


def test_select_fit_offers_keeps_threshold_and_above_sorted() -> None:
    offers = [make("low", 69), make("equal", 70), make("top", 90), make("mid", 80)]

    assert ids(select_fit_offers(offers, 70)) == ["top", "mid", "equal"]


def test_select_fit_offers_excludes_just_below_threshold() -> None:
    assert select_fit_offers([make("a", 69)], 70) == ()


def test_select_fit_offers_empty_input_returns_empty_tuple() -> None:
    assert select_fit_offers([], 70) == ()


def test_select_fit_offers_ties_keep_input_order() -> None:
    offers = [make("b", 80), make("a", 80), make("c", 80)]

    assert ids(select_fit_offers(offers, 70)) == ["b", "a", "c"]


def test_select_fit_offers_accepts_any_iterable() -> None:
    offers = (make(str(n), n) for n in (75, 71))

    assert ids(select_fit_offers(offers, 72)) == ["75"]
