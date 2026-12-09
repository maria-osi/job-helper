"""Publicador de la lista de ofertas en una base de Notion, con la API REST.

Usa `urllib` y un transporte inyectable. Contrastado con developers.notion.com
el 2026-12-09: versión de la API `2026-12-01` (cabecera `Notion-Version`),
`parent` con `data_source_id`, consulta con filtro de propiedad `url` y
`equals`, y texto de un `rich_text` de hasta 2 000 caracteres.

Solo hace tres peticiones: `GET` del esquema, `POST` de consulta y `POST` de
creación de página. Ningún `PATCH` ni `DELETE`. Todo fallo sube como
`ShortlistPublishError` con mensaje fijo y sin causa encadenada, para que
ninguna traza muestre el token, la URL, los títulos ni la respuesta.
"""

import json
import math
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from job_helper.application.shortlist_publisher import (
    PublishResult,
    ShortlistEntry,
    ShortlistPublishError,
)
from job_helper.domain.offer_identity import identify_offer

NOTION_API_URL = "https://api.notion.com/v1"
NOTION_API_VERSION = "2026-12-01"
USER_AGENT = "job-helper/0.1"
PUBLISH_BATCH_SIZE = 10
DEFAULT_TIMEOUT_SECONDS = 30.0
MAX_RETRIES = 3
DEFAULT_RETRY_SECONDS = 5.0
MAX_RETRY_SECONDS = 60.0
SERVER_RETRY_SECONDS = 2.0
REQUEST_PAUSE_SECONDS = 0.4
MAX_TEXT_LENGTH = 2000

_NOTE_PROPERTY = "Nota"
_STATE_NEW = "nuevo"
_SOURCE_LINKEDIN = "LinkedIn"
_SOURCE_WEB = "Web"
# La fuente de LinkedIn la fija el dominio al identificar una oferta.
_LINKEDIN_SOURCE = identify_offer("https://www.linkedin.com/jobs/view/1").source
_RATE_LIMIT_CODES = (429, 529)


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status: int
    retry_after: str | None
    body: bytes


Transport = Callable[[str, str, dict[str, str], bytes | None, float], HttpResponse]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Una redirección es un fallo: el token no sale hacia otro destino."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _send(
    method: str,
    url: str,
    headers: dict[str, str],
    body: bytes | None,
    timeout: float,
) -> HttpResponse:
    """Transporte real. Un código de error HTTP es una respuesta, no una excepción.

    Un tiempo vencido sube como `TimeoutError`, aunque `urllib` lo envuelva en
    `URLError`; el resto de fallos de red suben como `OSError`.
    """
    request = urllib.request.Request(  # noqa: S310
        url, data=body, headers=headers, method=method
    )
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as response:
            return HttpResponse(
                status=response.status,
                retry_after=response.headers.get("retry-after"),
                body=response.read(),
            )
    except urllib.error.HTTPError as error:
        return HttpResponse(
            status=error.code,
            retry_after=error.headers.get("retry-after") if error.headers else None,
            body=b"",
        )
    except urllib.error.URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise TimeoutError from None
        raise OSError from None


def _retry_seconds(retry_after: str | None) -> float:
    try:
        seconds = float(retry_after)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return DEFAULT_RETRY_SECONDS
    if math.isnan(seconds) or seconds < 0:
        return DEFAULT_RETRY_SECONDS
    return min(seconds, MAX_RETRY_SECONDS)


def _clip(text: str) -> str:
    return text[:MAX_TEXT_LENGTH]


def _rich_text(text: str) -> dict[str, Any]:
    return {"rich_text": [{"text": {"content": _clip(text)}}]}


def _number(value: int) -> dict[str, Any]:
    return {"number": value}


def _select(name: str) -> dict[str, Any]:
    return {"select": {"name": name}}


def _entry_properties(entry: ShortlistEntry) -> dict[str, Any]:
    subscores = entry.subscores
    source = _SOURCE_LINKEDIN if entry.source == _LINKEDIN_SOURCE else _SOURCE_WEB
    properties: dict[str, Any] = {
        "Oferta": {"title": [{"text": {"content": _clip(entry.title)}}]},
        "Clave": _rich_text(
            f"{entry.day.isoformat()}:{entry.source}:{entry.external_id}"
        ),
        "Empresa": _rich_text(entry.company),
        "Fecha": {"date": {"start": entry.day.isoformat()}},
        "URL": {"url": entry.url},
        "Posición": _number(entry.position),
        "Puntuación": _number(entry.total),
        "Stack": _number(subscores.stack_fit),
        "Seniority": _number(subscores.seniority),
        "Modalidad y ubicación": _number(subscores.modality_and_location),
        "Salario": _number(subscores.salary),
        "Confianza empresa": _number(subscores.company_trust),
        "Tamaño empresa": _number(subscores.company_size),
        "Estado": _select(_STATE_NEW),
        "Fuente": _select(source),
        "Modalidad": _select(entry.modality.value),
    }
    if entry.location:
        properties["Ubicación"] = _rich_text(entry.location)
    if entry.signals:
        properties["Señales"] = {
            "multi_select": [{"name": signal.value} for signal in entry.signals]
        }
    if entry.note:
        properties[_NOTE_PROPERTY] = _rich_text(entry.note)
    return properties


