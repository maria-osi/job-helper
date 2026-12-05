"""`PlaywrightCdpConnector` rechaza un bucle asyncio en marcha: sin Chrome ni red."""

import asyncio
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
