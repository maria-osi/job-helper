"""Catálogo de errores de dominio y fábrica para lanzarlos."""

from dataclasses import dataclass
from enum import StrEnum
from typing import NoReturn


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
