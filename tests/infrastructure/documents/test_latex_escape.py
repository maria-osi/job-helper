"""`escape_latex`: caracteres especiales en una sola pasada."""

import pytest

from job_helper.infrastructure.documents.latex_escape import escape_latex


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
        ("\\", r"\textbackslash{}"),
    ],
)
def test_each_special_character_is_escaped(raw: str, expected: str) -> None:
    assert escape_latex(raw) == expected


def test_backslash_is_not_escaped_twice() -> None:
    assert escape_latex(r"\x{") == r"\textbackslash{}x\{"


def test_marker_text_stays_text() -> None:
    assert "%%" not in escape_latex("%%EMAIL%%")


def test_typographic_characters_use_latex_forms() -> None:
    assert escape_latex("a — b – “c” ‘d’") == ("a --- b -- ``c'' `d'")


def test_newlines_become_spaces_and_control_characters_are_dropped() -> None:
    assert escape_latex("a\r\nb\nc\td\x00e") == "a b c de"


def test_email_with_specials() -> None:
    assert escape_latex("a_b%c#d@x.com") == r"a\_b\%c\#d@x.com"
