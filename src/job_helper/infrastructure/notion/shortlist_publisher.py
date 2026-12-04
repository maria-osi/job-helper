"""Publica el top 5 diario en una base de datos de Notion."""

from datetime import date

from job_helper.application.json_http import JsonHttpClient
from job_helper.application.shortlist import ShortlistItem
from job_helper.domain.offer_origin import OfferOrigin

DEFAULT_API_URL = "https://api.notion.com/v1"
NOTION_VERSION = "2026-03-11"
SOURCE_LABELS = {
    OfferOrigin.LINKEDIN: "LinkedIn",
    OfferOrigin.INFOJOBS: "InfoJobs",
    OfferOrigin.INDEED: "Indeed",
    OfferOrigin.GREENHOUSE: "Greenhouse",
    OfferOrigin.LEVER: "Lever",
    OfferOrigin.ASHBY: "Ashby",
}


class NotionResponseError(Exception):
    """La respuesta de Notion no tiene la forma esperada."""

    def __init__(self) -> None:
        super().__init__("La respuesta de Notion no es válida.")


class NotionShortlistPublisher:
    """Hace upsert por fecha y clave global, sin publicar texto sensible."""

    def __init__(
        self,
        client: JsonHttpClient,
        *,
        token: str,
        data_source_id: str,
        api_url: str = DEFAULT_API_URL,
    ) -> None:
        if not token:
            raise ValueError("Notion necesita un token de integración.")
        normalized_id = data_source_id.removeprefix("collection://").strip()
        if not normalized_id:
            raise ValueError("Notion necesita el ID de la fuente de datos.")
        self._client = client
        self._data_source_id = normalized_id
        self._api_url = api_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Notion-Version": NOTION_VERSION,
        }

    def publish(self, items: tuple[ShortlistItem, ...], day: date) -> None:
        if len(items) > 5:
            raise ValueError("La shortlist de Notion no puede superar cinco ofertas.")
        for rank, item in enumerate(items, start=1):
            key = f"{day.isoformat()}:{item.offer.identity}"
            page_id = self._find_page(key)
            properties = _properties(item, day, rank, key)
            if page_id is None:
                self._client.request(
                    "POST",
                    f"{self._api_url}/pages",
                    headers=self._headers,
                    body={
                        "parent": {
                            "type": "data_source_id",
                            "data_source_id": self._data_source_id,
                        },
                        "properties": properties,
                    },
                )
            else:
                self._client.request(
                    "PATCH",
                    f"{self._api_url}/pages/{page_id}",
                    headers=self._headers,
                    body={"properties": properties},
                )

    def _find_page(self, key: str) -> str | None:
        response = self._client.request(
            "POST",
            f"{self._api_url}/data_sources/{self._data_source_id}/query",
            headers=self._headers,
            body={
                "filter": {
                    "property": "Clave",
                    "rich_text": {"equals": key},
                },
                "page_size": 1,
            },
        )
        if not isinstance(response, dict) or not isinstance(
            response.get("results"), list
        ):
            raise NotionResponseError()
        results = response["results"]
        if not results:
            return None
        first = results[0]
        if not isinstance(first, dict) or not isinstance(first.get("id"), str):
            raise NotionResponseError()
        return first["id"]


def _properties(
    item: ShortlistItem, day: date, rank: int, key: str
) -> dict[str, object]:
    offer, score = item.offer, item.score
    return {
        "Oferta": _title(offer.title),
        "Fecha": {"date": {"start": day.isoformat()}},
        "Posición": {"number": rank},
        "Puntuación": {"number": score.total},
        "Empresa": _rich_text(offer.company),
        "Ubicación": _rich_text(offer.location or ""),
        "Modalidad": {"select": {"name": offer.modality.value}},
        "Fuente": {"select": {"name": SOURCE_LABELS[offer.source]}},
        "URL": {"url": offer.url},
        "Estado": {"select": {"name": "nuevo"}},
        "Stack": {"number": score.stack_fit},
        "Seniority": {"number": score.seniority},
        "Modalidad y ubicación": {"number": score.modality_and_location},
        "Salario": {"number": score.salary},
        "Confianza empresa": {"number": score.company_trust},
        "Tamaño empresa": {"number": score.company_size},
        "Señales": {
            "multi_select": [
                {"name": signal.value} for signal in offer.company_trust_signals
            ]
        },
        "Clave": _rich_text(key),
    }


def _title(value: str) -> dict[str, object]:
    return {"title": [{"text": {"content": value[:2000]}}]}


def _rich_text(value: str) -> dict[str, object]:
    return {"rich_text": [{"text": {"content": value[:2000]}}]}
