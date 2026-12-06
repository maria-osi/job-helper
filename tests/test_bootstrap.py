"""Raíz de composición: monta sin red ni navegador y valida antes de montar."""

import sys
from pathlib import Path
from typing import Any

import pytest

from job_helper.bootstrap import (
    build_daily_shortlist_service,
    build_purge_old_offers_service,
    first_login,
)
from job_helper.bootstrap import shortlist as shortlist_module
from job_helper.bootstrap.project_root import ProjectRootError
from job_helper.infrastructure.ai.settings import AiConfigError, AiSettings
from job_helper.infrastructure.browser.pause import pause

VALID = AiSettings(api_key="k", chat_model="modelo-x")


class UntouchedPage:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"La página no se toca al montar: {name}")


def test_service_builds_without_network(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"

    shortlist = build_daily_shortlist_service(
        page=UntouchedPage(),  # type: ignore[arg-type]
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=data_dir,
        ai=VALID,
    )
    purge = build_purge_old_offers_service(data_dir=data_dir, ai=VALID)

    assert callable(shortlist)
    assert callable(purge)
    assert not data_dir.exists()


def test_invalid_settings_fail_before_browser(tmp_path: Path) -> None:
    invalid = AiSettings(api_key="k", chat_model="")

    with pytest.raises(AiConfigError) as shortlist:
        build_daily_shortlist_service(
            page=UntouchedPage(),  # type: ignore[arg-type]
            profile_path=tmp_path / "profile.md",
            criteria_path=tmp_path / "criteria.yaml",
            data_dir=tmp_path,
            ai=invalid,
        )
    with pytest.raises(AiConfigError):
        build_purge_old_offers_service(data_dir=tmp_path, ai=invalid)

    assert shortlist.value.field == "AI_CHAT_MODEL"


def test_shortlist_injects_the_browser_pause_into_groq(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    created: list[tuple[Any, ...]] = []

    def client(*args: Any) -> object:
        created.append(args)
        return object()

    monkeypatch.setattr(shortlist_module, "GroqClient", client)

    build_daily_shortlist_service(
        page=UntouchedPage(),  # type: ignore[arg-type]
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
        ai=VALID,
    )

    assert created == [(VALID, pause)]


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RecordingSession:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.first_login_calls = 0

    def first_login(self) -> None:
        self.first_login_calls += 1


def test_first_login_uses_project_root_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = sys.modules["job_helper.bootstrap.first_login"]
    created: list[RecordingSession] = []

    def build(**kwargs: Any) -> RecordingSession:
        session = RecordingSession(**kwargs)
        created.append(session)
        return session

    monkeypatch.setattr(module, "ChromeSession", build)
    elsewhere = tmp_path / "notebooks"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    first_login()

    assert len(created) == 1
    assert created[0].first_login_calls == 1
    assert (
        created[0].kwargs["profile_dir"]
        == PROJECT_ROOT / ".job-helper" / "chrome-profile"
    )
    assert created[0].kwargs["data_dir"] == PROJECT_ROOT / "data"
    assert list(elsewhere.iterdir()) == []


def test_first_login_without_project_root_fails_and_creates_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = sys.modules["job_helper.bootstrap.first_login"]

    def missing(start: Path) -> Path:
        raise ProjectRootError

    def unexpected(**kwargs: Any) -> None:
        raise AssertionError("No se monta la sesión sin raíz")

    monkeypatch.setattr(module, "find_project_root", missing)
    monkeypatch.setattr(module, "ChromeSession", unexpected)
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ProjectRootError) as error:
        first_login()

    assert str(error.value) == "No se pudo localizar la raíz del proyecto."
    assert list(tmp_path.iterdir()) == []
