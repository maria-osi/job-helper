"""Publicación idempotente del top 5 en Notion, sin red."""

from collections.abc import Callable, Mapping
from datetime import date

import pytest

from job_helper.application.shortlist import OfferScore, ShortlistItem
from job_helper.domain.job_offer import JobOffer, TrustSignal
from job_helper.domain.offer_origin import OfferOrigin
from job_helper.infrastructure.notion.shortlist_publisher import (
    NOTION_VERSION,
    NotionShortlistPublisher,
)

DAY = date(2026, 12, 4)
SCORE = OfferScore(
    stack_fit=90,
    seniority=100,
    modality_and_location=75,
    salary=100,
    company_trust=60,
    company_size=100,
    total=88,
)


class FakeClient:
    def __init__(self, responses: list[object]) -> None:
        self.responses = iter(responses)
        self.calls: list[dict[str, object]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: object | None = None,
    ) -> object:
        self.calls.append(
            {"method": method, "url": url, "headers": headers, "body": body}
        )
        return next(self.responses, {})


def item(offer: JobOffer) -> ShortlistItem:
    return ShortlistItem(offer=offer, score=SCORE)


def publisher(client: FakeClient) -> NotionShortlistPublisher:
    return NotionShortlistPublisher(
        client,
        token="notion-secret",
        data_source_id="collection://data-source-id",
        api_url="https://notion.test/v1",
    )


def test_empty_shortlist_makes_no_request() -> None:
    client = FakeClient([])

    publisher(client).publish((), DAY)

    assert client.calls == []


def test_creates_row_with_scores_without_description_or_contact(
    offer: Callable[..., JobOffer],
) -> None:
    client = FakeClient([{"results": []}, {"id": "created"}])
    selected = offer(
        linkedin_id="ij-1",
        external_id="ij-1",
        source=OfferOrigin.INFOJOBS,
        description="Texto que no debe salir",
        hiring_contact="Persona que no debe salir",
        company_trust_signals=(TrustSignal.VERIFIED_PAGE,),
        url="https://www.infojobs.net/oferta/ij-1",
    )

    publisher(client).publish((item(selected),), DAY)

    assert [call["method"] for call in client.calls] == ["POST", "POST"]
    create = client.calls[1]
    assert create["url"] == "https://notion.test/v1/pages"
    assert create["headers"] == {
        "Authorization": "Bearer notion-secret",
        "Notion-Version": NOTION_VERSION,
    }
    body = create["body"]
    assert isinstance(body, dict)
    serialized = repr(body)
    assert "Texto que no debe salir" not in serialized
    assert "Persona que no debe salir" not in serialized
    assert body["parent"] == {
        "type": "data_source_id",
        "data_source_id": "data-source-id",
    }
    properties = body["properties"]
    assert properties["Puntuación"] == {"number": 88}
    assert properties["Fuente"] == {"select": {"name": "InfoJobs"}}
    assert properties["Posición"] == {"number": 1}
    assert properties["Clave"] == {
        "rich_text": [{"text": {"content": "2026-12-04:infojobs:ij-1"}}]
    }


def test_updates_existing_row_instead_of_creating_duplicate(
    offer: Callable[..., JobOffer],
) -> None:
    client = FakeClient([{"results": [{"id": "page-1"}]}, {"id": "page-1"}])

    publisher(client).publish((item(offer()),), DAY)

    assert [call["method"] for call in client.calls] == ["POST", "PATCH"]
    assert client.calls[1]["url"] == "https://notion.test/v1/pages/page-1"


def test_refuses_more_than_five_rows(offer: Callable[..., JobOffer]) -> None:
    client = FakeClient([])
    items = tuple(item(offer(linkedin_id=str(index))) for index in range(6))

    with pytest.raises(ValueError, match="cinco"):
        publisher(client).publish(items, DAY)

    assert client.calls == []
