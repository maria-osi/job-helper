"""Git ignora los datos personales y los resultados, y versiona las plantillas.

Las plantillas son `.env.example`, `profile.example.md` y `criteria.example.yaml`.
"""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_PATHS = [
    ".env",
    "profile.md",
    "criteria.yaml",
    "data/ofertas.json",
    "output/lista.md",
    "output/123/cv.tex",
    "output/123/cover_letter.draft.tex",
    "datos personales/master_cv.md",
    "datos personales/cv_template.tex",
    "datos personales/cover_letter_template.tex",
    "datos personales/voice_corrections.jsonl",
    ".job-helper/chrome-profile/Default/Cookies",
]
EXAMPLE_TEMPLATES = [
    "profile.example.md",
    "criteria.example.yaml",
]


def check_ignore(path: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "check-ignore", "--no-index", "-v", path],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("path", PRIVATE_PATHS)
def test_private_paths_are_ignored(path: str) -> None:
    result = check_ignore(path)
    assert result.returncode == 0, f"{path} no está ignorada"
    source = result.stdout.split(":", 1)[0]
    assert source == ".gitignore", result.stdout


def test_env_example_is_not_ignored() -> None:
    result = check_ignore(".env.example")
    assert result.returncode == 1, result.stdout
    assert result.stdout == ""


@pytest.mark.parametrize("path", EXAMPLE_TEMPLATES)
def test_example_templates_are_not_ignored(path: str) -> None:
    result = check_ignore(path)
    assert result.returncode == 1, result.stdout
    assert result.stdout == ""
