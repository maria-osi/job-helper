"""Marcadores, cifras no respaldadas y cambios de un texto de candidatura."""

from datetime import date

from job_helper.domain.application_text import (
    CONTACT_MARKER,
    EMAIL_MARKER,
    PHONE_MARKER,
    STYLE_RULES,
    changed_fragments,
    fill_placeholders,
    find_unsupported_figures,
    format_letter_date,
    has_changes,
    restore_placeholders,
)

VALUES = {"%%EMAIL%%": "ana@example.test", "%%PHONE%%": "600 000 000"}


def test_fill_placeholders() -> None:
    text = "Escribe a %%EMAIL%% o llama al %%PHONE%%."

    assert fill_placeholders(text, VALUES) == (
        "Escribe a ana@example.test o llama al 600 000 000."
    )
    assert fill_placeholders("Sin marcadores.", VALUES) == "Sin marcadores."


def test_find_unsupported_figures() -> None:
    sources = ["Servantrip 2015-2018", "Perfil: 3 años de Python"]

    assert find_unsupported_figures("Entre 2015 y 2018 pasé 3 años.", sources) == ()
    assert find_unsupported_figures("En 2020 subí un 40% y un 40%.", sources) == (
        "2020",
        "40",
    )
    assert find_unsupported_figures("Fin de frase 2015.", sources) == ()


def test_restore_placeholders_and_has_changes() -> None:
    final = "Mi correo es ana@example.test, tel. 600 000 000."

    assert (
        restore_placeholders(final, VALUES) == "Mi correo es %%EMAIL%%, tel. %%PHONE%%."
    )
    assert restore_placeholders(final, {"%%EMAIL%%": ""}) == final
    assert not has_changes("Hola  mundo\n", " Hola mundo")
    assert has_changes("Hola mundo", "Hola, mundo")


def test_style_rules_are_not_empty() -> None:
    assert STYLE_RULES
    assert all(rule.strip() for rule in STYLE_RULES)


def test_markers_use_the_slot_syntax() -> None:
    assert (EMAIL_MARKER, PHONE_MARKER, CONTACT_MARKER) == (
        "%%EMAIL%%",
        "%%PHONE%%",
        "%%CONTACT%%",
    )


def test_style_rules_are_english_plain_text() -> None:
    joined = " ".join(STYLE_RULES)

    assert "English" in joined and "LaTeX" in joined
    assert "español" not in joined.lower()


def test_figures_in_english_notation_are_supported() -> None:
    assert (
        find_unsupported_figures("Indexed 1,214 jobs in 2024.", ["1,214 / 2024"]) == ()
    )


def test_restore_puts_the_longest_value_first() -> None:
    values = {
        CONTACT_MARKER: "ana@example.test | 600 000 000",
        EMAIL_MARKER: "ana@example.test",
        PHONE_MARKER: "600 000 000",
    }

    restored = restore_placeholders(
        "ana@example.test | 600 000 000 y ana@example.test", values
    )

    assert restored == "%%CONTACT%% y %%EMAIL%%"


def test_format_letter_date_is_english_and_ignores_locale() -> None:
    assert format_letter_date(date(2026, 12, 10)) == "10 December 2026"
    assert format_letter_date(date(2027, 3, 1)) == "1 March 2027"


def test_changed_fragments_returns_before_and_after_per_span() -> None:
    draft = "a\nb\nc\nd\ne"
    final = "a\nB\nc\nd\nE\nF"

    assert changed_fragments(draft, final) == (("b", "B"), ("e", "E\nF"))


def test_changed_fragments_without_changes_is_empty() -> None:
    assert changed_fragments("a\nb", "a\nb") == ()
