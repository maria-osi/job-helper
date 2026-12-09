"""`NotionApiPublisher` con transporte y espera falsos: sin red ni esperas reales."""

import json
from collections.abc import Callable
from datetime import date
from typing import Any
from urllib.parse import urlsplit

import pytest

from job_helper.application.shortlist_publisher import (
    PUBLISH_ERROR_MESSAGES,
    PublishResult,
    ShortlistEntry,
    ShortlistPublishError,
)
from job_helper.domain.job_offer import TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.infrastructure.notion.notion_api_publisher import (
    DEFAULT_TIMEOUT_SECONDS,
    PUBLISH_BATCH_SIZE,
    HttpResponse,
    NotionApiPublisher,
)

DATA_SOURCE = "ds-ficticio-123"
TOKEN = "secret_TOKEN-MARCADOR-777"
LEAK = "CUERPO-RESPUESTA-MARCADOR-888"
TITLE_MARK = "TITULO-MARCADOR-111"
COMPANY_MARK = "EMPRESA-MARCADOR-222"
DAY = date(2026, 12, 9)
LINKEDIN_URL = "https://www.linkedin.com/jobs/view/4000000001"
SCHEMA_PATH = f"/v1/data_sources/{DATA_SOURCE}"
QUERY_PATH = f"{SCHEMA_PATH}/query"
PAGES_PATH = "/v1/pages"


def ok(payload: object) -> HttpResponse:
    return HttpResponse(200, None, json.dumps(payload).encode())


def status(code: int, retry_after: str | None = None) -> HttpResponse:
    return HttpResponse(code, retry_after, f'{{"message": "{LEAK}"}}'.encode())


SCHEMA_OK = ok({"properties": {"Nota": {"type": "rich_text"}}})
EMPTY_QUERY = ok({"results": []})
PAGE_CREATED = ok({"object": "page"})


