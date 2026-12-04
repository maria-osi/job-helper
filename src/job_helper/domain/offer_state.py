"""Estado de una oferta para la persona."""

from enum import StrEnum


class OfferState(StrEnum):
    VISTO = "visto"
    RECHAZADO = "rechazado"
    APLICADO = "aplicado"
