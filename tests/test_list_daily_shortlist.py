"""`list_daily_shortlist` con dobles de sesión y de servicio, sin red ni navegador."""

import asyncio
import threading
from pathlib import Path
from typing import Any

import pytest

from job_helper.bootstrap import DailyShortlistError, list_daily_shortlist
from job_helper.bootstrap import shortlist as module
from job_helper.domain.errors import RiskDetectedError, RunBlockedError, domain_error
from job_helper.domain.risk import RiskSignal
from job_helper.infrastructure.ai.settings import AiConfigError
from job_helper.infrastructure.browser.chrome_session import ChromeSessionError
from job_helper.infrastructure.storage.criteria_file import CriteriaFileError
from job_helper.infrastructure.storage.profile_file import ProfileFileError

VALID_ENV = {"AI_API_KEY": "key-fake", "AI_CHAT_MODEL": "modelo-x"}
SENSITIVE = "valor-sensible-ficticio-123"


class FakeSession:
    def __init__(self, *, fail_on: str | None = None) -> None:
        self.fail_on = fail_on
        self.closed = 0

    def connect(self) -> None:
        if self.fail_on == "connect":
            raise ChromeSessionError("cdp_failed")

    def page(self) -> Any:
        if self.fail_on == "page":
            raise ChromeSessionError("session_missing")
        return object()

    def close(self) -> None:
        self.closed += 1


class KeepOpenFakeSession(FakeSession):
    def __init__(self, *, keep_open_error: Exception | None = None) -> None:
        super().__init__()
        self.kept = 0
        self.keep_open_error = keep_open_error

    def keep_open(self) -> None:
        self.kept += 1
        if self.keep_open_error is not None:
            raise self.keep_open_error


def raising(error: Exception) -> Any:
    def execute() -> None:
        raise error

    return execute


def call(tmp_path: Path, environ: Any, session: Any) -> Any:
    return list_daily_shortlist(
        environ=environ,
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
        session_factory=lambda: session,
    )


def use_service(monkeypatch: pytest.MonkeyPatch, execute: Any) -> None:
    monkeypatch.setattr(
        module, "build_daily_shortlist_service", lambda **kwargs: execute
    )


@pytest.mark.parametrize(
    ("environ", "field"),
    [
        ({}, "AI_API_KEY"),
        ({"AI_API_KEY": "", "AI_CHAT_MODEL": "modelo-x"}, "AI_API_KEY"),
        ({"AI_API_KEY": "key-fake"}, "AI_CHAT_MODEL"),
        ({"AI_API_KEY": "key-fake", "AI_CHAT_MODEL": "  "}, "AI_CHAT_MODEL"),
    ],
)
def test_invalid_config_fails_before_session(tmp_path: Path, environ, field) -> None:
    calls: list[str] = []

    def factory() -> Any:
        calls.append("factory")
        return FakeSession()

    with pytest.raises(DailyShortlistError) as error:
        list_daily_shortlist(
            environ=environ,
            profile_path=tmp_path / "profile.md",
            criteria_path=tmp_path / "criteria.yaml",
            data_dir=tmp_path / "data",
            session_factory=factory,
        )
    assert error.value.message == AiConfigError(field).args[0]
    assert calls == []


def test_uses_given_environ_not_os_environ(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("AI_API_KEY", "AI_CHAT_MODEL"):
        monkeypatch.delenv(name, raising=False)
    use_service(monkeypatch, lambda: ("ok",))
    assert call(tmp_path, VALID_ENV, FakeSession()) == ("ok",)


@pytest.mark.parametrize("fail_on", ["connect", "page", "execute"])
def test_closes_session_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail_on: str
) -> None:
    def execute() -> None:
        raise RunBlockedError()

    use_service(monkeypatch, execute)
    session = FakeSession(fail_on=fail_on)
    with pytest.raises(DailyShortlistError):
        call(tmp_path, VALID_ENV, session)
    assert session.closed == 1


def test_closes_session_on_success_and_returns_shortlist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shortlist = ("a", "b")
    use_service(monkeypatch, lambda: shortlist)
    session = FakeSession()
    assert call(tmp_path, VALID_ENV, session) == shortlist
    assert session.closed == 1


def test_session_factory_failure_has_nothing_to_close(tmp_path: Path) -> None:
    def factory() -> Any:
        raise RuntimeError(SENSITIVE)

    with pytest.raises(DailyShortlistError) as error:
        list_daily_shortlist(
            environ=VALID_ENV,
            profile_path=tmp_path / "profile.md",
            criteria_path=tmp_path / "criteria.yaml",
            data_dir=tmp_path / "data",
            session_factory=factory,
        )
    assert error.value.message == module.GENERIC_MESSAGE


KNOWN_ERRORS = [
    domain_error("rubric", "weights_sum"),
    RunBlockedError(),
    RiskDetectedError(RiskSignal.CAPTCHA),
    CriteriaFileError(Path("criteria.yaml"), "file_not_found", "Falta criteria."),
    ProfileFileError(Path("profile.md"), "file_not_found", "Falta perfil."),
    AiConfigError("qdrant_url"),
    ChromeSessionError("chrome_not_found"),
]


@pytest.mark.parametrize("original", KNOWN_ERRORS, ids=lambda e: type(e).__name__)
def test_known_errors_keep_their_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, original: Exception
) -> None:
    def execute() -> None:
        raise original

    use_service(monkeypatch, execute)
    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, VALID_ENV, FakeSession())
    expected = str(original)
    if isinstance(original, RiskDetectedError):
        expected = f"{expected} {module.RISK_RECOVERY_STEPS}"
    assert error.value.message == expected
    assert error.value.message.startswith(str(original))
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__ is True


