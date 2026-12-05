"""Texto del stack: «Dominado» y «En aprendizaje» del perfil."""

from job_helper.domain.profile_terms import extract_stack_text

PROFILE = """# Perfil

## Dominado
Python, SQL y Git.

## En aprendizaje
Rust, python y Docker

## Qué busco
Secreto de busqueda
"""


def test_extracts_only_stack_sections() -> None:
    text = extract_stack_text(PROFILE)

    assert "Python, SQL y Git." in text
    assert "Rust, python y Docker" in text
    assert "Secreto" not in text


def test_missing_sections_give_empty_text() -> None:
    assert extract_stack_text("# Perfil\n\nSin secciones.\n") == ""
