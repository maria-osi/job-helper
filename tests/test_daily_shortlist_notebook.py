"""Celdas de `notebooks/daily_shortlist.ipynb` con un `job_helper.bootstrap` falso."""

import ast
import json
import os
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from job_helper.domain.job_offer import JobOffer, TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import ScoredOffer, Subscores

NOTEBOOK = Path(__file__).parent.parent / "notebooks" / "daily_shortlist.ipynb"
THRESHOLD_TEXT = "Ninguna oferta supera el umbral"
SENSITIVE = "valor-sensible-ficticio-123"
LABELS = (
    "Encaje del stack",
    "Nivel de seniority",
    "Modalidad y ubicación",
    "Salario",
    "Confianza de la empresa",
    "Tamaño de empresa",
)


class FakeShortlistError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class Fake:
    """Sustituye a `job_helper.bootstrap` y registra las llamadas."""

    def __init__(self, behaviour: Any) -> None:
        self.behaviour = behaviour
        self.calls: list[dict[str, Any]] = []

    def list_daily_shortlist(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self.behaviour, BaseException):
            raise self.behaviour
        return self.behaviour


def cells() -> list[str]:
    data = json.loads(NOTEBOOK.read_text())
    return ["".join(c["source"]) for c in data["cells"] if c["cell_type"] == "code"]


def setup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    behaviour: Any,
    *,
    files: tuple[str, ...] = ("profile.md", "criteria.yaml"),
) -> Fake:
    fake = Fake(behaviour)
    module = types.ModuleType("job_helper.bootstrap")
    module.DailyShortlistError = FakeShortlistError  # type: ignore[attr-defined]
    module.list_daily_shortlist = fake.list_daily_shortlist  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", module)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text("")
    for name in files:
        (tmp_path / name).write_text("x")
    return fake


def run(code_cells: list[str]) -> dict[str, Any]:
    namespace: dict[str, Any] = {}
    for source in code_cells:
        exec(source, namespace)
    return namespace


def scored(title: str, total: int, *, location: str | None, signals=()) -> ScoredOffer:
    offer = JobOffer(
        linkedin_id=title,
        title=title,
        company=f"Empresa {title}",
        modality=Modality.REMOTE,
        url=f"https://example.com/{title}",
        location=location,
        company_trust_signals=signals,
    )
    subscores = Subscores(
        stack_fit=11,
        seniority=22,
        modality_and_location=33,
        salary=44,
        company_trust=55,
        company_size=66,
    )
    return ScoredOffer(offer=offer, subscores=subscores, total=total)


def test_shows_offers_sorted_with_subscores(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys
) -> None:
    low = scored("Bajo", 40, location=None)
    high = scored("Alto", 90, location="Madrid", signals=(TrustSignal.VERIFIED_PAGE,))
    fake = setup(monkeypatch, tmp_path, (low, high))
    run(cells())
    out = capsys.readouterr().out
    assert out.index("1. Alto — Empresa Alto · Madrid") < out.index(
        "2. Bajo — Empresa Bajo"
    )
    assert "https://example.com/Alto" in out and "https://example.com/Bajo" in out
    for label in LABELS:
        assert out.count(f"{label}: ") == 2
    for value in ("11", "22", "33", "44", "55", "66"):
        assert f": {value}\n" in out
    assert "Total: 90 · Señales de confianza: verified_page" in out
    assert "Total: 40 · Señales de confianza: ninguna" in out
    assert "2. Bajo — Empresa Bajo\n" in out  # sin ubicación, sin separador
    assert THRESHOLD_TEXT not in out
    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["environ"] is os.environ
    assert call["profile_path"] == tmp_path / "profile.md"
    assert call["criteria_path"] == tmp_path / "criteria.yaml"
    assert call["data_dir"] == tmp_path / "data"


def test_empty_shortlist_says_none_above_threshold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys
) -> None:
    setup(monkeypatch, tmp_path, ())
    run(cells())
    out = capsys.readouterr().out
    assert THRESHOLD_TEXT in out
    assert "Falta el fichero" not in out


@pytest.mark.parametrize("missing", ["profile.md", "criteria.yaml"])
def test_missing_file_names_it_and_skips_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys, missing: str
) -> None:
    present = tuple(n for n in ("profile.md", "criteria.yaml") if n != missing)
    fake = setup(monkeypatch, tmp_path, (), files=present)
    run(cells())
    out = capsys.readouterr().out
    assert f"Falta el fichero: {missing}" in out
    assert fake.calls == []
    assert THRESHOLD_TEXT not in out


def test_shortlist_error_shows_message_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys
) -> None:
    setup(monkeypatch, tmp_path, FakeShortlistError("Sesión de LinkedIn cerrada"))
    run(cells())
    out = capsys.readouterr().out
    assert "Sesión de LinkedIn cerrada" in out
    assert "Traceback" not in out
    assert THRESHOLD_TEXT not in out


def test_unexpected_error_shows_generic_text(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys
) -> None:
    setup(monkeypatch, tmp_path, RuntimeError(SENSITIVE))
    run(cells())
    out = capsys.readouterr().out
    assert "No se pudo completar la lista diaria." in out
    assert SENSITIVE not in out
    assert "Traceback" not in out
    assert THRESHOLD_TEXT not in out


def test_imports_and_no_outputs() -> None:
    data = json.loads(NOTEBOOK.read_text())
    code = [c for c in data["cells"] if c["cell_type"] == "code"]
    assert code
    for cell in code:
        assert cell["outputs"] == []
        assert cell["execution_count"] is None
        for node in ast.walk(ast.parse("".join(cell["source"]))):
            if isinstance(node, ast.Import):
                assert {a.name for a in node.names} <= {"os", "pathlib"}
            if isinstance(node, ast.ImportFrom):
                assert node.module in {"pathlib", "job_helper.bootstrap"}


def test_no_call_without_execution_cell(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = setup(monkeypatch, tmp_path, (scored("Alto", 90, location=None),))
    sources = cells()
    execution = next(s for s in sources if "list_daily_shortlist(" in s)
    others = [s for s in sources if s is not execution]
    assert len(others) == len(sources) - 1
    namespace: dict[str, Any] = {}
    # Validación y presentación sin la celda de ejecución: la presentación
    # necesita las variables que esa celda deja, así que solo se importan y
    # definen las demás sin llamar al falso.
    exec(others[0], namespace)
    assert fake.calls == []
    namespace.update(shortlist=(), failed=False)
    for source in others[1:]:
        exec(source, namespace)
    assert fake.calls == []
