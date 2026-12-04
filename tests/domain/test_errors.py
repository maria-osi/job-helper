"""Catálogo de errores de dominio y error de la rúbrica."""

import pytest

from job_helper.domain.criteria import Rubric
from job_helper.domain.errors import (
    REASONS,
    DomainError,
    Kind,
    RiskDetectedError,
    RunBlockedError,
    domain_error,
)
from job_helper.domain.risk import RiskSignal

MESSAGE = "Los pesos de la rúbrica no suman 100."


def test_rubric_accepts_example_weights() -> None:
    rubric = Rubric(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )

    assert rubric.stack_fit == 30
    assert rubric.seniority == 15
    assert rubric.modality_and_location == 15
    assert rubric.salary == 15
    assert rubric.company_trust == 15
    assert rubric.company_size == 10


def test_rubric_weights_sum_error() -> None:
    origin = ValueError("origen")

    with pytest.raises(DomainError) as raised:
        Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=9,
        )
    error = raised.value
    built = domain_error("rubric", "weights_sum", origin)

    assert error.kind == Kind.VALIDATION
    assert error.kind == "VALIDATION"
    assert error.code == "rubric.weights_sum"
    assert error.message == MESSAGE
    assert str(error) == MESSAGE
    assert error.entity == "rubric"
    assert error.field == ""
    assert {"weights_sum", "risk_detected", "blocked"} <= set(REASONS)
    assert REASONS["weights_sum"].kind == Kind.VALIDATION
    assert REASONS["weights_sum"].message == MESSAGE
    assert set(Kind) == {Kind.VALIDATION, Kind.NOT_FOUND, Kind.CONFLICT}
    assert built.cause is origin
    assert built.__cause__ is origin


def test_run_errors_are_conflict_domain_errors() -> None:
    risk = RiskDetectedError(RiskSignal.CAPTCHA)
    blocked = RunBlockedError()

    for error, code in ((risk, "run.risk_detected"), (blocked, "run.blocked")):
        assert isinstance(error, DomainError)
        assert error.kind == Kind.CONFLICT
        assert error.code == code
        assert error.entity == "run"
        assert "http" not in error.message
    assert risk.signal is RiskSignal.CAPTCHA


@pytest.mark.parametrize(
    ("label", "reason"),
    [
        ("query", "invalid"),
        ("question", "empty"),
        ("question", "too_long"),
    ],
)
def test_new_validation_reasons(label: str, reason: str) -> None:
    error = domain_error(label, reason)

    assert error.kind is Kind.VALIDATION
    assert error.code == f"{label}.{reason}"
    assert error.message == REASONS[reason].message
