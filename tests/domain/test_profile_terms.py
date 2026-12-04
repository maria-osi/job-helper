"""Términos de «Dominado» y «En aprendizaje» del perfil."""

from job_helper.domain.profile_terms import extract_profile_terms

PROFILE = """# Perfil

## Dominado
Python, SQL y Git.

## En aprendizaje
Rust, python y Docker

## Otros
Java
"""


def test_extracts_mastered_and_learning() -> None:
    terms = extract_profile_terms(PROFILE)

    assert terms.mastered == ("python", "sql", "git")
    assert terms.learning == ("rust", "docker")


def test_missing_sections_give_no_terms() -> None:
    terms = extract_profile_terms("# Perfil\n\nSin secciones.\n")

    assert terms.mastered == ()
    assert terms.learning == ()
