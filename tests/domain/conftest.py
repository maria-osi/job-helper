"""Fixtures fábrica del dominio, con la oferta de partida por defecto."""

from collections.abc import Callable
from typing import Any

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
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.seniority import Seniority

TRUST_SIGNALS = (
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
)


@pytest.fixture
def offer() -> Callable[..., JobOffer]:
    def build(**changes: Any) -> JobOffer:
        fields: dict[str, Any] = {
            "external_id": "1001",
            "title": "Desarrollador backend",
            "company": "Ejemplo Software S.L.",
            "location": "Madrid",
            "modality": Modality.REMOTE,
            "description": "APIs HTTP en Python.",
            "salary": None,
            "seniority": None,
            "contract_type": None,
            "sector": None,
            "url": "https://www.linkedin.com/jobs/view/1001",
        }
        fields.update(changes)
        return JobOffer(**fields)

    return build


@pytest.fixture
def exclusions() -> Callable[..., Exclusions]:
    def build(**changes: tuple[str, ...]) -> Exclusions:
        fields: dict[str, tuple[str, ...]] = {
            "title_words": (),
            "description_words": (),
            "technologies": (),
            "required_languages": (),
            "seniority": (),
            "companies": (),
            "sectors": (),
            "contract_types": (),
        }
        fields.update(changes)
        return Exclusions(**fields)

    return build


@pytest.fixture
def criteria(exclusions: Callable[..., Exclusions]) -> Callable[..., Criteria]:
    def build(**changes: Any) -> Criteria:
        fields: dict[str, Any] = {
            "searches": (
                Search(
                    roles=("desarrollador backend",),
                    locations=("Madrid",),
                    modalities=(Modality.REMOTE, Modality.HYBRID),
                    posted_within="f_TPR=r86400",
                ),
            ),
            "limits": Limits(
                max_searches=3,
                max_offers_opened=30,
                max_profiles_visited=3,
                fit_threshold=70,
            ),
            "preferences": Preferences(
                locations=("Madrid",),
                salary=SalaryPreference(minimum=36000, desired=50000),
                modality=Modality.REMOTE,
                desired_seniority=Seniority.MID,
                company_size=(
                    CompanySize(minimum=11, maximum=50),
                    CompanySize(minimum=51, maximum=200),
                ),
                company_trust_signals=TRUST_SIGNALS,
            ),
            "exclusions": exclusions(),
            "rubric": Rubric(
                stack_fit=30,
                seniority=15,
                modality_and_location=15,
                salary=15,
                company_trust=15,
                company_size=10,
            ),
            "rules": Rules(
                missing_salary_does_not_penalize=True,
                company_trust_signals=TRUST_SIGNALS,
            ),
            "accepted_languages": ("español", "inglés", "alemán"),
            "must_mention": (),
        }
        fields.update(changes)
        return Criteria(**fields)

    return build
