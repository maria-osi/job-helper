"""Conector y página de Playwright con dobles: sin Chrome ni red."""

import asyncio
import traceback
from typing import Any

import pytest
from playwright.sync_api import Error as PlaywrightError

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
    def __init__(
        self, events: list[str], failure: FakeFailure, present: bool = True
    ) -> None:
        self.events = events
        self.failure = failure
        self.present = present

    def _act(self, stage: str, event: str) -> None:
        self.failure.check(stage)
        if not self.present:
            raise leaking_error()
        self.events.append(event)

    def focus(self) -> None:
        self._act("focus", "focus")

    def fill(self, value: str) -> None:
        self._act("fill", f"fill {value!r}")

    def press(self, key: str) -> None:
        self._act("press", f"press {key}")


class FakeMatches:
    """Doble de `Locator`: `or_` une coincidencias y `first` toma la primera."""

    def __init__(self, boxes: list[FakeSearchBox], missing: FakeSearchBox) -> None:
        self.boxes = boxes
        self.missing = missing

    def or_(self, other: "FakeMatches") -> "FakeMatches":
        return FakeMatches(self.boxes + other.boxes, self.missing)

    @property
    def first(self) -> FakeSearchBox:
        return self.boxes[0] if self.boxes else self.missing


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
    """Doble de la `Page` que envuelve el adaptador.

    `boxes` dice qué cuadros tiene la página: `semantic`, `classic` o ninguno.
    """

    def __init__(
        self,
        error: Exception | None = None,
        stage: str = "",
        boxes: tuple[str, ...] = ("classic",),
    ) -> None:
        self.events: list[str] = []
        self.failure = FakeFailure(error, stage)
        self.keyboard = FakeKeyboard(self.events, self.failure)
        self.boxes = {kind: FakeSearchBox(self.events, self.failure) for kind in boxes}
        self.missing = FakeSearchBox(self.events, self.failure, present=False)
        self.lookups: list[tuple[str, Any]] = []
        self.waits_until: list[str] = []

    def _matches(self, kind: str) -> FakeMatches:
        found = [self.boxes[kind]] if kind in self.boxes else []
        return FakeMatches(found, self.missing)

    def get_by_role(self, role: str, *, name: Any) -> FakeMatches:
        self.failure.check("lookup")
        self.lookups.append((role, name))
        return self._matches("classic")

    def get_by_placeholder(self, text: Any) -> FakeMatches:
        self.failure.check("lookup")
        self.lookups.append(("placeholder", text))
        return self._matches("semantic")

    def expect_navigation(self, *, wait_until: str) -> FakeNavigation:
        self.waits_until.append(wait_until)
        return FakeNavigation(self.events, self.failure)


def adapter(raw: FakeRawPage) -> Any:
    return cdp_connector._PlaywrightPage(raw)  # type: ignore[arg-type]


def test_type_character_focuses_search_box_and_types() -> None:
    raw = FakeRawPage()

    adapter(raw).type_character("ñ")

    assert raw.events == ["focus", "type ñ"]
    assert {kind for kind, _ in raw.lookups} == {"placeholder", "combobox"}


def test_submit_search_presses_enter_and_waits_for_load() -> None:
    raw = FakeRawPage()

    adapter(raw).submit_search()

    assert raw.events == ["expect", "press Enter", "loaded"]
    assert raw.waits_until == ["load"]
    assert {kind for kind, _ in raw.lookups} == {"placeholder", "combobox"}


@pytest.mark.parametrize("box", ["semantic", "classic"])
@pytest.mark.parametrize(
    ("operation", "events"),
    [
        (lambda page: page.clear_search(), ["fill ''"]),
        (lambda page: page.type_character("a"), ["focus", "type a"]),
        (lambda page: page.submit_search(), ["expect", "press Enter", "loaded"]),
    ],
    ids=["clear", "type", "submit"],
)
def test_each_operation_works_on_either_box_without_clicks(
    box: str, operation: Any, events: list[str]
) -> None:
    # El doble no tiene `click`: cualquier clic haría fallar la operación.
    raw = FakeRawPage(boxes=(box,))

    operation(adapter(raw))

    assert raw.events == events