class FakeNotion:
    """Registra cada petición; `overrides` fija la respuesta de un tipo."""

    def __init__(self, present: set[str] | None = None) -> None:
        self.present = present or set()
        self.calls: list[tuple[str, str, dict[str, str], bytes | None, float]] = []
        self.overrides: dict[str, list[HttpResponse | BaseException]] = {}

    def __call__(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        self.calls.append((method, url, headers, body, timeout))
        kind = self.kind(method, urlsplit(url).path)
        queue = self.overrides.get(kind)
        if queue:
            outcome = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome
        if kind == "schema":
            return SCHEMA_OK
        if kind == "query":
            target = json.loads(body or b"{}")["filter"]["url"]["equals"]
            return ok({"results": [{"id": "x"}] if target in self.present else []})
        return PAGE_CREATED

    @staticmethod
    def kind(method: str, path: str) -> str:
        if (method, path) == ("GET", SCHEMA_PATH):
            return "schema"
        if (method, path) == ("POST", QUERY_PATH):
            return "query"
        if (method, path) == ("POST", PAGES_PATH):
            return "create"
        return "other"

    def of(
        self, kind: str
    ) -> list[tuple[str, str, dict[str, str], bytes | None, float]]:
        return [c for c in self.calls if self.kind(c[0], urlsplit(c[1]).path) == kind]

    def body(self, call: tuple[Any, ...]) -> dict[str, Any]:
        return json.loads(call[3])


def make(fake: FakeNotion, **kwargs: Any) -> tuple[NotionApiPublisher, list[float]]:
    sleeps: list[float] = []
    publisher = NotionApiPublisher(
        DATA_SOURCE, TOKEN, transport=fake, sleep=sleeps.append, **kwargs
    )
    return publisher, sleeps


def entry(index: int = 1, **changes: Any) -> ShortlistEntry:
    values: dict[str, Any] = {
        "day": DAY,
        "title": f"Ingeniero {index}",
        "company": "Acme Ficticia",
        "location": "Madrid",
        "modality": Modality.HYBRID,
        "url": f"https://www.linkedin.com/jobs/view/{4000000000 + index}",
        "source": "linkedin",
        "external_id": str(4000000000 + index),
        "total": 80,
        "position": index,
        "subscores": Subscores(
            stack_fit=1,
            seniority=2,
            modality_and_location=3,
            salary=4,
            company_trust=5,
            company_size=6,
        ),
        "signals": (),
        "note": None,
    }
    values.update(changes)
    return ShortlistEntry(**values)


def error_of(publisher: NotionApiPublisher, entries: tuple[ShortlistEntry, ...]):
    with pytest.raises(ShortlistPublishError) as caught:
        publisher.publish(entries)
    return caught.value


def test_no_entries_makes_no_requests() -> None:
    fake = FakeNotion()
    publisher, sleeps = make(fake)
    assert publisher.publish(()) == PublishResult(created=0, already_present=0)
    assert fake.calls == []
    assert sleeps == []


def test_maps_entry_to_notion_properties() -> None:
    fake = FakeNotion()
    publisher, _ = make(fake)
    full = entry(
        1,
        note="Por verificar; sin descripción detallada",
        signals=(TrustSignal.VERIFIED_PAGE, TrustSignal.REPOST),
        total=77,
        position=2,
    )
    result = publisher.publish((full,))
    assert result == PublishResult(created=1, already_present=0)
    (call,) = fake.of("create")
    payload = fake.body(call)
    assert payload["parent"] == {
        "type": "data_source_id",
        "data_source_id": DATA_SOURCE,
    }
    assert payload["properties"] == {
        "Oferta": {"title": [{"text": {"content": "Ingeniero 1"}}]},
        "Clave": {
            "rich_text": [{"text": {"content": "2026-12-09:linkedin:4000000001"}}]
        },
        "Empresa": {"rich_text": [{"text": {"content": "Acme Ficticia"}}]},
        "Ubicación": {"rich_text": [{"text": {"content": "Madrid"}}]},
        "Fecha": {"date": {"start": "2026-12-09"}},
        "URL": {"url": LINKEDIN_URL.replace("4000000001", "4000000001")},
        "Posición": {"number": 2},
        "Puntuación": {"number": 77},
        "Stack": {"number": 1},
        "Seniority": {"number": 2},
        "Modalidad y ubicación": {"number": 3},
        "Salario": {"number": 4},
        "Confianza empresa": {"number": 5},
        "Tamaño empresa": {"number": 6},
        "Estado": {"select": {"name": "nuevo"}},
        "Fuente": {"select": {"name": "LinkedIn"}},
        "Modalidad": {"select": {"name": "hybrid"}},
        "Señales": {"multi_select": [{"name": "verified_page"}, {"name": "repost"}]},
        "Nota": {
            "rich_text": [
                {"text": {"content": "Por verificar; sin descripción detallada"}}
            ]
        },
    }


@pytest.mark.parametrize("modality", list(Modality))
def test_modality_uses_domain_values(modality: Modality) -> None:
    fake = FakeNotion()
    publisher, _ = make(fake)
    publisher.publish((entry(modality=modality),))
    properties = fake.body(fake.of("create")[0])["properties"]
    assert properties["Modalidad"] == {"select": {"name": modality.value}}


def test_optional_properties_are_omitted_without_value() -> None:
    fake = FakeNotion()
    publisher, _ = make(fake)
    publisher.publish((entry(location=None, signals=(), note=None),))
    properties = fake.body(fake.of("create")[0])["properties"]
    assert "Ubicación" not in properties
    assert "Señales" not in properties
    assert "Nota" not in properties


def test_source_is_linkedin_or_web() -> None:
    fake = FakeNotion()
    publisher, _ = make(fake)
    other = entry(
        2,
        url="https://empresa.example/empleo/9",
        source="empresa.example",
        external_id="https://empresa.example/empleo/9",
    )
    publisher.publish((entry(1), other))
    first, second = (fake.body(c)["properties"] for c in fake.of("create"))
    assert first["Fuente"] == {"select": {"name": "LinkedIn"}}
    assert second["Fuente"] == {"select": {"name": "Web"}}
    assert second["URL"] == {"url": "https://empresa.example/empleo/9"}
    clave = second["Clave"]["rich_text"][0]["text"]["content"]
    assert clave == "2026-12-09:empresa.example:https://empresa.example/empleo/9"


def test_query_filters_by_url_equals() -> None:
    fake = FakeNotion()
    publisher, _ = make(fake)
    item = entry(1)
    publisher.publish((item,))
    (call,) = fake.of("query")
    assert fake.body(call) == {
        "filter": {"property": "URL", "url": {"equals": item.url}},
        "page_size": 1,
    }
    assert fake.calls.index(call) < fake.calls.index(fake.of("create")[0])


def test_existing_url_is_not_created() -> None:
    first, second = entry(1), entry(2, day=date(2027, 1, 5))
    fake = FakeNotion(present={first.url})
    publisher, _ = make(fake)
    result = publisher.publish((first, second))
    assert result == PublishResult(created=1, already_present=1)
    created_urls = [fake.body(c)["properties"]["URL"]["url"] for c in fake.of("create")]
    assert created_urls == [second.url]


def test_present_url_counts_even_if_day_changes() -> None:
    old = entry(1)
    fake = FakeNotion(present={old.url})
    publisher, _ = make(fake)
    result = publisher.publish((entry(1, day=date(2027, 2, 2)),))
    assert result == PublishResult(created=0, already_present=1)
    assert fake.of("create") == []


def test_only_schema_query_and_create_requests() -> None:
    fake = FakeNotion(present={entry(2).url})
    publisher, _ = make(fake)
    publisher.publish((entry(1), entry(2), entry(3)))
    allowed = {
        ("GET", f"https://api.notion.com{SCHEMA_PATH}"),
        ("POST", f"https://api.notion.com{QUERY_PATH}"),
        ("POST", f"https://api.notion.com{PAGES_PATH}"),
    }
    assert {(c[0], c[1]) for c in fake.calls} <= allowed
    assert len(fake.of("schema")) == 1
    assert {c[0] for c in fake.calls} == {"GET", "POST"}
    for call in fake.calls:
        assert call[2]["Notion-Version"] == "2026-12-01"
        assert call[1].startswith("https://api.notion.com/v1/")
        assert call[4] == DEFAULT_TIMEOUT_SECONDS


def test_requests_have_only_allowed_fields() -> None:
    marked = entry(
        1,
        title=f"Oferta {TITLE_MARK}",
        company=f"Empresa {COMPANY_MARK}",
        note="Por verificar",
    )
    fields = set(ShortlistEntry.__dataclass_fields__)
    assert not {"description", "profile", "contact"} & fields
    fake = FakeNotion()
    publisher, _ = make(fake)
    publisher.publish((marked,))
    for call in fake.calls:
        if call[3] is None:
            continue
        text = call[3].decode()
        for forbidden in ("description", "profile", "contact", "descripción"):
            assert forbidden not in text
    create = fake.body(fake.of("create")[0])
    assert set(create) == {"parent", "properties"}
    assert set(create["properties"]) == {
        "Oferta", "Clave", "Empresa", "Ubicación", "Fecha", "URL", "Posición",
        "Puntuación", "Stack", "Seniority", "Modalidad y ubicación", "Salario",
        "Confianza empresa", "Tamaño empresa", "Estado", "Fuente", "Modalidad",
        "Nota",
    }  # fmt: skip


def test_token_only_in_authorization_header() -> None:
    fake = FakeNotion()
    publisher, _ = make(fake)
    publisher.publish((entry(1), entry(2)))
    for _method, url, headers, body, _timeout in fake.calls:
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        assert TOKEN not in url
        assert TOKEN not in (body or b"").decode()
        others = {k: v for k, v in headers.items() if k != "Authorization"}
        assert TOKEN not in json.dumps(others)


def test_splits_into_batches_of_ten() -> None:
    assert PUBLISH_BATCH_SIZE == 10
    entries = tuple(entry(i) for i in range(1, 26))
    fake = FakeNotion()
    publisher, _ = make(fake)
    result = publisher.publish(entries)
    assert result == PublishResult(created=25, already_present=0)
    assert len(fake.of("schema")) == 1
    assert len(fake.of("create")) == 25
    positions = [
        fake.body(c)["properties"]["Posición"]["number"] for c in fake.of("create")
    ]
    assert positions == list(range(1, 26))


@pytest.mark.parametrize(("fails_at", "published"), [(15, 10), (25, 20), (11, 10)])
def test_failure_in_later_batch_reports_published_urls(
    fails_at: int, published: int
) -> None:
    entries = tuple(entry(i) for i in range(1, 26))
    fake = FakeNotion()
    fake.overrides["create"] = [PAGE_CREATED] * (fails_at - 1) + [status(400)]
    publisher, _ = make(fake)
    error = error_of(publisher, entries)
    assert error.reason == "bad_request"
    assert error.published_urls == tuple(e.url for e in entries[:published])
    assert len(fake.of("create")) == fails_at
    assert len(fake.of("query")) == fails_at


def test_failure_in_second_batch_does_not_try_following_batches() -> None:
    entries = tuple(entry(i) for i in range(1, 26))
    fake = FakeNotion(present={e.url for e in entries[:10]})
    fake.overrides["query"] = [status(403)]
    publisher, _ = make(fake)
    error = error_of(publisher, entries)
    assert error.reason == "unauthorized"
    assert error.published_urls == ()


def test_failure_on_second_batch_query_keeps_first_batch() -> None:
    entries = tuple(entry(i) for i in range(1, 26))
    fake = FakeNotion()
    fake.overrides["query"] = [EMPTY_QUERY] * 10 + [status(404)]
    publisher, _ = make(fake)
    error = error_of(publisher, entries)
    assert error.reason == "not_found"
    assert error.published_urls == tuple(e.url for e in entries[:10])
    assert len(fake.of("query")) == 11


@pytest.mark.parametrize(
    "schema",
    [
        ok({"properties": {}}),
        ok({"properties": {"Nota": {"type": "select"}}}),
        ok({"properties": {"Nota": "rich_text"}}),
        ok({"properties": []}),
        ok({}),
    ],
)
def test_missing_note_property_is_explicit_error(schema: HttpResponse) -> None:
    fake = FakeNotion()
    fake.overrides["schema"] = [schema]
    publisher, _ = make(fake)
    error = error_of(publisher, (entry(1), entry(2)))
    assert error.reason == "missing_property"
    assert error.published_urls == ()
    assert str(error) == PUBLISH_ERROR_MESSAGES["missing_property"]
    assert "Nota" in str(error)
    assert len(fake.calls) == 1
    assert fake.of("query") == [] and fake.of("create") == []


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        (401, "unauthorized"),
        (403, "unauthorized"),
        (404, "not_found"),
        (400, "bad_request"),
        (302, "invalid_response"),
        (418, "invalid_response"),
        (204, "invalid_response"),
    ],
)
@pytest.mark.parametrize("kind", ["schema", "query", "create"])
def test_http_errors_map_to_fixed_reason_without_retry(
    kind: str, code: int, reason: str
) -> None:
    fake = FakeNotion()
    fake.overrides[kind] = [status(code)]
    publisher, sleeps = make(fake)
    error = error_of(publisher, (entry(1),))
    assert error.reason == reason
    assert str(error) == PUBLISH_ERROR_MESSAGES[reason]
    assert len(fake.of(kind)) == 1
    assert sleeps.count(5.0) == 0


