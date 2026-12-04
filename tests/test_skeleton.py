"""Todos los módulos del paquete se importan; la lista sale del propio paquete."""

import importlib
import pkgutil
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
