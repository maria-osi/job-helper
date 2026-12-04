"""Registro de ejecuciones y puerto para guardarlo."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from job_helper.domain.risk import RiskSignal


class RunResult(StrEnum):
    COMPLETED = "completed"
    BRAKED = "braked"


@dataclass(frozen=True, slots=True, kw_only=True)
class PageVisit:
    """Una página vista: su URL ya saneada y cuándo."""

    url: str
    at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class RunRecord:
    started_at: datetime
    finished_at: datetime
    pages: tuple[PageVisit, ...]
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int
    signal: RiskSignal | None
    result: RunResult


class RunLogStore(Protocol):
    """Añade un registro por ejecución."""

    def append(self, record: RunRecord) -> None: ...
