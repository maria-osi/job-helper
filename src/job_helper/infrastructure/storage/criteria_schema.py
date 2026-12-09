"""Modelos que validan la forma de `criteria.yaml` y lo convierten en `Criteria`.

Solo comprueban claves, tipos y valores de `Modality`. Las reglas de negocio las
comprueba el dominio al construir sus objetos.
"""

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, PlainValidator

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
from job_helper.domain.modality import Modality
from job_helper.domain.seniority import Seniority


def _to_modalities(value: Any) -> tuple[Modality, ...]:
    """Acepta un valor de `Modality` o una lista no vacía de ellos."""
    items = [value] if isinstance(value, str) else value
    if not isinstance(items, list) or not items:
        raise ValueError("modalidad no válida")
    try:
        return tuple(Modality(item) for item in items)
    except (ValueError, TypeError):
        # Sin `from`: el mensaje original repite el valor del fichero.
        raise ValueError("modalidad no válida") from None


# `Modality` se convierte desde texto, por eso estos campos no usan el modo estricto.
_SearchModalities = Annotated[tuple[Modality, ...], PlainValidator(_to_modalities)]
_PreferredModality = Annotated[Modality, Field(strict=False)]
_DesiredSeniority = Annotated[Seniority, Field(strict=False)]


class _Block(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class _SearchSchema(_Block):
    roles: list[str]
    locations: list[str]
    modality: _SearchModalities
    posted_within: str


class _LimitsSchema(_Block):
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int
    fit_threshold: int


class _SalarySchema(_Block):
    minimum: int
    desired: int


class _CompanySizeSchema(_Block):
    minimum: int
    maximum: int


class _PreferencesSchema(_Block):
    locations: list[str]
    salary: _SalarySchema
    modality: _PreferredModality
    desired_seniority: _DesiredSeniority
    company_size: list[_CompanySizeSchema]
    company_trust_signals: list[str]


class _ExclusionsSchema(_Block):
    title_words: list[str]
    description_words: list[str]
    technologies: list[str]
    required_languages: list[str]
    seniority: list[str]
    companies: list[str]
    sectors: list[str]
    contract_types: list[str]


class _RubricSchema(_Block):
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int


class _RulesSchema(_Block):
    missing_salary_does_not_penalize: bool
    company_trust_signals: list[str]


class CriteriaSchema(_Block):
    """Contenido de `criteria.yaml`: todas las claves son obligatorias."""

    accepted_languages: list[str]
    must_mention: list[str]
    searches: list[_SearchSchema]
    limits: _LimitsSchema
    preferences: _PreferencesSchema
    exclusions: _ExclusionsSchema
    rubric: _RubricSchema
    rules: _RulesSchema

    def to_domain(self) -> Criteria:
        """Construye `Criteria`; el dominio lanza `DomainError` si una regla falla."""
        preferences = self.preferences
        return Criteria(
            searches=tuple(
                Search(
                    roles=tuple(search.roles),
                    locations=tuple(search.locations),
                    modalities=search.modality,
                    posted_within=search.posted_within,
                )
                for search in self.searches
            ),
            limits=Limits(**dict(self.limits)),
            preferences=Preferences(
                locations=tuple(preferences.locations),
                salary=SalaryPreference(**dict(preferences.salary)),
                modality=preferences.modality,
                desired_seniority=preferences.desired_seniority,
                company_size=tuple(
                    CompanySize(**dict(size)) for size in preferences.company_size
                ),
                company_trust_signals=tuple(preferences.company_trust_signals),
            ),
            exclusions=Exclusions(
                **{name: tuple(values) for name, values in self.exclusions}
            ),
            rubric=Rubric(**dict(self.rubric)),
            rules=Rules(
                missing_salary_does_not_penalize=(
                    self.rules.missing_salary_does_not_penalize
                ),
                company_trust_signals=tuple(self.rules.company_trust_signals),
            ),
            accepted_languages=tuple(self.accepted_languages),
            must_mention=tuple(self.must_mention),
        )
