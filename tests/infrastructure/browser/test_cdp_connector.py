"""Conector y página de Playwright con dobles: sin Chrome ni red."""

import asyncio
import traceback
from typing import Any

import pytest

from job_helper.infrastructure.browser import cdp_connector
from job_helper.infrastructure.browser.cdp_connector import PlaywrightCdpConnector
from job_helper.infrastructure.browser.chrome_session import ChromeSessionError


def test_connect_inside_running_loop_raises_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    touched: list[str] = []

    def probe(*args: Any, **kwargs: Any) -> Any:
        touched.append("probe")
        raise AssertionError("No se sondea el puerto con un bucle en marcha")

    def playwright(*args: Any, **kwargs: Any) -> Any:
        touched.append("playwright")
        raise AssertionError("No se arranca Playwright con un bucle en marcha")

    monkeypatch.setattr(cdp_connector.socket, "create_connection", probe)
    monkeypatch.setattr(cdp_connector, "sync_playwright", playwright)

    async def inside_loop() -> None:
        PlaywrightCdpConnector().connect(9222)

    with pytest.raises(ChromeSessionError) as error:
        asyncio.run(inside_loop())

    assert error.value.reason == "event_loop"
    assert touched == []


class FakeFailure:
    """Lanza `error` cuando la operación llega a la etapa `stage`."""

    def __init__(self, error: Exception | None = None, stage: str = "") -> None:
        self.error = error
        self.stage = stage

    def check(self, stage: str) -> None:
        if self.error is not None and stage == self.stage:
            raise self.error


class FakeSearchBox:
    def __init__(self, events: list[str], failure: FakeFailure) -> None:
        self.events = events
        self.failure = failure

    def focus(self) -> None:
        self.failure.check("focus")
        self.events.append("focus")

    def press(self, key: str) -> None:
        self.failure.check("press")
        self.events.append(f"press {key}")


class FakeMatches:
    def __init__(self, box: FakeSearchBox) -> None:
        self.first = box


class FakeKeyboard:
    def __init__(self, events: list[str], failure: FakeFailure) -> None:
        self.events = events
        self.failure = failure

    def type(self, text: str) -> None:
        self.failure.check("type")
        self.events.append(f"type {text}")


class FakeNavigation:
    def __init__(self, events: list[str], failure: FakeFailure) -> None:
        self.events = events
        self.failure = failure

    def __enter__(self) -> None:
        self.failure.check("expect")
        self.events.append("expect")

    def __exit__(self, *args: object) -> None:
        self.failure.check("load")
        self.events.append("loaded")


class FakeRawPage:
    """Doble de la `Page` que envuelve el adaptador."""

    def __init__(self, error: Exception | None = None, stage: str = "") -> None:
        self.events: list[str] = []
        self.failure = FakeFailure(error, stage)
        self.keyboard = FakeKeyboard(self.events, self.failure)
        self.box = FakeSearchBox(self.events, self.failure)
        self.lookups: list[tuple[str, Any]] = []
        self.waits_until: list[str] = []

    def get_by_role(self, role: str, *, name: Any) -> FakeMatches:
        self.failure.check("lookup")
        self.lookups.append((role, name))
        return FakeMatches(self.box)

    def expect_navigation(self, *, wait_until: str) -> FakeNavigation:
        self.waits_until.append(wait_until)
        return FakeNavigation(self.events, self.failure)


def adapter(raw: FakeRawPage) -> Any:
    return cdp_connector._PlaywrightPage(raw)  # type: ignore[arg-type]


def test_type_character_focuses_search_box_and_types() -> None:
    raw = FakeRawPage()

    adapter(raw).type_character("ñ")

    assert raw.events == ["focus", "type ñ"]
    assert [role for role, _ in raw.lookups] == ["combobox"]


def test_submit_search_presses_enter_and_waits_for_load() -> None:
    raw = FakeRawPage()

    adapter(raw).submit_search()

    assert raw.events == ["expect", "press Enter", "loaded"]
    assert raw.waits_until == ["load"]
    assert [role for role, _ in raw.lookups] == ["combobox"]


@pytest.mark.parametrize(
    ("name", "matches"),
    [
        ("Search by title, skill, or company", True),
        ("Buscar por cargo, aptitud o empresa", True),
        ("Busca por título, aptitud o empresa", True),
        ("City, state, or zip code", False),
        ("Ciudad, provincia o código postal", False),
    ],
)
def test_search_box_name_matches_spanish_and_english(name: str, matches: bool) -> None:
    assert bool(cdp_connector.SEARCH_BOX_NAME.search(name)) is matches


LEAKED_HTML = '<input role="combobox" value="Python Developer">'
LEAKED_URL = "https://www.linkedin.com/jobs/search/?keywords=Python%20Developer"
LEAKED_FRAGMENTS = (
    LEAKED_HTML,
    LEAKED_URL,
    "<input",
    "keywords=",
    "Python Developer",
    "Python%20Developer",
)


def leaking_error(kind: type[Exception] = TimeoutError) -> Exception:
    return kind(f"waiting for {LEAKED_HTML} navigated to {LEAKED_URL}")


def assert_search_failed_without_leak(error: ChromeSessionError) -> None:
    assert error.reason == "search_failed"
    assert error.__cause__ is None
    assert error.__suppress_context__ is True
    trace = "".join(traceback.format_exception(error))
    for fragment in LEAKED_FRAGMENTS:
        assert fragment not in str(error)
        assert fragment not in trace


def test_type_character_fails_without_search_box() -> None:
    raw = FakeRawPage(leaking_error(), "focus")

    with pytest.raises(ChromeSessionError) as raised:
        adapter(raw).type_character("ñ")

    assert_search_failed_without_leak(raised.value)
    assert raw.events == []


@pytest.mark.parametrize("stage", ["lookup", "focus", "type"])
@pytest.mark.parametrize("kind", [TimeoutError, RuntimeError])
def test_type_character_error_hides_page_text(
    stage: str, kind: type[Exception]
) -> None:
    raw = FakeRawPage(leaking_error(kind), stage)

    with pytest.raises(ChromeSessionError) as raised:
        adapter(raw).type_character("ñ")

    assert_search_failed_without_leak(raised.value)


@pytest.mark.parametrize("stage", ["lookup", "expect", "press", "load"])
@pytest.mark.parametrize("kind", [TimeoutError, RuntimeError])
def test_submit_search_error_hides_keywords(stage: str, kind: type[Exception]) -> None:
    raw = FakeRawPage(leaking_error(kind), stage)

    with pytest.raises(ChromeSessionError) as raised:
        adapter(raw).submit_search()

    assert_search_failed_without_leak(raised.value)