def test_unknown_error_is_generic_and_leaks_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def execute() -> None:
        raise ValueError(SENSITIVE)

    use_service(monkeypatch, execute)
    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, VALID_ENV, FakeSession())
    assert error.value.message == module.GENERIC_MESSAGE
    assert SENSITIVE not in error.value.message
    assert SENSITIVE not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__ is True


def test_default_session_paths_come_from_data_dir_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: list[dict[str, Any]] = []

    def build(**kwargs: Any) -> object:
        created.append(kwargs)
        return object()

    monkeypatch.setattr(module, "ChromeSession", build)
    notebooks = tmp_path / "notebooks"
    notebooks.mkdir()
    monkeypatch.chdir(notebooks)
    data_dir = tmp_path / "data"

    module._default_session(data_dir)

    assert len(created) == 1
    assert created[0]["profile_dir"] == tmp_path / ".job-helper" / "chrome-profile"
    assert created[0]["data_dir"] == data_dir
    assert list(notebooks.iterdir()) == []


def test_default_session_is_used_without_session_factory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    received: list[Path] = []
    session = FakeSession()

    def default(data_dir: Path) -> FakeSession:
        received.append(data_dir)
        return session

    monkeypatch.setattr(module, "_default_session", default)
    use_service(monkeypatch, lambda: ())

    list_daily_shortlist(
        environ=VALID_ENV,
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
    )

    assert received == [tmp_path / "data"]
    assert session.closed == 1


def test_runs_session_in_thread_without_running_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, Any] = {}

    def has_loop() -> bool:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return False
        return True

    class ThreadSession(FakeSession):
        def connect(self) -> None:
            seen["connect"] = (threading.get_ident(), has_loop())

        def close(self) -> None:
            seen["close"] = (threading.get_ident(), has_loop())

    def execute() -> tuple[str, ...]:
        seen["execute"] = (threading.get_ident(), has_loop())
        return ("ok",)

    use_service(monkeypatch, execute)

    async def inside_loop() -> tuple[Any, int]:
        return call(tmp_path, VALID_ENV, ThreadSession()), threading.get_ident()

    result, caller = asyncio.run(inside_loop())

    assert result == ("ok",)
    assert set(seen) == {"connect", "execute", "close"}
    thread_ids = {ident for ident, _ in seen.values()}
    assert len(thread_ids) == 1
    assert caller not in thread_ids
    assert not any(loop for _, loop in seen.values())


def test_event_loop_error_reaches_notebook_as_daily_shortlist_error(
    tmp_path: Path,
) -> None:
    class LoopSession(FakeSession):
        def connect(self) -> None:
            raise ChromeSessionError("event_loop")

    session = LoopSession()

    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, VALID_ENV, session)

    assert error.value.message == str(ChromeSessionError("event_loop"))
    assert session.closed == 1


def test_risk_keeps_chrome_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_service(monkeypatch, raising(RiskDetectedError(RiskSignal.CAPTCHA)))
    session = KeepOpenFakeSession()

    with pytest.raises(DailyShortlistError):
        call(tmp_path, VALID_ENV, session)

    assert session.kept == 1
    assert session.closed == 0


def test_risk_without_keep_open_support_closes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_service(monkeypatch, raising(RiskDetectedError(RiskSignal.CAPTCHA)))
    session = FakeSession()

    with pytest.raises(DailyShortlistError):
        call(tmp_path, VALID_ENV, session)

    assert session.closed == 1


@pytest.mark.parametrize(
    "outcome",
    [
        RunBlockedError(),
        ChromeSessionError("cdp_failed"),
        ValueError(SENSITIVE),
        None,
    ],
    ids=lambda o: type(o).__name__,
)
def test_other_outcomes_close_chrome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, outcome: Exception | None
) -> None:
    if outcome is None:
        use_service(monkeypatch, lambda: ("ok",))
    else:
        use_service(monkeypatch, raising(outcome))
    session = KeepOpenFakeSession()

    try:
        call(tmp_path, VALID_ENV, session)
    except DailyShortlistError:
        assert outcome is not None

    assert session.closed == 1
    assert session.kept == 0


def test_connect_failure_closes_even_with_keep_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_service(monkeypatch, lambda: ())

    class Failing(KeepOpenFakeSession):
        def connect(self) -> None:
            raise ChromeSessionError("cdp_failed")

    session = Failing()

    with pytest.raises(DailyShortlistError):
        call(tmp_path, VALID_ENV, session)

    assert session.closed == 1
    assert session.kept == 0


def test_risk_message_has_recovery_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = RiskDetectedError(RiskSignal.CAPTCHA)
    use_service(monkeypatch, raising(original))

    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, VALID_ENV, KeepOpenFakeSession())

    message = error.value.message
    assert str(original) in message
    assert "data/run-block" in message
    assert "cierra Chrome" in message


def test_other_errors_have_no_recovery_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_service(monkeypatch, raising(RunBlockedError()))

    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, VALID_ENV, KeepOpenFakeSession())

    assert module.RISK_RECOVERY_STEPS not in error.value.message


def test_keep_open_failure_closes_and_keeps_original_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = RiskDetectedError(RiskSignal.CAPTCHA)
    use_service(monkeypatch, raising(original))
    session = KeepOpenFakeSession(keep_open_error=RuntimeError(SENSITIVE))

    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, VALID_ENV, session)

    assert str(original) in error.value.message
    assert SENSITIVE not in error.value.message
    assert session.kept == 1
    assert session.closed == 1
    assert any("keep_open" in note for note in original.__notes__)
