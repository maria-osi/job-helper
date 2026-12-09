"""Puerto de la fuente de ofertas."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.volume_budget import VolumeBudget


@dataclass(frozen=True)
class CollectionResult:
    """Ofertas que superaron el segundo filtro, en orden, y el presupuesto final."""

    offers: tuple[JobOffer, ...]
    budget: VolumeBudget
    skipped: int = 0
    """Filas de la fuente omitidas por no tener un enlace legible."""


@runtime_checkable
class OfferSource(Protocol):
    """Recoge ofertas de una fuente según los criterios."""

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        """Recoge las ofertas nuevas; `seen_ids` son los IDs ya conocidos."""
        ...