@pytest.mark.parametrize("code", [429, 529])
def test_rate_limit_waits_retry_after_and_retries(code: int) -> None:
    fake = FakeNotion()
    fake.overrides["schema"] = [status(code, "7"), SCHEMA_OK]
    publisher, sleeps = make(fake)
    publisher.publish((entry(1),))
    assert len(fake.of("schema")) == 2
    assert sleeps[:3] == [
        7.0,
        0.4,
        0.4,
    ]  # espera, pausa del reintento, pausa de la consulta


@pytest.mark.parametrize(
    ("retry_after", "expected"),
    [(None, 5.0), ("abc", 5.0), ("999", 60.0), ("2.5", 2.5), ("-3", 5.0), ("nan", 5.0)],
)
def test_retry_after_defaults_and_cap(retry_after: str | None, expected: float) -> None:
    fake = FakeNotion()
    fake.overrides["schema"] = [status(429, retry_after), SCHEMA_OK]
    publisher, sleeps = make(fake)
    publisher.publish((entry(1),))
    assert sleeps[0] == expected


@pytest.mark.parametrize("code", [429, 529])
def test_rate_limit_gives_up_after_three_retries(code: int) -> None:
    fake = FakeNotion()
    fake.overrides["schema"] = [status(code, "1")]
    publisher, sleeps = make(fake)
    error = error_of(publisher, (entry(1),))
    assert error.reason == "rate_limited"
    assert str(error) == PUBLISH_ERROR_MESSAGES["rate_limited"]
    assert len(fake.calls) == 4
    assert sleeps == [1.0, 0.4, 1.0, 0.4, 1.0, 0.4]


