"""Inmutabilidad y forma de los dataclasses del dominio."""

import dataclasses
from collections.abc import Callable

import pytest

from job_helper.domain.criteria import (
    CompanySize,
    Criteria,
    Exclusions,
    Limits,
    Preferences,
    Rubric,
    Rules,
    SalaryPreference,
    Search,
)
from job_helper.domain.errors import ReasonSpec
from job_helper.domain.exclusion import ExclusionDecision
from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.volume_budget import VolumeBudget, volume_budget

DOMAIN_DATACLASSES = [
    JobOffer,
    AnnualSalary,
    Search,
    Limits,
    SalaryPreference,
    CompanySize,
    Preferences,
    Exclusions,
    Rubric,
    Rules,
    Criteria,
    ExclusionDecision,
    VolumeBudget,
    ReasonSpec,
]


def test_domain_objects_are_frozen(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    rubric = Rubric(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )
    budget = volume_budget(criteria().limits)

    with pytest.raises(dataclasses.FrozenInstanceError):
        offer().title = "Otro"
    with pytest.raises(dataclasses.FrozenInstanceError):
        criteria().accepted_languages = ()
    with pytest.raises(dataclasses.FrozenInstanceError):
        rubric.stack_fit = 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        budget.searches = 1


@pytest.mark.parametrize("cls", DOMAIN_DATACLASSES, ids=lambda cls: cls.__name__)
def test_domain_dataclasses_are_slotted_and_keyword_only(cls: type) -> None:
    assert dataclasses.is_dataclass(cls)
    assert hasattr(cls, "__slots__")
    assert all(field.kw_only for field in dataclasses.fields(cls))
