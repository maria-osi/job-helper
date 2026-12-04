"""Scoring determinista y extracción del stack del perfil."""

from collections.abc import Callable
from dataclasses import replace

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import AnnualSalary, JobOffer, TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import extract_profile_terms, score_offer

PROFILE = """# Perfil

### Dominado

Python y PostgreSQL.

### En aprendizaje

Go, LangGraph.
"""


def test_extracts_mastered_and_learning_terms() -> None:
    terms = extract_profile_terms(PROFILE)

    assert terms.mastered == ("Python", "PostgreSQL")
    assert terms.learning == ("Go", "LangGraph")


def test_scores_a_complete_match_with_all_six_subscores(
    offer: Callable[..., JobOffer], criteria: Callable[..., Criteria]
) -> None:
    matched = offer(
        title="Mid Python Engineer",
        description="PostgreSQL, Go y LangGraph",
        seniority="mid",
        modality=Modality.REMOTE,
        location="Madrid",
        salary=AnnualSalary(minimum=50000, maximum=60000),
        company_trust_signals=(
            TrustSignal.VERIFIED_PAGE,
            TrustSignal.EMPLOYEE_COUNT,
            TrustSignal.COMPANY_AGE,
            TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY,
            TrustSignal.REPOST,
        ),
        company_size=(51, 200),
    )

    score = score_offer(matched, criteria(), extract_profile_terms(PROFILE))

    assert score.stack_fit == 100
    assert score.seniority == 100
    assert score.modality_and_location == 100
    assert score.salary == 100
    assert score.company_trust == 100
    assert score.company_size == 100
    assert score.total == 100


def test_missing_values_follow_rules_and_do_not_create_false_match(
    offer: Callable[..., JobOffer], criteria: Callable[..., Criteria]
) -> None:
    base = criteria()
    strict_rules = replace(base.rules, missing_salary_does_not_penalize=False)
    unknown = offer(
        title="Engineer",
        description=None,
        seniority=None,
        modality=Modality.UNKNOWN,
        location=None,
        salary=None,
        company_trust_signals=(),
        company_size=None,
    )

    score = score_offer(
        unknown,
        replace(base, rules=strict_rules),
        extract_profile_terms(PROFILE),
    )

    assert score.stack_fit == 0
    assert score.seniority == 50
    assert score.modality_and_location == 25
    assert score.salary == 0
    assert score.company_trust == 0
    assert score.company_size == 0


def test_salary_interpolates_between_minimum_and_desired(
    offer: Callable[..., JobOffer], criteria: Callable[..., Criteria]
) -> None:
    halfway = offer(salary=AnnualSalary(minimum=43000, maximum=None))

    score = score_offer(halfway, criteria(), extract_profile_terms(""))

    assert score.salary == 50
