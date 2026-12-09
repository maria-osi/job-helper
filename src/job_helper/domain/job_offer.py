"""Oferta de empleo, de LinkedIn o de otra fuente, y su salario anual."""

from dataclasses import dataclass
from enum import StrEnum

from .modality import Modality


class TrustSignal(StrEnum):
    """Señal de confianza en la empresa visible en LinkedIn."""

    VERIFIED_PAGE = "verified_page"
    EMPLOYEE_COUNT = "employee_count"
    COMPANY_AGE = "company_age"
    RECRUITMENT_AGENCY_OR_CONSULTANCY = "recruitment_agency_or_consultancy"
    REPOST = "repost"


class ListingStatus(StrEnum):
    """Estado del anuncio según la fuente: abierto, por verificar o cerrado."""

    OPEN = "open"
    TO_VERIFY = "to_verify"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True, kw_only=True)
class AnnualSalary:
    minimum: int | None
    maximum: int | None


@dataclass(frozen=True, slots=True, kw_only=True)
class JobOffer:
    external_id: str
    title: str
    company: str
    modality: Modality
    url: str
    location: str | None = None
    description: str | None = None
    salary: AnnualSalary | None = None
    seniority: str | None = None
    contract_type: str | None = None
    sector: str | None = None
    hiring_contact: str | None = None
    company_trust_signals: tuple[TrustSignal, ...] = ()
    company_size: tuple[int, int] | None = None
    source: str = "linkedin"
    listing_status: ListingStatus | None = None
    note: str | None = None
