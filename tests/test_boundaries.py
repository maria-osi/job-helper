"""Las fronteras de import-linter rechazan lo que la spec prohíbe y admiten el resto.

Cada test trabaja sobre una copia de `src/` y `pyproject.toml` en `tmp_path`:
el árbol de trabajo no se toca.
"""

import itertools
import os
import pkgutil
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import job_helper

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(sys.executable).parent
SOURCES = "job_helper.infrastructure.sources"
AI = "job_helper.infrastructure.ai"
STORAGE = "job_helper.infrastructure.storage"
BROWSER = "job_helper.infrastructure.browser"
NOTION = "job_helper.infrastructure.notion"
SCHEDULING = "job_helper.infrastructure.scheduling"
ADAPTERS = [SOURCES, AI, STORAGE, BROWSER, NOTION, SCHEDULING]
PACKAGES = [
    "job_helper",
    "job_helper.domain",
    "job_helper.application",
    "job_helper.infrastructure",
    *ADAPTERS,
]


def inside(module: str, package: str) -> bool:
    return module == package or module.startswith(f"{package}.")


# Módulo -> es paquete; la lista sale del propio paquete.
PACKAGE_MODULES = {
    m.name: m.ispkg for m in pkgutil.walk_packages(job_helper.__path__, "job_helper.")
}
PACKAGE_MODULES["job_helper"] = True
NEW_MODULES = [f"{package}.nuevo" for package in PACKAGES]
OUTSIDE_BROWSER = [
    m for m in [*PACKAGE_MODULES, *NEW_MODULES] if not inside(m, BROWSER)
]
OUTSIDE_AI = [m for m in [*PACKAGE_MODULES, *NEW_MODULES] if not inside(m, AI)]
OUTSIDE_SOURCES = [
    m for m in [*PACKAGE_MODULES, *NEW_MODULES] if not inside(m, SOURCES)
]
OUTSIDE_STORAGE = [
    m for m in [*PACKAGE_MODULES, *NEW_MODULES] if not inside(m, STORAGE)
]


def module_file(project: Path, module: str) -> Path:
    base = project / "src" / Path(*module.split("."))
    if PACKAGE_MODULES.get(module, False):
        return base / "__init__.py"
    return base.with_suffix(".py")


