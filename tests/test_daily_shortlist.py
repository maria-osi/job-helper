"""`list_daily_shortlist` y el notebook de la lista diaria, sin red ni navegador."""

import ast
import json
import os
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from job_helper.bootstrap import DailyShortlistError, list_daily_shortlist
from job_helper.bootstrap import shortlist as module
from job_helper.domain.errors import RunBlockedError

ENV = {"OPENCODE_BASE_URL": "https://api.example.com", "OPENCODE_API_KEY": "sekret"}
NOTEBOOK = Path(__file__).parent.parent / "notebooks" / "daily_shortlist.ipynb"


class FakeSession:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    def connect(self) -> None:
        self.events.append("connect")

    def page(self) -> Any:
        return object()

    def close(self) -> None:
        self.events.append("close")


def call(tmp_path: Path, env: dict[str, str], events: list[str]) -> Any:
    return list_daily_shortlist(
        environ=env,
        profile_path=tmp_path / "p.md",
        criteria_path=tmp_path / "c.yaml",
        data_dir=tmp_path,
        session_factory=lambda: FakeSession(events),
    )


def test_returns_result_and_closes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        module, "build_daily_shortlist_service", lambda **kw: lambda: ("ok",)
    )
    events: list[str] = []
    assert call(tmp_path, ENV, events) == ("ok",)
    assert events == ["connect", "close"]


def test_invalid_config_fails_before_chrome(tmp_path: Path) -> None:
    events: list[str] = []
    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, {}, events)
    assert "OPENCODE_BASE_URL" in error.value.message
    assert events == []


def test_known_error_message_and_close(tmp_path: Path, monkeypatch) -> None:
    def boom() -> None:
        raise RunBlockedError()

    monkeypatch.setattr(module, "build_daily_shortlist_service", lambda **kw: boom)
    events: list[str] = []
    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, ENV, events)
    assert error.value.message == RunBlockedError().message
    assert events == ["connect", "close"]


def test_unknown_error_does_not_leak(tmp_path: Path, monkeypatch) -> None:
    def boom(**kw: Any) -> None:
        raise ValueError("sekret-value")

    monkeypatch.setattr(module, "build_daily_shortlist_service", boom)
    with pytest.raises(DailyShortlistError) as error:
        call(tmp_path, ENV, [])
    assert "sekret" not in error.value.message
    assert error.value.message == module.GENERIC_MESSAGE
    assert error.value.__cause__ is None


def test_notebook_saved_clean_and_imports_only_bootstrap() -> None:
    cells = json.loads(NOTEBOOK.read_text())["cells"]
    for cell in cells:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == []
            assert cell["execution_count"] is None
            for node in ast.walk(ast.parse("".join(cell["source"]))):
                if isinstance(node, ast.Import):
                    assert {a.name for a in node.names} <= {"os", "pathlib"}
                if isinstance(node, ast.ImportFrom):
                    assert node.module in {"pathlib", "job_helper.bootstrap"}


def run_notebook(monkeypatch, tmp_path: Path, behaviour: Any) -> str:
    fake = types.ModuleType("job_helper.bootstrap")
    fake.DailyShortlistError = DailyShortlistError  # type: ignore[attr-defined]
    fake.list_daily_shortlist = behaviour  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", fake)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text("")
    return "\n".join(
        "".join(c["source"])
        for c in json.loads(NOTEBOOK.read_text())["cells"]
        if c["cell_type"] == "code"
    )


def test_notebook_missing_files(monkeypatch, tmp_path: Path, capsys) -> None:
    code = run_notebook(monkeypatch, tmp_path, lambda **kw: pytest.fail("no corre"))
    exec(code, {})
    assert "Falta el fichero: profile.md" in capsys.readouterr().out


def test_notebook_error_and_empty(monkeypatch, tmp_path: Path, capsys) -> None:
    for name in ("profile.md", "criteria.yaml"):
        (tmp_path / name).write_text("x")

    def blocked(**kw: Any) -> None:
        raise DailyShortlistError("Sesión cerrada")

    exec(run_notebook(monkeypatch, tmp_path, blocked), {})
    assert "Sesión cerrada" in capsys.readouterr().out

    def tech(**kw: Any) -> None:
        raise RuntimeError("traza secreta")

    exec(run_notebook(monkeypatch, tmp_path, tech), {})
    out = capsys.readouterr().out
    assert "traza secreta" not in out and "No se pudo" in out

    exec(run_notebook(monkeypatch, tmp_path, lambda **kw: ()), {})
    assert "Ninguna oferta supera el umbral" in capsys.readouterr().out


def test_notebook_shows_offers(monkeypatch, tmp_path: Path, capsys) -> None:
    from job_helper.domain.job_offer import JobOffer
    from job_helper.domain.modality import Modality
    from job_helper.domain.scoring import ScoredOffer, Subscores

    for name in ("profile.md", "criteria.yaml"):
        (tmp_path / name).write_text("x")
    offer = JobOffer(
        linkedin_id="1",
        title="Dev",
        company="Acme",
        modality=Modality.REMOTE,
        url="https://x/1",
        location="Madrid",
    )
    sub = Subscores(
        stack_fit=1,
        seniority=2,
        modality_and_location=3,
        salary=4,
        company_trust=5,
        company_size=6,
    )
    item = ScoredOffer(offer=offer, subscores=sub, total=80)
    exec(run_notebook(monkeypatch, tmp_path, lambda **kw: (item,)), {})
    out = capsys.readouterr().out
    assert "1. Dev — Acme · Madrid" in out and "Encaje del stack: 1" in out
    assert "Total: 80" in out and os.environ is not None
