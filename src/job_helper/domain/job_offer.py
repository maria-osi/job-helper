"""Oferta de empleo de LinkedIn y su salario anual."""

from dataclasses import dataclass
from enum import StrEnum

from .modality import Modality
from .offer_origin import OfferOrigin


class TrustSignal(StrEnum):
    """Señal de confianza en la empresa visible en LinkedIn."""

    VERIFIED_PAGE = "verified_page"
    EMPLOYEE_COUNT = "employee_count"
    COMPANY_AGE = "company_age"
    RECRUITMENT_AGENCY_OR_CONSULTANCY = "recruitment_agency_or_consultancy"
    REPOST = "repost"


@dataclass(frozen=True, slots=True, kw_only=True)
class AnnualSalary:
    minimum: int | None
    maximum: int | None


@dataclass(frozen=True, slots=True, kw_only=True)
class JobOffer:
    linkedin_id: str
    title: str
    company: str
    modality: Modality
    url: str
    source: OfferOrigin = OfferOrigin.LINKEDIN
    external_id: str | None = None
    location: str | None = None
    description: str | None = None
    salary: AnnualSalary | None = None
    seniority: str | None = None
    contract_type: str | None = None
    sector: str | None = None
    hiring_contact: str | None = None
    company_trust_signals: tuple[TrustSignal, ...] = ()
    company_size: tuple[int, int] | None = None

    @property
    def source_id(self) -> str:
        """Identificador de la oferta dentro de su fuente.

        `linkedin_id` se conserva durante la migración para no romper #12. Las
        fuentes nuevas rellenan también `external_id` y el resto del código usa
        esta propiedad común.
        """
        return self.external_id or self.linkedin_id

    @property
    def identity(self) -> str:
        """Clave global estable para deduplicación y persistencia."""
        return f"{self.source.value}:{self.source_id}"
