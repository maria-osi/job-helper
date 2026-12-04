"""Puerto que entrega los criterios de búsqueda."""

from typing import Protocol

from job_helper.domain.criteria import Criteria


class CriteriaSource(Protocol):
    def read(self) -> Criteria: ...
