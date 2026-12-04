"""Modalidad de trabajo de una oferta."""

from enum import StrEnum


class Modality(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"
