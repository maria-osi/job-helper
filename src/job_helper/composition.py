"""Raíz de composición: aquí se montan las dependencias concretas."""

from job_helper.application.composite_offer_source import CompositeOfferSource
from job_helper.application.external_sources import ExternalSources
from job_helper.application.json_http import JsonHttpClient
from job_helper.application.offer_source import OfferSource
from job_helper.application.shortlist_publisher import ShortlistPublisher
from job_helper.infrastructure.browser.cdp_connector import PlaywrightCdpConnector
from job_helper.infrastructure.browser.chrome_launcher import (
    SubprocessChromeLauncher,
    find_free_port,
    is_port_free,
)
from job_helper.infrastructure.browser.chrome_session import ChromeSession
from job_helper.infrastructure.http_json import UrlLibJsonClient
from job_helper.infrastructure.notion.shortlist_publisher import (
    NotionShortlistPublisher,
)
from job_helper.infrastructure.sources.ats_offer_source import AtsOfferSource
from job_helper.infrastructure.sources.infojobs_offer_source import (
    InfoJobsOfferSource,
)


def build_external_offer_source(
    settings: ExternalSources,
    *,
    infojobs_client_id: str = "",
    infojobs_client_secret: str = "",
    client: JsonHttpClient | None = None,
) -> OfferSource:
    """Monta solo las fuentes externas habilitadas en la configuración."""
    http = client or UrlLibJsonClient()
    sources: list[OfferSource] = []
    if settings.infojobs_enabled:
        sources.append(
            InfoJobsOfferSource(
                http,
                client_id=infojobs_client_id,
                client_secret=infojobs_client_secret,
            )
        )
    if settings.ats_boards:
        sources.append(AtsOfferSource(http, settings.ats_boards))
    return CompositeOfferSource(tuple(sources))


def combine_offer_sources(*sources: OfferSource) -> OfferSource:
    """Combina LinkedIn y las fuentes externas en un único puerto."""
    return CompositeOfferSource(tuple(sources))


def build_notion_shortlist_publisher(
    *,
    token: str,
    data_source_id: str,
    client: JsonHttpClient | None = None,
) -> ShortlistPublisher:
    """Monta la salida de Notion sin leer variables de entorno."""
    return NotionShortlistPublisher(
        client or UrlLibJsonClient(),
        token=token,
        data_source_id=data_source_id,
    )


def first_login() -> None:
    """Abre Chrome visible con el perfil dedicado para iniciar sesión a mano.

    Termina cuando la persona cierra Chrome. No automatiza ningún paso.
    """
    session = ChromeSession(
        launcher=SubprocessChromeLauncher(),
        connector=PlaywrightCdpConnector(),
        find_port=find_free_port,
        port_is_free=is_port_free,
    )
    session.first_login()
