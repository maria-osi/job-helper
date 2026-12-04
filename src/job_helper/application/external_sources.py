"""Configuración validada de fuentes externas."""

from dataclasses import dataclass

from job_helper.domain.offer_origin import OfferOrigin

ATS_ORIGINS = frozenset({OfferOrigin.GREENHOUSE, OfferOrigin.LEVER, OfferOrigin.ASHBY})


@dataclass(frozen=True, slots=True, kw_only=True)
class AtsBoard:
    provider: OfferOrigin
    organization: str
    company: str | None = None
    region: str = "global"

    def __post_init__(self) -> None:
        if self.provider not in ATS_ORIGINS:
            raise ValueError("El proveedor no es un ATS soportado.")
        if not self.organization.strip():
            raise ValueError("El tablero ATS necesita organización.")
        if self.region not in {"global", "eu"}:
            raise ValueError("La región ATS no es válida.")


@dataclass(frozen=True, slots=True, kw_only=True)
class ExternalSources:
    infojobs_enabled: bool
    ats_boards: tuple[AtsBoard, ...]