def test_rate_limit_is_retried_when_creating() -> None:
    fake = FakeNotion()
    fake.overrides["create"] = [status(429, "3"), PAGE_CREATED]
    publisher, sleeps = make(fake)
    result = publisher.publish((entry(1),))
    assert result == PublishResult(created=1, already_present=0)
    assert len(fake.of("create")) == 2
    assert 3.0 in sleeps


def test_pause_between_requests_but_not_before_first() -> None:
    fake = FakeNotion()
    publisher, sleeps = make(fake)
    publisher.publish((entry(1),))
    assert len(fake.calls) == 3
    assert sleeps == [0.4, 0.4]
    publisher.publish((entry(2),))
    assert sleeps == [0.4, 0.4, 0.4, 0.4]  # la primera de la segunda llamada no pausa


@pytest.mark.parametrize("kind", ["schema", "query"])
def test_server_error_is_retried_on_reads(kind: str) -> None:
    fake = FakeNotion()
    fake.overrides[kind] = [
        status(500),
        status(502),
        status(503),
        ok(
            {"properties": {"Nota": {"type": "rich_text"}}}
            if kind == "schema"
            else {"results": []}
        ),
    ]
    publisher, sleeps = make(fake)
    result = publisher.publish((entry(1),))
    assert result == PublishResult(created=1, already_present=0)
    assert len(fake.of(kind)) == 4
    assert sleeps.count(2.0) == 3


