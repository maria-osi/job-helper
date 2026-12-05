"""Puntuación determinista: casos de borde y redondeo hacia arriba."""

import dataclasses
from pathlib import Path

import pytest

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import AnnualSalary, JobOffer, TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.profile_terms import ProfileTerms
from job_helper.domain.scoring import round_half_up, score_offer
from job_helper.infrastructure.storage.criteria_file import find_criteria

EXAMPLE = Path(__file__).resolve().parents[2] / "criteria.example.yaml"
NO_TERMS = ProfileTerms(mastered=(), learning=())


@pytest.fixture(scope="module")
def criteria() -> Criteria:
    return find_criteria(EXAMPLE)


def make(**changes: object) -> JobOffer:
    fields: dict[str, object] = {
        "linkedin_id": "1",
        "title": "Desarrollador backend",
        "company": "Acme",
        "modality": Modality.REMOTE,
        "url": "https://www.linkedin.com/jobs/view/1",
        "location": "Madrid",
    }
    fields.update(changes)
    return JobOffer(**fields)  # type: ignore[arg-type]


def salary(value: int | None, *, minimum: bool = False) -> AnnualSalary:
    return AnnualSalary(minimum=value, maximum=None if minimum else value)


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected"),
    [(4, 10, 0), (5, 10, 1), (15, 10, 2), (0, 7, 0), (7, 7, 1)],
)
def test_total_rounds_half_up(numerator: int, denominator: int, expected: int) -> None:
    assert round_half_up(numerator, denominator) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [(36069, 0), (36070, 1), (43000, 50), (49999, 100), (50000, 100), (35999, 0)],
)
def test_salary_interpolation_edges(
    criteria: Criteria, value: int, expected: int
) -> None:
    scored = score_offer(make(salary=salary(value)), criteria, NO_TERMS, ())

    assert scored.subscores.salary == expected


def test_salary_uses_minimum_when_no_maximum_and_missing_rule(
    criteria: Criteria,
) -> None:
    only_min = score_offer(
        make(salary=salary(43000, minimum=True)), criteria, NO_TERMS, ()
    )
    missing = score_offer(make(), criteria, NO_TERMS, ())
    strict_rules = dataclasses.replace(
        criteria.rules, missing_salary_does_not_penalize=False
    )
    penalized = score_offer(
        make(), dataclasses.replace(criteria, rules=strict_rules), NO_TERMS, ()
    )

    assert only_min.subscores.salary == 50
    assert missing.subscores.salary == 100
    assert penalized.subscores.salary == 0


def stack_fit(
    criteria: Criteria, technologies: tuple[str, ...], terms: ProfileTerms
) -> int:
    return score_offer(make(), criteria, terms, technologies).subscores.stack_fit


def test_stack_fit_weights_mastered_over_learning(criteria: Criteria) -> None:
    technologies = ("Python", "SQL", "Docker", "Kafka")
    mastered = ProfileTerms(mastered=("python", "sql", "docker"), learning=())
    mixed = ProfileTerms(mastered=("python", "sql"), learning=("docker",))
    only_learning = ProfileTerms(mastered=(), learning=("python", "sql", "docker"))

    assert stack_fit(criteria, technologies, mastered) == 75
    assert stack_fit(criteria, technologies, mixed) == 68
    assert stack_fit(criteria, technologies, only_learning) == 53


def test_stack_fit_neutral_without_technologies(criteria: Criteria) -> None:
    terms = ProfileTerms(mastered=("python",), learning=("rust",))

    assert stack_fit(criteria, (), terms) == 50
    assert stack_fit(criteria, (), NO_TERMS) == 50


def test_stack_fit_zero_without_coverage(criteria: Criteria) -> None:
    terms = ProfileTerms(mastered=("python",), learning=("rust",))

    assert stack_fit(criteria, ("Go", "Kafka"), terms) == 0
    assert stack_fit(criteria, ("Go", "Kafka"), NO_TERMS) == 0


def test_stack_fit_counts_whole_words_only(criteria: Criteria) -> None:
    terms = ProfileTerms(mastered=("java",), learning=())

    assert stack_fit(criteria, ("JavaScript",), terms) == 0
    assert stack_fit(criteria, ("Java",), terms) == 100


def test_subscores_edge_cases(criteria: Criteria) -> None:
    def seniority(**changes: object) -> int:
        return score_offer(make(**changes), criteria, NO_TERMS, ()).subscores.seniority

    assert seniority() == 50
    assert seniority(title="Mid Python Developer") == 100
    assert seniority(title="Senior Developer") == 0
    assert seniority(seniority="Junior") == 0

    def place(**changes: object) -> int:
        scored = score_offer(make(**changes), criteria, NO_TERMS, ())
        return scored.subscores.modality_and_location

    assert place() == 100
    assert place(modality=Modality.UNKNOWN, location=None) == 25
    assert place(modality=Modality.ONSITE) == 50
    assert place(modality=Modality.HYBRID, location="Barcelona") == 25

    def size(value: tuple[int, int] | None) -> int:
        return score_offer(
            make(company_size=value), criteria, NO_TERMS, ()
        ).subscores.company_size

    assert size(None) == 0
    assert size((11, 50)) == 100
    assert size((5, 50)) == 0

    signals = (TrustSignal.VERIFIED_PAGE, TrustSignal.REPOST)
    trusted = score_offer(make(company_trust_signals=signals), criteria, NO_TERMS, ())
    assert trusted.subscores.company_trust == 40


def test_total_is_weighted_sum_rounded_half_up(criteria: Criteria) -> None:
    offer = make(salary=salary(50000), company_size=(11, 50), title="Mid Dev")
    scored = score_offer(offer, criteria, NO_TERMS, ())
    sub, rubric = scored.subscores, criteria.rubric
    weighted = (
        sub.stack_fit * rubric.stack_fit
        + sub.seniority * rubric.seniority
        + sub.modality_and_location * rubric.modality_and_location
        + sub.salary * rubric.salary
        + sub.company_trust * rubric.company_trust
        + sub.company_size * rubric.company_size
    )

    assert scored.total == (weighted + 50) // 100
    assert scored.total == 70  # stack_fit neutro (50) sin tecnologías
