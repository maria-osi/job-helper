"""Modalidad de trabajo de una oferta."""

from enum import StrEnum

from .text_match import normalize


class Modality(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


MODALITY_TEXTS: dict[Modality, tuple[str, ...]] = {
    Modality.REMOTE: ("en remoto", "remoto", "remote"),
    Modality.HYBRID: ("híbrido", "hybrid"),
    Modality.ONSITE: ("presencial", "on-site", "onsite"),
}
"""Textos de cada modalidad; el primero es el que se escribe al buscar."""


def find_modality(text: str) -> Modality | None:
    """Devuelve la modalidad cuyo texto es `text`, sin mayúsculas ni tildes."""
    wanted = normalize(text).strip()
    for modality, texts in MODALITY_TEXTS.items():
        if any(normalize(known) == wanted for known in texts):
            return modality
    return None