@pytest.mark.parametrize("kind", ["schema", "query"])
def test_server_error_on_reads_gives_up_after_three_retries(kind: str) -> None:
    fake = FakeNotion()
    fake.overrides[kind] = [status(500)]
    publisher, sleeps = make(fake)
    error = error_of(publisher, (entry(1),))
    assert error.reason == "server_error"
    assert str(error) == PUBLISH_ERROR_MESSAGES["server_error"]
    assert len(fake.of(kind)) == 4
    assert sleeps.count(2.0) == 3


def test_server_error_on_create_is_not_retried() -> None:
    fake = FakeNotion()
    fake.overrides["create"] = [status(500)]
    publisher, sleeps = make(fake)
    error = error_of(publisher, (entry(1),))
    assert error.reason == "server_error"
    assert len(fake.of("create")) == 1
    assert 2.0 not in sleeps
    assert error.published_urls == ()


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (TimeoutError(f"{LEAK}"), "timeout"),
        (ConnectionError(f"{LEAK}"), "network_error"),
        (OSError(f"{LEAK}"), "network_error"),
    ],
)
def test_timeout_and_network_failures(failure: BaseException, reason: str) -> None:
    fake = FakeNotion()
    fake.overrides["query"] = [failure]
    publisher, _ = make(fake)
    error = error_of(publisher, (entry(1),))
    assert error.reason == reason
    assert str(error) == PUBLISH_ERROR_MESSAGES[reason]
    assert LEAK not in str(error)


