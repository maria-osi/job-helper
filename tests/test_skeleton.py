"""Todos los módulos del paquete se importan; la lista sale del propio paquete."""

import importlib
import pkgutil
import re
import sys
import tomllib
from pathlib import Path

import pytest

import job_helper

ROOT = Path(__file__).resolve().parents[1]
MODULES = [m.name for m in pkgutil.walk_packages(job_helper.__path__, "job_helper.")]


def test_package_has_modules() -> None:
    assert MODULES


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name: str) -> None:
    importlib.import_module(name)


def test_python_version() -> None:
    assert sys.version_info[:2] == (3, 13)
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["requires-python"] == ">=3.13,<3.14"


def requirement_names(requirements: list[str]) -> set[str]:
    return {re.split(r"[<>=!~\[;\s]", r, maxsplit=1)[0].lower() for r in requirements}


def test_pyyaml_is_runtime_dependency() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    runtime = requirement_names(pyproject["project"]["dependencies"])
    development = requirement_names(pyproject["dependency-groups"]["dev"])
    assert "pyyaml" in runtime
    assert "pyyaml" not in development


def test_anthropic_is_out_of_dependencies_and_contracts() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert "anthropic" not in requirement_names(pyproject["project"]["dependencies"])
    assert "anthropic" not in str(pyproject["tool"]["importlinter"]).lower()
    sources = [*(ROOT / "src").rglob("*.py"), *(ROOT / "notebooks").glob("*.ipynb")]
    assert sources
    for path in sources:
        text = path.read_text(encoding="utf-8").lower()
        assert "anthropic" not in text, path
        assert "claude" not in text, path
