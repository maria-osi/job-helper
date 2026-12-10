"""RunBrake con puertos en memoria y reloj falso."""

from datetime import UTC, datetime, timedelta

import pytest

from job_helper.application.run_brake import RunBrake
from job_helper.application.run_log import RunRecord, RunResult
from job_helper.domain.criteria import Limits
from job_helper.domain.errors import RiskDetectedError, RunBlockedError
from job_helper.domain.risk import RiskSignal

LIMITS = Limits(
    max_searches=3, max_offers_opened=30, max_profiles_visited=3, fit_threshold=70
)
NORMAL = ("https://www.linkedin.com/jobs/view/1", "Oferta")


class FakeBlock:
    def __init__(self, blocked: bool = False, error: OSError | None = None) -> None:
        self.blocked = blocked
        self.error = error
        self.calls: list[tuple[RiskSignal, datetime]] = []

    def is_blocked(self) -> bool:
        return self.blocked

    def block(self, signal: RiskSignal, at: datetime) -> None:
        if self.error:
            raise self.error
        self.calls.append((signal, at))


class FakeLog:
    def __init__(self, error: OSError | None = None) -> None:
        self.error = error
        self.records: list[RunRecord] = []

    def append(self, record: RunRecord) -> None:
        if self.error:
            raise self.error
        self.records.append(record)


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


def make(
    block: FakeBlock | None = None, log: FakeLog | None = None
) -> tuple[RunBrake, FakeBlock, FakeLog]:
    block = block or FakeBlock()
    log = log or FakeLog()
    return RunBrake(block, log, FakeClock()), block, log


def test_signal_blocks_logs_and_raises() -> None:
    brake, block, log = make()
    brake.start(LIMITS)
    brake.observe(*NORMAL)

    with pytest.raises(RiskDetectedError) as raised:
        brake.observe("https://www.linkedin.com/checkpoint/x", "")

    assert raised.value.signal is RiskSignal.CAPTCHA
    assert [signal for signal, _ in block.calls] == [RiskSignal.CAPTCHA]
    (record,) = log.records
    assert record.result is RunResult.BRAKED
    assert record.signal is RiskSignal.CAPTCHA
    assert len(record.pages) == 2
    assert record.max_searches == 3
    assert record.finished_at > record.started_at
    with pytest.raises(RuntimeError):
        brake.finish(RunResult.COMPLETED)


def test_finish_logs_completed_run() -> None:
    brake, block, log = make()
    brake.start(LIMITS)
    brake.observe(*NORMAL)
    brake.finish(RunResult.COMPLETED)

    (record,) = log.records
    assert record.result is RunResult.COMPLETED
    assert record.signal is None
    assert len(record.pages) == 1
    assert block.calls == []


def test_start_with_block_raises_without_logging() -> None:
    brake, _, log = make(block=FakeBlock(blocked=True))

    with pytest.raises(RunBlockedError):
        brake.start(LIMITS)

    assert log.records == []


def test_pages_are_logged_without_query_or_fragment() -> None:
    brake, _, log = make()
    brake.start(LIMITS)
    brake.observe("https://www.linkedin.com/in/ana?x=1#y", "Perfil")
    brake.finish(RunResult.COMPLETED)

    assert [page.url for page in log.records[0].pages] == [
        "https://www.linkedin.com/in/"
    ]


def test_log_uses_whitelist_sanitizing() -> None:
    brake, _, log = make()
    brake.start(LIMITS)
    brake.observe("https://www.linkedin.com/company/acme?x=1", "Empresa")
    brake.observe("https://www.linkedin.com/jobs/view/123?x=1", "Oferta")
    brake.finish(RunResult.COMPLETED)

    assert [page.url for page in log.records[0].pages] == [
        "https://www.linkedin.com/company/",
        "https://www.linkedin.com/jobs/view/123",
    ]


def test_risk_is_detected_with_raw_url_and_logged_reduced() -> None:
    brake, _, log = make()
    brake.start(LIMITS)

    with pytest.raises(RiskDetectedError):
        brake.observe("https://www.linkedin.com/checkpoint/challenge/x?a=1", "")

    assert [page.url for page in log.records[0].pages] == [
        "https://www.linkedin.com/checkpoint/"
    ]


def test_misuse_raises_runtime_error() -> None:
    brake, _, _ = make()
    with pytest.raises(RuntimeError):
        brake.observe(*NORMAL)
    with pytest.raises(RuntimeError):
        brake.finish(RunResult.COMPLETED)
    brake.start(LIMITS)
    with pytest.raises(RuntimeError):
        brake.start(LIMITS)
    brake.finish(RunResult.COMPLETED)
    with pytest.raises(RuntimeError):
        brake.observe(*NORMAL)


def test_write_errors_propagate() -> None:
    failing_block, log = FakeBlock(error=OSError("bloqueo")), FakeLog()
    brake, _, _ = make(block=failing_block, log=log)
    brake.start(LIMITS)
    with pytest.raises(OSError, match="bloqueo"):
        brake.observe("https://www.linkedin.com/checkpoint/x", "")
    assert log.records == []

    brake, _, _ = make(log=FakeLog(error=OSError("registro")))
    brake.start(LIMITS)
    with pytest.raises(OSError, match="registro"):
        brake.finish(RunResult.COMPLETED)


CHALLENGE_FRAME = "https://www.linkedin.com/checkpoint/challenge/secret-session-id-77"


def test_challenge_frame_brakes() -> None:
    brake, block, log = make()
    brake.start(LIMITS)

    with pytest.raises(RiskDetectedError) as raised:
        brake.observe(*NORMAL, frame_urls=(CHALLENGE_FRAME,))

    assert raised.value.signal is RiskSignal.CAPTCHA
    assert [signal for signal, _ in block.calls] == [RiskSignal.CAPTCHA]
    (record,) = log.records
    assert record.result is RunResult.BRAKED
    assert record.signal is RiskSignal.CAPTCHA


def test_telemetry_frame_does_not_brake() -> None:
    brake, block, log = make()
    brake.start(LIMITS)

    brake.observe(*NORMAL, frame_urls=("https://li.protechts.net/a",))

    assert block.calls == []
    assert log.records == []


def test_frame_urls_not_persisted() -> None:
    brake, block, log = make()
    brake.start(LIMITS)

    with pytest.raises(RiskDetectedError) as raised:
        brake.observe(*NORMAL, frame_urls=(CHALLENGE_FRAME,))

    persisted = repr(log.records) + repr(block.calls) + str(raised.value)
    assert "secret-session-id" not in persisted
    assert "challenge" not in persisted
    assert "checkpoint" not in persisted
