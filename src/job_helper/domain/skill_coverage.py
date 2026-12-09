"""Juicio de cobertura de una habilidad que exige la oferta por el stack."""

from dataclasses import dataclass
from enum import Enum


class Coverage(Enum):
    FULL = "full"
    PARTIAL = "partial"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class SkillCoverage:
    skill: str
    coverage: Coverage
    required: bool = True
