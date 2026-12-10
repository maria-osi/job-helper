"""Conector real con Chrome mediante Playwright (API síncrona).

Es el único módulo del proyecto que importa Playwright.
"""

import asyncio
import re
import socket
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Locator,
    Page,
    Playwright,
    sync_playwright,
)
from playwright.sync_api import (
    Error as PlaywrightError,
)

from job_helper.infrastructure.browser.chrome_launcher import LOOPBACK
from job_helper.infrastructure.browser.chrome_session import ChromeSessionError

PROBE_TIMEOUT = 1.0
SEARCH_BOX_NAME = re.compile(
    r"(title|cargo|puesto|t[íi]tulo).*(company|companies|empresa)", re.IGNORECASE
)
"""Nombre accesible del cuadro de búsqueda de empleos, en inglés y español."""
SEARCH_BOX_PLACEHOLDER = re.compile(r"describe (el empleo|the job)", re.IGNORECASE)
"""Placeholder del cuadro del buscador semántico, en español e inglés."""


@contextmanager
def _hide_search_failure() -> Iterator[None]:
    """Convierte cualquier fallo de la búsqueda en `search_failed`, sin causa.

    El error de Playwright puede copiar el HTML del campo y la URL con las
    palabras buscadas, así que no se encadena.
    """
    try:
        yield
    except Exception:
        raise ChromeSessionError("search_failed") from None


class _PlaywrightPage:
    """Adaptador de `Page` de Playwright al puerto `BrowserPage`."""

    def __init__(self, page: Page) -> None:
        self._page = page

    @property
    def url(self) -> str:
        return self._page.url

    def goto(self, url: str) -> None:
        self._page.goto(url, wait_until="load")

    def title(self) -> str:
        return self._page.title()

    def content(self) -> str:
        return self._page.content()

    def scroll(self, pixels: int) -> None:
        self._page.mouse.wheel(0, pixels)

    def frame_urls(self) -> tuple[str, ...]:
        """URLs de los frames que están en un `<iframe>` visible.

        No navega ni interactúa con ellos. Un frame que se desprende mientras
        se lee cuenta como no visible.
        """
        urls: list[str] = []
        for frame in self._page.frames:
            if frame == self._page.main_frame:
                continue
            try:
                visible = frame.frame_element().is_visible()
            except PlaywrightError:
                continue
            if visible:
                urls.append(frame.url)
        return tuple(urls)

    def clear_search(self) -> None:
        with _hide_search_failure():
            self._search_box().fill("")

    def type_character(self, character: str) -> None:
        with _hide_search_failure():
            self._search_box().focus()
            self._page.keyboard.type(character)

    def submit_search(self) -> None:
        with _hide_search_failure():
            with self._page.expect_navigation(wait_until="load"):
                self._search_box().press("Enter")

    def _search_box(self) -> Locator:
        # `first` evita el error de modo estricto, que copia el HTML de la página.
        semantic = self._page.get_by_placeholder(SEARCH_BOX_PLACEHOLDER)
        classic = self._page.get_by_role("combobox", name=SEARCH_BOX_NAME)
        return semantic.or_(classic).first


class _PlaywrightConnection:
    def __init__(self, playwright: Playwright, browser: Browser) -> None:
        self._playwright = playwright
        self._browser = browser

    def cookies(self, url: str) -> Sequence[Mapping[str, Any]]:
        return self._context().cookies(url)

    def is_webdriver(self) -> bool:
        context = self._context()
        page = context.pages[0] if context.pages else context.new_page()
        return page.evaluate("navigator.webdriver") is True

    def page(self) -> _PlaywrightPage:
        context = self._context()
        page = context.pages[0] if context.pages else context.new_page()
        return _PlaywrightPage(page)

    def detach(self) -> None:
        """Suelta Playwright sin cerrar Chrome ni su ventana.

        Solo `playwright.stop()`: Chrome sigue vivo y se puede reconectar.
        """
        self._playwright.stop()

    def close(self) -> None:
        try:
            self._browser.close()
        finally:
            self._playwright.stop()

    def _context(self) -> BrowserContext:
        if not self._browser.contexts:
            raise RuntimeError("Chrome no expone un contexto por defecto.")
        return self._browser.contexts[0]


class PlaywrightCdpConnector:
    """Conecta con `connect_over_cdp` a `127.0.0.1:port`."""

    def connect(self, port: int) -> _PlaywrightConnection:
        """Conecta con Chrome; falla con `event_loop` si hay un bucle asyncio."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise ChromeSessionError("event_loop")
        # Falla rápido mientras Chrome no acepta conexiones, sin arrancar Playwright.
        socket.create_connection((LOOPBACK, port), timeout=PROBE_TIMEOUT).close()
        playwright = sync_playwright().start()
        try:
            browser = playwright.chromium.connect_over_cdp(f"http://{LOOPBACK}:{port}")
        except BaseException:
            playwright.stop()
            raise
        return _PlaywrightConnection(playwright, browser)
