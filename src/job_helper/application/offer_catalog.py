"""Puerto del catálogo local de ofertas puntuadas."""

from datetime import datetime
from typing import Protocol

from job_helper.domain.cataloged_offer import CatalogedOffer


class OfferCatalogError(Exception):
    """Fallo del catálogo. El mensaje no lleva rutas ni textos de ofertas."""


class OfferCatalog(Protocol):
    def save(self, offer: CatalogedOffer) -> None:
        """Guarda la oferta y reemplaza la anterior con el mismo `external_id`."""
        ...

    def list_offers(self) -> tuple[CatalogedOffer, ...]: ...

    def suppress_before(self, cutoff: datetime) -> int:
        """Borra las ofertas vistas antes de `cutoff` y devuelve cuántas."""
        ...
