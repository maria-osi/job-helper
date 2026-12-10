"""Comprobación estática de `notebooks/cv_cover_letter.ipynb` (escenario 9)."""

import ast
import json
from pathlib import Path
from typing import Any

NOTEBOOK = Path(__file__).parent.parent / "notebooks" / "cv_cover_letter.ipynb"


def load() -> dict[str, Any]:
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))


def code_cells() -> list[dict[str, Any]]:
    return [c for c in load()["cells"] if c["cell_type"] == "code"]


def constants() -> dict[str, str]:
    found: dict[str, str] = {}
    for cell in code_cells():
        for node in ast.parse("".join(cell["source"])).body:
            if (
                isinstance(node, ast.Assign)
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant | ast.JoinedStr)
            ):
                try:
                    found[node.targets[0].id] = str(ast.literal_eval(node.value))
                except ValueError:
                    continue
    return found


def test_notebook_imports_and_notices() -> None:
    assert code_cells()
    modules: set[str] = set()
    for cell in code_cells():
        for node in ast.walk(ast.parse("".join(cell["source"]))):
            if isinstance(node, ast.Import):
                assert {a.name for a in node.names} <= {"os", "pathlib"}
            if isinstance(node, ast.ImportFrom):
                assert node.module in {"pathlib", "job_helper.bootstrap"}
                modules.add(str(node.module))
    assert "job_helper.bootstrap" in modules
    notices = constants()
    assert "Groq" in notices["MODEL_NOTICE"]
    assert "CV maestro" in notices["MODEL_NOTICE"]
    assert "perfil" in notices["MODEL_NOTICE"]
    assert "email" in notices["MODEL_NOTICE"]
    assert "local" in notices["STORAGE_NOTICE"]
    printed = "\n".join("".join(c["source"]) for c in code_cells())
    assert "print(MODEL_NOTICE)" in printed
    assert "print(STORAGE_NOTICE)" in printed


def test_notebook_has_no_saved_outputs() -> None:
    for cell in code_cells():
        assert cell["outputs"] == []
        assert cell["execution_count"] is None


def test_notebook_has_no_personal_values_or_urls() -> None:
    text = NOTEBOOK.read_text(encoding="utf-8")
    assert "http://" not in text
    assert "https://" not in text
    assert "@" not in text


def test_notebook_names_the_new_files_and_not_docx() -> None:
    text = NOTEBOOK.read_text(encoding="utf-8")
    for name in ("master_cv.md", "cv_template.tex", "cover_letter_template.tex"):
        assert name in text
    assert "cv.tex" in text
    assert "cover_letter.tex" in text
    assert "docx" not in text.lower()


def catalog_cell_source() -> str:
    cells = [
        "".join(c["source"])
        for c in code_cells()
        if "list_catalog_offers(" in "".join(c["source"])
    ]
    assert len(cells) == 1
    return cells[0]


def test_catalog_cell_passes_environ_and_does_not_resort() -> None:
    source = catalog_cell_source()
    call = next(
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "list_catalog_offers"
    )
    keywords = {k.arg: ast.unparse(k.value) for k in call.keywords}
    assert keywords["environ"] == "os.environ"
    assert "data_dir" in keywords
    assert "sorted(" not in source


def test_catalog_cell_warns_when_no_offer_reaches_threshold() -> None:
    source = catalog_cell_source()
    tree = ast.parse(source)
    warned = False
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and ast.unparse(node.test) == "not offers":
            text = ast.unparse(node)
            warned = "umbral" in text and "print(" in text
    assert warned
    assert not any(
        ch.isdigit() for ch in source.split("if not offers:")[1].split("\n")[1]
    )
