"""Criterios de búsqueda, exclusión y puntuación de las ofertas."""

from dataclasses import dataclass

from .errors import fail
from .modality import Modality


@dataclass(frozen=True, slots=True, kw_only=True)
class Search:
    roles: tuple[str, ...]
    locations: tuple[str, ...]
    modalities: tuple[Modality, ...]
    posted_within: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Limits:
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int
    fit_threshold: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SalaryPreference:
    minimum: int
    desired: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CompanySize:
    minimum: int
    maximum: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Preferences:
    locations: tuple[str, ...]
    salary: SalaryPreference
    modality: Modality
    desired_seniority: str
    company_size: tuple[CompanySize, ...]
    company_trust_signals: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.desired_seniority not in {"junior", "mid", "senior"}:
            raise ValueError("desired_seniority no es válido")


@dataclass(frozen=True, slots=True, kw_only=True)
class Exclusions:
    title_words: tuple[str, ...]
    description_words: tuple[str, ...]
    technologies: tuple[str, ...]
    required_languages: tuple[str, ...]
    seniority: tuple[str, ...]
    companies: tuple[str, ...]
    sectors: tuple[str, ...]
    contract_types: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Rubric:
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int

    def __post_init__(self) -> None:
        total = (
            self.stack_fit
            + self.seniority
            + self.modality_and_location
            + self.salary
            + self.company_trust
            + self.company_size
        )
        if total != 100:
            fail("rubric", "weights_sum")


@dataclass(frozen=True, slots=True, kw_only=True)
class Rules:
    missing_salary_does_not_penalize: bool
    company_trust_signals: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Criteria:
    searches: tuple[Search, ...]
    limits: Limits
    preferences: Preferences
    exclusions: Exclusions
    rubric: Rubric
    rules: Rules
    accepted_languages: tuple[str, ...]
