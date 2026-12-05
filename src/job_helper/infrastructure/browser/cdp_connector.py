"""Conector real con Chrome mediante Playwright (API síncrona).

Es el único módulo del proyecto que importa Playwright.
"""

import asyncio
import socket
from collections.abc import Mapping, Sequence
from typing import Any

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    sync_playwright,
)

from job_helper.infrastructure.browser.chrome_launcher import LOOPBACK
from job_helper.infrastructure.browser.chrome_session import ChromeSessionError

PROBE_TIMEOUT = 1.0


class _PlaywrightPage:
    """Adaptador de `Page` de Playwright al puerto `BrowserPage` (solo lectura)."""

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
