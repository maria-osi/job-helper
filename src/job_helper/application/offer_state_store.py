"""Puerto del estado de cada oferta."""

from typing import Protocol

from job_helper.domain.offer_state import OfferState


class OfferStateStore(Protocol):
    """Guarda el estado de las ofertas por ID de LinkedIn.

    No ofrece lectura del estado ni de la fecha de una oferta. Un valor que no
    es de `OfferState` lanza `ValueError` sin escribir.
    """

    def load_known_ids(self) -> frozenset[str]: ...

    def mark_state(self, external_id: str, state: OfferState) -> None: ...

    def mark_rejected(self, external_id: str) -> None: ...

    def mark_applied(self, external_id: str) -> None: ...
