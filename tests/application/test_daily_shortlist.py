"""Selección de cinco ofertas por puntuación, umbral y orden estable."""

from collections.abc import Callable
from dataclasses import replace

from job_helper.application.daily_shortlist import select_daily_shortlist
from job_helper.domain.criteria import Criteria, Limits, Rubric
from job_helper.domain.job_offer import AnnualSalary, JobOffer


def salary_only(criteria: Criteria, threshold: int = 0) -> Criteria:
    return replace(
        criteria,
        limits=Limits(
            max_searches=criteria.limits.max_searches,
            max_offers_opened=criteria.limits.max_offers_opened,
            max_profiles_visited=criteria.limits.max_profiles_visited,
            fit_threshold=threshold,
        ),
        rubric=Rubric(
            stack_fit=0,
            seniority=0,
            modality_and_location=0,
            salary=100,
            company_trust=0,
            company_size=0,
        ),
    )


def test_keeps_top_five_and_preserves_input_order_on_ties(
    offer: Callable[..., JobOffer], criteria: Callable[..., Criteria]
) -> None:
    values = [50000, 43000, 43000, 49000, 36000, 48000]
    offers = tuple(
        offer(
            linkedin_id=str(index),
            title=f"Offer {index}",
            salary=AnnualSalary(minimum=value, maximum=None),
        )
        for index, value in enumerate(values)
    )

    result = select_daily_shortlist(offers, "", salary_only(criteria()))

    assert [item.offer.title for item in result] == [
        "Offer 0",
        "Offer 3",
        "Offer 5",
        "Offer 1",
        "Offer 2",
    ]
    assert len(result) == 5


def test_applies_hard_filters_and_fit_threshold_before_output(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., object],
) -> None:
    base = criteria(exclusions=exclusions(title_words=("prácticas",)))
    selected = offer(
        linkedin_id="1",
        title="Backend",
        salary=AnnualSalary(minimum=50000, maximum=None),
    )
    below = offer(
        linkedin_id="2",
        title="Junior",
        salary=AnnualSalary(minimum=36000, maximum=None),
    )
    excluded = offer(
        linkedin_id="3",
        title="Prácticas backend",
        salary=AnnualSalary(minimum=50000, maximum=None),
    )

    result = select_daily_shortlist(
        (selected, below, excluded),
        "",
        salary_only(base, threshold=70),
    )

    assert [item.offer.linkedin_id for item in result] == ["1"]
