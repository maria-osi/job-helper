"""Criterios: forma del ejemplo e idiomas aceptados."""

from collections.abc import Callable

from job_helper.domain.criteria import Criteria, Exclusions
from job_helper.domain.modality import Modality


def test_criteria_round_trip(
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    built = criteria(
        exclusions=exclusions(
            title_words=("prácticas",),
            description_words=("sin remunerar",),
            technologies=("cobol",),
            required_languages=("alemán",),
            seniority=("director",),
            companies=("Ejemplo Selección S.A.",),
            sectors=("juego de azar",),
            contract_types=("autónomo",),
        )
    )
    signals = (
        "verified_page",
        "employee_count",
        "company_age",
        "recruitment_agency_or_consultancy",
        "repost",
    )

    (search,) = built.searches
    assert search.roles == ("desarrollador backend",)
    assert search.locations == ("Madrid",)
    assert search.modalities == (Modality.REMOTE, Modality.HYBRID)
    assert search.posted_within == "f_TPR=r86400"
    assert built.limits.max_searches == 3
    assert built.limits.max_offers_opened == 30
    assert built.limits.max_profiles_visited == 3
    assert built.limits.fit_threshold == 70
    assert built.preferences.salary.minimum == 36000
    assert built.preferences.salary.desired == 50000
    assert built.preferences.modality == Modality.REMOTE
    assert built.preferences.locations == ("Madrid",)
    first, second = built.preferences.company_size
    assert (first.minimum, first.maximum) == (11, 50)
    assert (second.minimum, second.maximum) == (51, 200)
    assert built.preferences.company_trust_signals == signals
    assert built.rules.company_trust_signals == signals
    assert built.exclusions.title_words == ("prácticas",)
    assert built.exclusions.description_words == ("sin remunerar",)
    assert built.exclusions.technologies == ("cobol",)
    assert built.exclusions.required_languages == ("alemán",)
    assert built.exclusions.seniority == ("director",)
    assert built.exclusions.companies == ("Ejemplo Selección S.A.",)
    assert built.exclusions.sectors == ("juego de azar",)
    assert built.exclusions.contract_types == ("autónomo",)
    assert built.rules.missing_salary_does_not_penalize is True
    assert built.accepted_languages == ("español", "inglés", "alemán")
    assert built.must_mention == ()
    rubric = built.rubric
    assert (
        rubric.stack_fit,
        rubric.seniority,
        rubric.modality_and_location,
        rubric.salary,
        rubric.company_trust,
        rubric.company_size,
    ) == (30, 15, 15, 15, 15, 10)
