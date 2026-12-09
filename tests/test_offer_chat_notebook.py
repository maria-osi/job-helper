"""Celdas de `notebooks/offer_chat.ipynb` con un `job_helper.bootstrap` falso.

Solo se ejecutan copias del notebook bajo `tmp_path`, nunca el fichero del repo.
Se comprueba la presencia de las marcas, no su redacción.
"""

import ast
import json
import shutil
import sys
import types
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.build_find_offers import FoundOffer, FoundOffers
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_query import OfferQuery, Period
from job_helper.domain.offer_summary import summarize_offers
from job_helper.domain.scoring import Subscores

NOTEBOOK = Path(__file__).parent.parent / "notebooks" / "offer_chat.ipynb"
SENSITIVE = "valor-sensible-ficticio-123"
SUBSCORES = Subscores(
    stack_fit=1,
    seniority=2,
    modality_and_location=3,
    salary=4,
    company_trust=5,
    company_size=6,
)


class FakeFindOffersError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class Fake:
    def __init__(self, behaviour: Any) -> None:
        self.behaviour = behaviour
        self.calls: list[dict[str, Any]] = []

    def find_offers(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self.behaviour, BaseException):
            raise self.behaviour
        return self.behaviour


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def code_cells(data: dict[str, Any]) -> list[str]:
    return ["".join(c["source"]) for c in data["cells"] if c["cell_type"] == "code"]


def constant(code_cell: list[str], name: str) -> str:
    """Valor de una constante de texto del notebook, para buscarlo en la salida."""
    for source in code_cell:
        for node in ast.parse(source).body:
            if (
                isinstance(node, ast.Assign)
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == name
            ):
                return str(ast.literal_eval(node.value))
    raise AssertionError(name)


def found(offers: tuple[CatalogedOffer, ...], text: str | None) -> FoundOffers:
    return FoundOffers(
        query=OfferQuery(period=Period.THIS_MONTH, terms=("N8N",)),
        offers=tuple(
            FoundOffer(offer=o, reason=f"Razón {o.external_id}") for o in offers
        ),
        summary=summarize_offers(offers),
        summary_text=text,
    )


def cataloged(external_id: str, title: str, total: int) -> CatalogedOffer:
    return CatalogedOffer(
        external_id=external_id,
        title=title,
        company=f"Empresa {title}",
        url=f"https://example.com/{external_id}",
        modality=Modality.REMOTE,
        salary=None,
        description=None,
        subscores=SUBSCORES,
        total=total,
        saved_at=datetime(2026, 12, 1, tzinfo=UTC),
    )


def run_copy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, behaviour: Any
) -> tuple[Fake, dict[str, Any]]:
    copy = tmp_path / "offer_chat.ipynb"
    shutil.copy(NOTEBOOK, copy)
    fake = Fake(behaviour)
    module = types.ModuleType("job_helper.bootstrap")
    module.FindOffersError = FakeFindOffersError  # type: ignore[attr-defined]
    module.find_offers = fake.find_offers  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", module)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text("")
    namespace: dict[str, Any] = {}
    for source in code_cells(load(copy)):
        exec(source, namespace)
    return fake, namespace


def model_notice() -> str:
    return constant(code_cells(load(NOTEBOOK)), "MODEL_NOTICE")


def test_notebook_shows_offers_empty_notice_and_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answer = found(
        (cataloged("1", "Alto", 90), cataloged("2", "Bajo", 40)), "Resumen ficticio"
    )
    fake, _ = run_copy(monkeypatch, tmp_path, answer)
    out = capsys.readouterr().out
    assert out.index("Alto") < out.index("Bajo")
    for text in (
        "Empresa Alto",
        "90",
        "https://example.com/1",
        "Razón 1",
        "Resumen ficticio",
        "Bajo",
        "https://example.com/2",
    ):
        assert text in out
    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["question"] == "dame ofertas de este mes con N8N"
    assert call["data_dir"] == tmp_path / "data"

    run_copy(monkeypatch, tmp_path, found((), None))
    empty = capsys.readouterr().out
    assert "Alto" not in empty
    assert "Resumen" not in empty

    run_copy(monkeypatch, tmp_path, FakeFindOffersError("Mensaje seguro"))
    failed = capsys.readouterr().out
    assert "Mensaje seguro" in failed
    assert "Traceback" not in failed


def test_unexpected_error_does_not_leak(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_copy(monkeypatch, tmp_path, RuntimeError(SENSITIVE))
    out = capsys.readouterr().out
    assert SENSITIVE not in out
    assert "Traceback" not in out
    assert out.strip()


def test_notebook_marks_model_answers_but_not_failures(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    notice = model_notice()
    assert "Groq" in notice

    run_copy(monkeypatch, tmp_path, found((cataloged("1", "Alto", 90),), "Resumen"))
    assert notice in capsys.readouterr().out

    run_copy(monkeypatch, tmp_path, found((), None))
    assert notice in capsys.readouterr().out

    run_copy(monkeypatch, tmp_path, FakeFindOffersError("Mensaje seguro"))
    assert notice not in capsys.readouterr().out

    run_copy(monkeypatch, tmp_path, RuntimeError(SENSITIVE))
    assert notice not in capsys.readouterr().out


def test_notebook_warns_about_third_party_data(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cells = code_cells(load(NOTEBOOK))
    notice = constant(cells, "THIRD_PARTY_DATA_NOTICE")
    assert notice.strip()
    question_cell = next(s for s in cells if "question =" in s)
    assert "THIRD_PARTY_DATA_NOTICE" in question_cell
    run_copy(monkeypatch, tmp_path, found((), None))
    assert notice in capsys.readouterr().out


def test_imports_and_no_outputs() -> None:
    code = [c for c in load(NOTEBOOK)["cells"] if c["cell_type"] == "code"]
    assert code
    for cell in code:
        assert cell["outputs"] == []
        assert cell["execution_count"] is None
        for node in ast.walk(ast.parse("".join(cell["source"]))):
            if isinstance(node, ast.Import):
                assert {a.name for a in node.names} <= {"os", "pathlib"}
            if isinstance(node, ast.ImportFrom):
                assert node.module in {"pathlib", "job_helper.bootstrap"}


def test_repo_notebook_is_not_modified_by_the_tests(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    before = NOTEBOOK.read_bytes()
    run_copy(monkeypatch, tmp_path, found((), None))
    assert NOTEBOOK.read_bytes() == before
