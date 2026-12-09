"""Catálogo de errores de dominio y fábrica para lanzarlos."""

from dataclasses import dataclass
from enum import StrEnum
from typing import NoReturn

from .risk import RiskSignal


class Kind(StrEnum):
    VALIDATION = "VALIDATION"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"


class DomainError(Exception):
    def __init__(
        self,
        *,
        kind: Kind,
        code: str,
        message: str,
        entity: str,
        field: str = "",
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.code = code
        self.message = message
        self.entity = entity
        self.field = field
        self.cause = cause


@dataclass(frozen=True, slots=True, kw_only=True)
class ReasonSpec:
    kind: Kind
    message: str


REASONS: dict[str, ReasonSpec] = {
    "weights_sum": ReasonSpec(
        kind=Kind.VALIDATION,
        message="Los pesos de la rúbrica no suman 100.",
    ),
    "risk_detected": ReasonSpec(
        kind=Kind.CONFLICT,
        message="La página muestra una señal de riesgo y se frena la ejecución.",
    ),
    "invalid": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La consulta del modelo no tiene un formato válido.",
    ),
    "empty": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La pregunta está vacía.",
    ),
    "too_long": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La pregunta pasa de 500 caracteres.",
    ),
    "figures_unsupported": ReasonSpec(
        kind=Kind.VALIDATION,
        message="El texto trae años o cifras que no están en el CV ni en el perfil.",
    ),
    "not_found": ReasonSpec(
        kind=Kind.NOT_FOUND,
        message="No hay una oferta con ese identificador en el catálogo.",
    ),
    "blocked": ReasonSpec(
        kind=Kind.CONFLICT,
        message="La ejecución está bloqueada hasta que se borre el fichero de bloqueo.",
    ),
}


def domain_error(
    label: str, reason: str, cause: BaseException | None = None
) -> DomainError:
    spec = REASONS[reason]
    entity, _, field = label.partition(".")
    error = DomainError(
        kind=spec.kind,
        code=f"{label}.{reason}",
        message=spec.message,
        entity=entity,
        field=field,
        cause=cause,
    )
    if cause is not None:
        error.__cause__ = cause
    return error


def fail(label: str, reason: str, cause: BaseException | None = None) -> NoReturn:
    raise domain_error(label, reason, cause)


class RiskDetectedError(DomainError):
    """Una página mostró una señal de riesgo (`run.risk_detected`)."""

    def __init__(self, signal: RiskSignal) -> None:
        spec = REASONS["risk_detected"]
        super().__init__(
            kind=spec.kind,
            code="run.risk_detected",
            message=spec.message,
            entity="run",
        )
        self.signal = signal


class RunBlockedError(DomainError):
    """Hay un bloqueo previo y la ejecución no empieza (`run.blocked`)."""

    def __init__(self) -> None:
        spec = REASONS["blocked"]
        super().__init__(
            kind=spec.kind,
            code="run.blocked",
            message=spec.message,
            entity="run",
        )