class NotionApiPublisher:
    def __init__(
        self,
        data_source_id: str,
        api_token: str,
        transport: Transport = _send,
        sleep: Callable[[float], None] = time.sleep,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._data_source_id = data_source_id
        self.__api_token = api_token
        self._transport = transport
        self._sleep = sleep
        self._timeout = timeout
        self._first_request = True

    def __repr__(self) -> str:
        return "NotionApiPublisher()"

    def publish(self, entries: tuple[ShortlistEntry, ...]) -> PublishResult:
        if not entries:
            return PublishResult(created=0, already_present=0)
        self._first_request = True
        self._check_note_property()
        created = 0
        already_present = 0
        published: list[str] = []
        try:
            for start in range(0, len(entries), PUBLISH_BATCH_SIZE):
                batch = entries[start : start + PUBLISH_BATCH_SIZE]
                for entry in batch:
                    if self._is_present(entry.url):
                        already_present += 1
                    else:
                        self._create(entry)
                        created += 1
                published.extend(entry.url for entry in batch)
        except ShortlistPublishError as error:
            raise ShortlistPublishError(error.reason, tuple(published)) from None
        return PublishResult(created=created, already_present=already_present)

    def _check_note_property(self) -> None:
        schema = self._request("GET", f"/data_sources/{self._data_source_id}", None)
        properties = schema.get("properties")
        note = properties.get(_NOTE_PROPERTY) if isinstance(properties, dict) else None
        if not isinstance(note, dict) or note.get("type") != "rich_text":
            raise ShortlistPublishError("missing_property")

    def _is_present(self, url: str) -> bool:
        payload = {
            "filter": {"property": "URL", "url": {"equals": url}},
            "page_size": 1,
        }
        result = self._request(
            "POST", f"/data_sources/{self._data_source_id}/query", payload
        )
        results = result.get("results")
        if not isinstance(results, list):
            raise ShortlistPublishError("invalid_response")
        return bool(results)

    def _create(self, entry: ShortlistEntry) -> None:
        payload = {
            "parent": {
                "type": "data_source_id",
                "data_source_id": self._data_source_id,
            },
            "properties": _entry_properties(entry),
        }
        page = self._request("POST", "/pages", payload, retry_server_errors=False)
        if page.get("object") != "page":
            raise ShortlistPublishError("invalid_response")

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None,
        *,
        retry_server_errors: bool = True,
    ) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.__api_token}",
            "Notion-Version": NOTION_API_VERSION,
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        rate_retries = 0
        server_retries = 0
        while True:
            if not self._first_request:
                self._sleep(REQUEST_PAUSE_SECONDS)
            self._first_request = False
            response = self._call(method, f"{NOTION_API_URL}{path}", headers, body)
            status = response.status
            if status == 200:
                return self._parse(response.body)
            if status in _RATE_LIMIT_CODES:
                if rate_retries == MAX_RETRIES:
                    raise ShortlistPublishError("rate_limited")
                self._sleep(_retry_seconds(response.retry_after))
                rate_retries += 1
                continue
            if 500 <= status < 600:
                if not retry_server_errors or server_retries == MAX_RETRIES:
                    raise ShortlistPublishError("server_error")
                self._sleep(SERVER_RETRY_SECONDS)
                server_retries += 1
                continue
            if status in (401, 403):
                raise ShortlistPublishError("unauthorized")
            if status == 404:
                raise ShortlistPublishError("not_found")
            if status == 400:
                raise ShortlistPublishError("bad_request")
            raise ShortlistPublishError("invalid_response")

    def _call(
        self, method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> HttpResponse:
        try:
            return self._transport(method, url, headers, body, self._timeout)
        except TimeoutError:
            raise ShortlistPublishError("timeout") from None
        except OSError:
            raise ShortlistPublishError("network_error") from None

    @staticmethod
    def _parse(body: bytes) -> dict[str, Any]:
        try:
            parsed = json.loads(body)
        except ValueError:
            raise ShortlistPublishError("invalid_response") from None
        if not isinstance(parsed, dict):
            raise ShortlistPublishError("invalid_response")
        return parsed