def append_import(project: Path, module: str, statement: str) -> None:
    path = module_file(project, module)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text() if path.exists() else ""
    path.write_text(f"{existing}\n{statement}\n")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    copy = tmp_path / "project"
    copy.mkdir()
    shutil.copytree(
        ROOT / "src",
        copy / "src",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy(ROOT / "pyproject.toml", copy / "pyproject.toml")
    return copy


def lint(project: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(project / "src")}
    return subprocess.run(
        [str(BIN / "lint-imports"), "--no-cache", "--no-logo"],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def assert_rejected(result: subprocess.CompletedProcess[str], *names: str) -> None:
    assert result.returncode != 0, result.stdout
    for name in names:
        assert name in result.stdout, result.stdout


def test_skeleton_keeps_contracts(project: Path) -> None:
    result = lint(project)
    assert result.returncode == 0, result.stdout
    assert "0 broken" in result.stdout


@pytest.mark.parametrize("module", OUTSIDE_BROWSER)
def test_playwright_outside_browser_is_rejected(project: Path, module: str) -> None:
    append_import(project, module, "import playwright")
    assert_rejected(lint(project), module, "playwright")


@pytest.mark.parametrize(
    "module",
    [
        *(m for m in PACKAGE_MODULES if inside(m, BROWSER)),
        f"{BROWSER}.nuevo",
        f"{BROWSER}.nuevo_paquete.nuevo",
    ],
)
def test_playwright_inside_browser_is_allowed(project: Path, module: str) -> None:
    append_import(project, module, "import playwright")
    if module not in PACKAGE_MODULES:
        append_import(project, "job_helper.bootstrap", f"import {module}")
    result = lint(project)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("library", ["langchain", "langgraph"])
@pytest.mark.parametrize("module", OUTSIDE_AI)
def test_ai_libraries_outside_ai_are_rejected(
    project: Path, module: str, library: str
) -> None:
    append_import(project, module, f"import {library}")
    assert_rejected(lint(project), module, library)


@pytest.mark.parametrize("library", ["langchain", "langgraph"])
@pytest.mark.parametrize(
    "module",
    [
        *(m for m in PACKAGE_MODULES if inside(m, AI)),
        f"{AI}.nuevo",
        f"{AI}.nuevo_paquete.nuevo",
    ],
)
def test_ai_libraries_inside_ai_are_allowed(
    project: Path, module: str, library: str
) -> None:
    append_import(project, module, f"import {library}")
    if module not in PACKAGE_MODULES:
        append_import(project, "job_helper.bootstrap", f"import {module}")
    result = lint(project)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("module", OUTSIDE_STORAGE)
def test_yaml_outside_storage_is_rejected(project: Path, module: str) -> None:
    append_import(project, module, "import yaml")
    assert_rejected(lint(project), module, "yaml")


@pytest.mark.parametrize(
    "module",
    [
        *(m for m in PACKAGE_MODULES if inside(m, STORAGE)),
        f"{STORAGE}.nuevo",
        f"{STORAGE}.nuevo_paquete.nuevo",
    ],
)
def test_yaml_inside_storage_is_allowed(project: Path, module: str) -> None:
    append_import(project, module, "import yaml")
    if module not in PACKAGE_MODULES:
        append_import(project, "job_helper.bootstrap", f"import {module}")
    result = lint(project)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("module", OUTSIDE_SOURCES)
def test_openpyxl_outside_sources_is_rejected(project: Path, module: str) -> None:
    append_import(project, module, "import openpyxl")
    assert_rejected(lint(project), module, "openpyxl")


@pytest.mark.parametrize(
    "module",
    [
        *(m for m in PACKAGE_MODULES if inside(m, SOURCES)),
        f"{SOURCES}.nuevo",
        f"{SOURCES}.nuevo_paquete.nuevo",
    ],
)
def test_openpyxl_inside_sources_is_allowed(project: Path, module: str) -> None:
    append_import(project, module, "import openpyxl")
    if module not in PACKAGE_MODULES:
        append_import(project, "job_helper.bootstrap", f"import {module}")
    result = lint(project)
    assert result.returncode == 0, result.stdout


OUTWARD = [
    ("job_helper.domain", "job_helper.application"),
    ("job_helper.domain", "job_helper.infrastructure"),
    ("job_helper.domain", ADAPTERS[0]),
    ("job_helper.domain", "job_helper.bootstrap"),
    ("job_helper.application", "job_helper.infrastructure"),
    ("job_helper.application", AI),
    ("job_helper.application", "job_helper.bootstrap"),
    ("job_helper.infrastructure", "job_helper.bootstrap"),
    (STORAGE, "job_helper.bootstrap"),
]


@pytest.mark.parametrize(("origin", "target"), OUTWARD)
def test_outward_dependency_is_rejected(
    project: Path, origin: str, target: str
) -> None:
    new_module = f"{origin}.nuevo"
    append_import(project, new_module, f"import {target}")
    assert_rejected(lint(project), new_module, target)


@pytest.mark.parametrize(
    ("origin", "target"), list(itertools.permutations(ADAPTERS, 2))
)
def test_adapter_cross_import_is_rejected(
    project: Path, origin: str, target: str
) -> None:
    new_module = f"{origin}.nuevo"
    append_import(project, new_module, f"import {target}")
    assert_rejected(lint(project), new_module, target)


def test_failed_check_leaves_working_tree_intact(project: Path) -> None:
    def status() -> str:
        return subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    before = status()
    append_import(project, "job_helper.domain", "import playwright")
    assert lint(project).returncode != 0
    assert status() == before