@pytest.mark.parametrize(
    ("kind", "response"),
    [
        ("schema", HttpResponse(200, None, f"no json {LEAK}".encode())),
        ("schema", ok([1, 2])),
        ("query", HttpResponse(200, None, b"")),
        ("query", ok({"sin": "results"})),
        ("query", ok({"results": "no es lista"})),
        ("query", ok(["lista"])),
        ("create", ok({"object": "error"})),
        ("create", ok({})),
        ("create", HttpResponse(200, None, b"<html>")),
    ],
)
def test_invalid_response(kind: str, response: HttpResponse) -> None:
    fake = FakeNotion()
    fake.overrides[kind] = [response]
    publisher, _ = make(fake)
    error = error_of(publisher, (entry(1),))
    assert error.reason == "invalid_response"
    assert str(error) == PUBLISH_ERROR_MESSAGES["invalid_response"]


def test_timeout_setting_reaches_transport() -> None:
    fake = FakeNotion()
    publisher, _ = make(fake, timeout=4.5)
    publisher.publish((entry(1),))
    assert {c[4] for c in fake.calls} == {4.5}


def test_long_text_is_clipped_and_long_url_is_not() -> None:
    long_url = "https://empresa.example/" + "a" * 2500
    fake = FakeNotion()
    publisher, _ = make(fake)
    publisher.publish(
        (
            entry(
                1,
                title="t" * 2500,
                company="c" * 2500,
                location="l" * 2500,
                note="n" * 2500,
                url=long_url,
            ),
        )
    )
    properties = fake.body(fake.of("create")[0])["properties"]
    assert properties["Oferta"]["title"][0]["text"]["content"] == "t" * 2000
    for name, char in (("Empresa", "c"), ("Ubicación", "l"), ("Nota", "n")):
        assert properties[name]["rich_text"][0]["text"]["content"] == char * 2000
    assert len(properties["Clave"]["rich_text"][0]["text"]["content"]) <= 2000
    assert properties["URL"] == {"url": long_url}


def test_short_text_is_not_clipped() -> None:
    fake = FakeNotion()
    publisher, _ = make(fake)
    publisher.publish((entry(1, company="c" * 2000),))
    properties = fake.body(fake.of("create")[0])["properties"]
    assert properties["Empresa"]["rich_text"][0]["text"]["content"] == "c" * 2000


FAILURES: list[tuple[str, Callable[[FakeNotion], None]]] = [
    ("401", lambda f: f.overrides.update(create=[status(401)])),
    ("400", lambda f: f.overrides.update(query=[status(400)])),
    ("429", lambda f: f.overrides.update(schema=[status(429, "1")])),
    ("500", lambda f: f.overrides.update(schema=[status(500)])),
    ("timeout", lambda f: f.overrides.update(schema=[TimeoutError(LEAK)])),
    ("os", lambda f: f.overrides.update(schema=[OSError(LEAK)])),
    (
        "badjson",
        lambda f: f.overrides.update(query=[HttpResponse(200, None, LEAK.encode())]),
    ),
    ("note", lambda f: f.overrides.update(schema=[ok({"properties": {}})])),
]


@pytest.mark.parametrize(
    "setup", [s for _, s in FAILURES], ids=[n for n, _ in FAILURES]
)
def test_errors_and_repr_do_not_leak(setup: Callable[[FakeNotion], None]) -> None:
    fake = FakeNotion()
    setup(fake)
    publisher, _ = make(fake)
    marked = entry(1, title=f"Oferta {TITLE_MARK}", company=COMPANY_MARK)
    error = error_of(publisher, (marked,))
    shown = [str(error), repr(error), repr(error.args), repr(publisher), str(publisher)]
    for text in shown:
        for secret in (
            TOKEN,
            LEAK,
            TITLE_MARK,
            COMPANY_MARK,
            "Bearer",
            "Authorization",
        ):
            assert secret not in text
    assert error.__cause__ is None
    assert error.__context__ is None or error.__suppress_context__
    assert error.reason in PUBLISH_ERROR_MESSAGES
    assert error.args == (PUBLISH_ERROR_MESSAGES[error.reason],)


def test_publisher_repr_hides_token_and_ids() -> None:
    publisher, _ = make(FakeNotion())
    for text in (repr(publisher), str(publisher)):
        assert TOKEN not in text
        assert DATA_SOURCE not in text
