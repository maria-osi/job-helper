"""Oferta guardada en el catálogo local, sin el contacto de contratación."""

from dataclasses import dataclass
from datetime import datetime

from .job_offer import AnnualSalary
from .modality import Modality
from .scoring import Subscores
from .skill_coverage import SkillCoverage


@dataclass(frozen=True, slots=True, kw_only=True)
class CatalogedOffer:
    linkedin_id: str
    title: str
    company: str
    url: str
    modality: Modality
    salary: AnnualSalary | None
    description: str | None
    subscores: Subscores
    total: int
    saved_at: datetime
    technologies: tuple[str, ...] = ()
    skills: tuple[SkillCoverage, ...] = ()
