"""Composición de fuentes externas y publicador de Notion."""

from collections.abc import Mapping

from job_helper.application.external_sources import AtsBoard, ExternalSources
from job_helper.application.offer_source import OfferSource
from job_helper.application.shortlist_publisher import ShortlistPublisher
from job_helper.composition import (
    build_external_offer_source,
    build_notion_shortlist_publisher,
)
from job_helper.domain.offer_origin import OfferOrigin


class FakeClient:
    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: object | None = None,
    ) -> object:
        raise AssertionError("la composición no debe abrir red")


def test_builders_return_ports_without_opening_network() -> None:
    client = FakeClient()
    settings = ExternalSources(
        infojobs_enabled=True,
        ats_boards=(
            AtsBoard(
                provider=OfferOrigin.GREENHOUSE,
                organization="example",
                company="Example",
            ),
        ),
    )

    source = build_external_offer_source(
        settings,
        infojobs_client_id="client",
        infojobs_client_secret="secret",
        client=client,
    )
    publisher = build_notion_shortlist_publisher(
        token="token",
        data_source_id="source-id",
        client=client,
    )

    assert isinstance(source, OfferSource)
    assert isinstance(publisher, ShortlistPublisher)
