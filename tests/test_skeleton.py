"""Todos los módulos del paquete se importan; la lista sale del propio paquete."""

import importlib
import pkgutil

import pytest

import job_helper

MODULES = [m.name for m in pkgutil.walk_packages(job_helper.__path__, "job_helper.")]


def test_package_has_modules() -> None:
    assert MODULES


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name: str) -> None:
    importlib.import_module(name)
