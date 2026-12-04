"""`pause` delega la espera en `time.sleep` sin esperar de verdad."""

import time

import pytest

from job_helper.infrastructure.browser.pause import pause


def test_pause_delegates_to_time_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[float] = []
    monkeypatch.setattr(time, "sleep", calls.append)

    pause(1.5)

    assert calls == [1.5]
