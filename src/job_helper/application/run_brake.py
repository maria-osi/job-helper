"""Freno de emergencia: corta la ejecución ante una señal y deja su registro."""

from collections.abc import Callable, Iterable
from datetime import datetime
from enum import Enum, auto

from job_helper.application.run_block import RunBlockStore
from job_helper.application.run_log import (
    PageVisit,
    RunLogStore,
    RunRecord,
    RunResult,
)
from job_helper.domain.criteria import Limits
from job_helper.domain.errors import RiskDetectedError, RunBlockedError
from job_helper.domain.page_url import sanitize_url
from job_helper.domain.risk import RiskSignal, detect_risk


class _State(Enum):
    NEW = auto()
    RUNNING = auto()
    ENDED = auto()


class RunBrake:
    """Freno de una ejecución: una instancia por ejecución, sin reutilizar.

    Guarda las páginas observadas entre llamadas, así que es una clase y no una
    función fábrica. Quien lo cablee debe llamar a `finish` en un `finally`.
    """

    def __init__(
        self,
        block: RunBlockStore,
        log: RunLogStore,
        clock: Callable[[], datetime],
    ) -> None:
        self._block = block
        self._log = log
        self._clock = clock
        self._state = _State.NEW
        self._started_at: datetime | None = None
        self._limits: Limits | None = None
        self._pages: list[PageVisit] = []

    def start(self, limits: Limits) -> None:
        if self._state is not _State.NEW:
            raise RuntimeError("La ejecución ya empezó o terminó.")
        if self._block.is_blocked():
            raise RunBlockedError()
        self._started_at = self._clock()
        self._limits = limits
        self._state = _State.RUNNING

    def observe(self, url: str, title: str, frame_urls: Iterable[str] = ()) -> None:
        self._require_running()
        self._pages.append(PageVisit(url=sanitize_url(url), at=self._clock()))
        signal = detect_risk(url, title, frame_urls)
        if signal is None:
            return
        self._state = _State.ENDED
        braked_at = self._clock()
        self._block.block(signal, braked_at)
        self._log.append(self._record(braked_at, signal, RunResult.BRAKED))
        raise RiskDetectedError(signal)

    def finish(self, result: RunResult) -> None:
        self._require_running()
        self._state = _State.ENDED
        self._log.append(self._record(self._clock(), None, result))

    def _require_running(self) -> None:
        if self._state is not _State.RUNNING:
            raise RuntimeError("La ejecución no está en curso.")

    def _record(
        self, finished_at: datetime, signal: RiskSignal | None, result: RunResult
    ) -> RunRecord:
        assert self._started_at is not None and self._limits is not None
        return RunRecord(
            started_at=self._started_at,
            finished_at=finished_at,
            pages=tuple(self._pages),
            max_searches=self._limits.max_searches,
            max_offers_opened=self._limits.max_offers_opened,
            max_profiles_visited=self._limits.max_profiles_visited,
            signal=signal,
            result=result,
        )
