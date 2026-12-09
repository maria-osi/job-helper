"""Puerto de la publicación de la lista de ofertas en un destino externo."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from job_helper.domain.job_offer import TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores


@dataclass(frozen=True, slots=True, kw_only=True)
class ShortlistEntry:
    """Lo único que sale hacia el destino de cada oferta elegida.

    No tiene campo para la descripción, el perfil ni el contacto.
    """

    day: date
    title: str
    company: str
    location: str | None
    modality: Modality
    url: str
    source: str
    external_id: str
    total: int
    position: int
    """Lugar por total entre todas las elegidas de la ejecución; 1 es la mejor."""
    subscores: Subscores
    signals: tuple[TrustSignal, ...]
    note: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class PublishResult:
    created: int
    already_present: int


PUBLISH_ERROR_MESSAGES = {
    "unauthorized": "El destino rechazó las credenciales o la base no está compartida.",
    "not_found": "El destino no encontró la base o el recurso.",
    "bad_request": "El destino rechazó la petición.",
    "rate_limited": "El destino limitó las peticiones y se agotaron los reintentos.",
    "server_error": "El destino falló.",
    "timeout": "La petición al destino superó el tiempo máximo.",
    "network_error": "No se pudo conectar con el destino.",
    "invalid_response": "El destino devolvió una respuesta inesperada.",
    "missing_property": "A la base de destino le falta la propiedad de texto «Nota».",
}


class ShortlistPublishError(Exception):
    """Fallo de la publicación. El mensaje es fijo por `reason`.

    `published_urls` son las URL de los lotes ya publicados por completo antes
    del fallo. Nunca lleva claves, URL, títulos ni cuerpos de respuesta.
    """

    def __init__(self, reason: str, published_urls: tuple[str, ...] = ()) -> None:
        super().__init__(
            PUBLISH_ERROR_MESSAGES.get(reason, "La publicación de la lista falló.")
        )
        self.reason = reason
        self.published_urls = published_urls


class ShortlistPublisher(Protocol):
    def publish(self, entries: tuple[ShortlistEntry, ...]) -> PublishResult:
        """Publica las entradas sin duplicar las ya presentes.

        Sin entradas devuelve `PublishResult(0, 0)`. Si falla, lanza
        `ShortlistPublishError` con las URL de los lotes ya publicados.
        """
        ...
