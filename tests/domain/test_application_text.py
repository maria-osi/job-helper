"""Marcadores, cifras no respaldadas y cambios de un texto de candidatura."""

from job_helper.domain.application_text import (
    STYLE_RULES,
    fill_placeholders,
    find_unsupported_figures,
    has_changes,
    restore_placeholders,
)

VALUES = {"{EMAIL}": "ana@example.test", "{TELEFONO}": "600 000 000"}


def test_fill_placeholders() -> None:
    text = "Escribe a {EMAIL} o llama al {TELEFONO}."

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
        restore_placeholders(final, VALUES) == "Mi correo es {EMAIL}, tel. {TELEFONO}."
    )
    assert restore_placeholders(final, {"{EMAIL}": ""}) == final
    assert not has_changes("Hola  mundo\n", " Hola mundo")
    assert has_changes("Hola mundo", "Hola, mundo")


def test_style_rules_are_not_empty() -> None:
    assert STYLE_RULES
    assert all(rule.strip() for rule in STYLE_RULES)
