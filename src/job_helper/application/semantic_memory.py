"""Puertos de la memoria semántica y de su conservación."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


class SemanticMemoryError(Exception):
    """Fallo de la memoria. El mensaje no lleva claves ni textos."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MemorizedOffer:
    """Lo único que se guarda de una oferta; no incluye el contacto."""

    external_id: str
    title: str
    company: str
    url: str
    description: str | None
    total: int


@dataclass(frozen=True, slots=True, kw_only=True)
class StoredOffer:
    memory_id: str
    saved_at: datetime | None


class SemanticMemory(Protocol):
    def save_profile(self, text: str) -> None:
        """Guarda el perfil y reemplaza la copia anterior."""
        ...

    def save_offer(self, offer: MemorizedOffer) -> None: ...


class OfferMemoryRetention(Protocol):
    def list_saved_offers(self) -> tuple[StoredOffer, ...]: ...

    def suppress(self, memory_ids: tuple[str, ...]) -> None:
        """Borra vector e historial de cada oferta; repetirlo es seguro."""
        ...
