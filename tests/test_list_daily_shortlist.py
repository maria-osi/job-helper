"""`list_daily_shortlist` con dobles de sesión y de servicio, sin red ni navegador."""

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

VALID_ENV = {"AI_BASE_URL": "https://api.example.com", "AI_API_KEY": "key-fake"}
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
        ({}, "AI_BASE_URL"),
        ({"AI_BASE_URL": "https://api.example.com", "AI_API_KEY": ""}, "AI_API_KEY"),
        ({"AI_BASE_URL": "no-es-url", "AI_API_KEY": "key-fake"}, "AI_BASE_URL"),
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
    for name in ("AI_BASE_URL", "AI_API_KEY", "AI_CHAT_MODEL"):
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
    assert error.value.message == str(original)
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
