"""Puntuación determinista: casos de borde y redondeo hacia arriba."""

import dataclasses
from pathlib import Path

import pytest

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import AnnualSalary, JobOffer, TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import round_half_up, score_offer
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.infrastructure.storage.criteria_file import find_criteria

EXAMPLE = Path(__file__).resolve().parents[2] / "criteria.example.yaml"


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
    scored = score_offer(make(salary=salary(value)), criteria, ())

    assert scored.subscores.salary == expected


def test_salary_uses_minimum_when_no_maximum_and_missing_rule(
    criteria: Criteria,
) -> None:
    only_min = score_offer(make(salary=salary(43000, minimum=True)), criteria, ())
    missing = score_offer(make(), criteria, ())
    strict_rules = dataclasses.replace(
        criteria.rules, missing_salary_does_not_penalize=False
    )
    penalized = score_offer(
        make(), dataclasses.replace(criteria, rules=strict_rules), ()
    )

    assert only_min.subscores.salary == 50
    assert missing.subscores.salary == 100
    assert penalized.subscores.salary == 0


def skills(*coverages: Coverage) -> tuple[SkillCoverage, ...]:
    return tuple(SkillCoverage(f"s{i}", c) for i, c in enumerate(coverages))


def stack_fit(criteria: Criteria, judged: tuple[SkillCoverage, ...]) -> int:
    return score_offer(make(), criteria, judged).subscores.stack_fit


def test_stack_fit_weights_full_and_partial(criteria: Criteria) -> None:
    full, partial, none = Coverage.FULL, Coverage.PARTIAL, Coverage.NONE

    assert stack_fit(criteria, skills(full, full, full, none)) == 75
    assert stack_fit(criteria, skills(full, full, partial, none)) == 68
    assert stack_fit(criteria, skills(partial, partial, partial, none)) == 53


def test_stack_fit_is_50_without_skills(criteria: Criteria) -> None:
    assert stack_fit(criteria, ()) == 50


def test_stack_fit_zero_when_none_covered(criteria: Criteria) -> None:
    assert stack_fit(criteria, skills(Coverage.NONE, Coverage.NONE)) == 0


def test_subscores_edge_cases(criteria: Criteria) -> None:
    def seniority(**changes: object) -> int:
        return score_offer(make(**changes), criteria, ()).subscores.seniority

    assert seniority() == 50
    assert seniority(title="Mid Python Developer") == 100
    assert seniority(title="Senior Developer") == 0
    assert seniority(seniority="Junior") == 0

    def place(**changes: object) -> int:
        scored = score_offer(make(**changes), criteria, ())
        return scored.subscores.modality_and_location

    assert place() == 100
    assert place(modality=Modality.UNKNOWN, location=None) == 25
    assert place(modality=Modality.ONSITE) == 50
    assert place(modality=Modality.HYBRID, location="Barcelona") == 25

    def size(value: tuple[int, int] | None) -> int:
        return score_offer(
            make(company_size=value), criteria, ()
        ).subscores.company_size

    assert size(None) == 0
    assert size((11, 50)) == 100
    assert size((5, 50)) == 0

    signals = (TrustSignal.VERIFIED_PAGE, TrustSignal.REPOST)
    trusted = score_offer(make(company_trust_signals=signals), criteria, ())
    assert trusted.subscores.company_trust == 40


def test_total_is_weighted_sum_rounded_half_up(criteria: Criteria) -> None:
    offer = make(salary=salary(50000), company_size=(11, 50), title="Mid Dev")
    scored = score_offer(offer, criteria, ())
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


def optional(coverage: Coverage, name: str = "opt") -> SkillCoverage:
    return SkillCoverage(name, coverage, required=False)


def test_optional_none_skill_does_not_penalize(criteria: Criteria) -> None:
    required = skills(Coverage.FULL, Coverage.PARTIAL, Coverage.NONE)

    without = stack_fit(criteria, required)
    with_optional = stack_fit(criteria, (*required, optional(Coverage.NONE)))

    assert with_optional == without == 57


def test_optional_covered_skill_counts_like_required(criteria: Criteria) -> None:
    for coverage in (Coverage.FULL, Coverage.PARTIAL):
        base = (SkillCoverage("req", Coverage.NONE),)
        as_optional = stack_fit(criteria, (*base, optional(coverage)))
        as_required = stack_fit(criteria, (*base, SkillCoverage("opt", coverage)))

        assert as_optional == as_required

    full = stack_fit(
        criteria, (SkillCoverage("req", Coverage.NONE), optional(Coverage.FULL))
    )
    partial = stack_fit(
        criteria, (SkillCoverage("req", Coverage.NONE), optional(Coverage.PARTIAL))
    )
    assert full == 50  # 10 / 20
    assert partial == 35  # 7 / 20


def test_all_required_keeps_previous_stack_fit(criteria: Criteria) -> None:
    full, partial, none = Coverage.FULL, Coverage.PARTIAL, Coverage.NONE
    judged = skills(full, partial, none, full, partial)
    assert all(s.required for s in judged)

    # Cálculo anterior al cambio: pesos entre 10 por habilidad, mitad hacia arriba.
    found = 10 + 7 + 0 + 10 + 7
    previous = (2 * 100 * found + 10 * len(judged)) // (2 * 10 * len(judged))

    assert stack_fit(criteria, judged) == previous == 68


def test_only_optional_none_skills_scores_fifty(criteria: Criteria) -> None:
    judged = (optional(Coverage.NONE, "a"), optional(Coverage.NONE, "b"))

    assert stack_fit(criteria, judged) == 50 == stack_fit(criteria, ())
