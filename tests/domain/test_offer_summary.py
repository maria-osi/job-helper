"""Resumen determinista de un lote de ofertas."""

from datetime import UTC, datetime

from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality
from job_helper.domain.offer_summary import OfferSummary, summarize_offers
from job_helper.domain.scoring import Subscores

SUBSCORES = Subscores(
    stack_fit=1,
    seniority=1,
    modality_and_location=1,
    salary=1,
    company_trust=1,
    company_size=1,
)


def make(
    linkedin_id: str,
    company: str,
    modality: Modality,
    salary: AnnualSalary | None,
) -> CatalogedOffer:
    return CatalogedOffer(
        linkedin_id=linkedin_id,
        title="Título",
        company=company,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        modality=modality,
        salary=salary,
        description=None,
        subscores=SUBSCORES,
        total=80,
        saved_at=datetime(2030, 1, 1, tzinfo=UTC),
    )


def test_summary_counts_companies_modalities_and_salary_range() -> None:
    offers = [
        make("1", "beta", Modality.REMOTE, AnnualSalary(minimum=30000, maximum=40000)),
        make("2", "Alfa", Modality.HYBRID, AnnualSalary(minimum=35000, maximum=50000)),
        make("3", "Alfa", Modality.REMOTE, None),
    ]

    assert summarize_offers(offers) == OfferSummary(
        count=3,
        companies=("Alfa", "beta"),
        modalities=((Modality.REMOTE, 2), (Modality.HYBRID, 1)),
        salary_minimum=30000,
        salary_maximum=50000,
    )


def test_summary_of_empty_batch() -> None:
    assert summarize_offers([]) == OfferSummary(
        count=0,
        companies=(),
        modalities=(),
        salary_minimum=None,
        salary_maximum=None,
    )


def test_salary_with_only_minimum_or_only_maximum_enters_the_range() -> None:
    only_min = make(
        "1", "A", Modality.REMOTE, AnnualSalary(minimum=28000, maximum=None)
    )
    only_max = make(
        "2", "B", Modality.REMOTE, AnnualSalary(minimum=None, maximum=60000)
    )

    summary = summarize_offers([only_min, only_max])

    assert summary.salary_minimum == 28000
    assert summary.salary_maximum == 60000


def test_batch_without_salary_has_no_range() -> None:
    summary = summarize_offers([make("1", "A", Modality.ONSITE, None)])

    assert summary.salary_minimum is None
    assert summary.salary_maximum is None