@pytest.mark.parametrize(
    "operation",
    [
        lambda page: page.clear_search(),
        lambda page: page.type_character("a"),
        lambda page: page.submit_search(),
    ],
    ids=["clear", "type", "submit"],
)
def test_operation_without_any_box_fails_without_leak(operation: Any) -> None:
    raw = FakeRawPage(boxes=())

    with pytest.raises(ChromeSessionError) as raised:
        operation(adapter(raw))

    assert_search_failed_without_leak(raised.value)


@pytest.mark.parametrize("stage", ["lookup", "fill"])
@pytest.mark.parametrize("kind", [TimeoutError, RuntimeError])
def test_clear_search_error_hides_page_text(stage: str, kind: type[Exception]) -> None:
    raw = FakeRawPage(leaking_error(kind), stage)

    with pytest.raises(ChromeSessionError) as raised:
        adapter(raw).clear_search()

    assert_search_failed_without_leak(raised.value)


@pytest.mark.parametrize(
    ("placeholder", "matches"),
    [
        ("Describe el empleo que te gustaría", True),
        ("Describe the job you want", True),
        ("Ciudad, provincia o código postal", False),
        ("Search by title, skill, or company", False),
    ],
)
def test_search_box_placeholder_matches_spanish_and_english(
    placeholder: str, matches: bool
) -> None:
    pattern = cdp_connector.SEARCH_BOX_PLACEHOLDER

    assert bool(pattern.search(placeholder)) is matches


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


class FakeFrameElement:
    def __init__(self, visible: bool | Exception) -> None:
        self.visible = visible

    def is_visible(self) -> bool:
        if isinstance(self.visible, Exception):
            raise self.visible
        return self.visible


class FakeFrame:
    def __init__(self, url: str, visible: bool | Exception = True) -> None:
        self.url = url
        self.element = FakeFrameElement(visible)

    def frame_element(self) -> FakeFrameElement:
        return self.element


class FakeFramesPage:
    """Doble de `Page` con marco principal y frames; sin navegar ni interactuar."""

    def __init__(self, *children: FakeFrame) -> None:
        self.main_frame = FakeFrame("https://www.linkedin.com/jobs/")
        self.frames = [self.main_frame, *children]


def test_frame_urls_only_visible_iframes() -> None:
    raw = FakeFramesPage(
        FakeFrame("https://frames.example/visible", visible=True),
        FakeFrame("https://frames.example/hidden", visible=False),
    )

    assert adapter(raw).frame_urls() == ("https://frames.example/visible",)


def test_frame_urls_without_iframes_is_empty() -> None:
    assert adapter(FakeFramesPage()).frame_urls() == ()


def test_frame_detached_while_reading_counts_as_not_visible() -> None:
    raw = FakeFramesPage(
        FakeFrame("https://frames.example/gone", visible=PlaywrightError("detached")),
        FakeFrame("https://frames.example/visible"),
    )

    assert adapter(raw).frame_urls() == ("https://frames.example/visible",)


def test_frame_urls_other_errors_propagate() -> None:
    raw = FakeFramesPage(FakeFrame("https://frames.example/x", RuntimeError("fallo")))

    with pytest.raises(RuntimeError, match="fallo"):
        adapter(raw).frame_urls()


class FakeBrowser:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    def close(self) -> None:
        self.events.append("browser.close")


class FakePlaywright:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    def stop(self) -> None:
        self.events.append("playwright.stop")


def test_detach_only_stops_playwright_and_keeps_chrome() -> None:
    events: list[str] = []
    connection = cdp_connector._PlaywrightConnection(
        FakePlaywright(events),  # type: ignore[arg-type]
        FakeBrowser(events),  # type: ignore[arg-type]
    )

    connection.detach()

    assert events == ["playwright.stop"]


def test_close_closes_browser_then_stops_playwright() -> None:
    events: list[str] = []
    connection = cdp_connector._PlaywrightConnection(
        FakePlaywright(events),  # type: ignore[arg-type]
        FakeBrowser(events),  # type: ignore[arg-type]
    )

    connection.close()

    assert events == ["browser.close", "playwright.stop"]
