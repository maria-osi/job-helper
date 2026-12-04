"""El dominio solo importa la biblioteca estándar."""

import ast
import sys
from pathlib import Path

DOMAIN = Path(__file__).resolve().parents[2] / "src" / "job_helper" / "domain"


def _absolute_modules(tree: ast.AST) -> list[str]:
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.append(node.module)
    return modules


def test_domain_imports_only_stdlib() -> None:
    files = sorted(DOMAIN.rglob("*.py"))

    assert files

    for file in files:
        tree = ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
        for module in _absolute_modules(tree):
            top = module.split(".")[0]
            if top == "job_helper":
                assert module == "job_helper" or module.startswith(
                    "job_helper.domain"
                ), f"{file.name}: {module}"
            else:
                assert top in sys.stdlib_module_names, f"{file.name}: {module}"
