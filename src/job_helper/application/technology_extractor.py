"""Puerto de la extracción de tecnologías que exige una oferta."""

from typing import Protocol


class TechnologyExtractionError(Exception):
    """Fallo de la extracción. El mensaje no lleva claves, URL ni textos."""


class TechnologyExtractor(Protocol):
    def extract(self, title: str, description: str | None) -> tuple[str, ...]:
        """Devuelve las tecnologías y habilidades que exige la oferta.

        Recibe solo el título y la descripción. Lanza `TechnologyExtractionError`
        si no puede.
        """
        ...
