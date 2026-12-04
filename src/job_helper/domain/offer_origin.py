"""Origen estable de una oferta de empleo."""

from enum import StrEnum


class OfferOrigin(StrEnum):
    """Fuente pública desde la que se obtuvo la oferta."""

    LINKEDIN = "linkedin"
    INFOJOBS = "infojobs"
    INDEED = "indeed"
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
