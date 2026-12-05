"""Puerto de la extracción de tecnologías que exige una oferta."""

from typing import Protocol

from job_helper.domain.skill_coverage import SkillCoverage


class TechnologyExtractionError(Exception):
    """Fallo de la extracción. El mensaje no lleva claves, URL ni textos."""


class TechnologyExtractor(Protocol):
    def extract(
        self, title: str, description: str | None, stack: str
    ) -> tuple[SkillCoverage, ...]:
        """Devuelve las habilidades que exige la oferta y su cobertura por el stack.

        Recibe el título, la descripción y el texto del stack del perfil.
        Lanza `TechnologyExtractionError` si no puede.
        """
        ...
