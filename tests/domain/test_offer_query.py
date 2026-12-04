"""Consulta estructurada: validación de la salida del modelo y de la pregunta."""

from typing import Any

import pytest

from job_helper.domain.errors import DomainError, Kind
from job_helper.domain.offer_query import (
    OfferQuery,
    Period,
    build_offer_query,
    check_question,
)


def test_valid_output_builds_query() -> None:
    query = build_offer_query({"period": "this_month", "terms": ["Python", "FastAPI"]})

    assert query == OfferQuery(period=Period.THIS_MONTH, terms=("Python", "FastAPI"))


def test_missing_fields_default_to_any_period_and_no_terms() -> None:
    assert build_offer_query({}) == OfferQuery(period=Period.ANY, terms=())
    assert build_offer_query({"period": None, "terms": None}) == OfferQuery(
        period=Period.ANY, terms=()
    )


def test_terms_are_trimmed_and_deduplicated() -> None:
    query = build_offer_query({"terms": ["  Python ", "python", "PYTHON", "Go"]})

    assert query.terms == ("Python", "Go")


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "texto",
        ["period"],
        42,
        {"period": "yesterday"},
        {"period": 3},
        {"terms": "python"},
        {"terms": [1]},
        {"terms": [""]},
        {"terms": ["   "]},
        {"terms": ["python", None]},
        {"period": "any", "terms": [], "extra": 1},
    ],
)
def test_invalid_model_output_raises_query_invalid(raw: Any) -> None:
    with pytest.raises(DomainError) as info:
        build_offer_query(raw)

    assert info.value.code == "query.invalid"
    assert info.value.kind is Kind.VALIDATION


def test_check_question_trims() -> None:
    assert check_question("  ofertas de hoy \n") == "ofertas de hoy"


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_empty_question_raises_question_empty(text: str) -> None:
    with pytest.raises(DomainError) as info:
        check_question(text)

    assert info.value.code == "question.empty"
    assert info.value.kind is Kind.VALIDATION


def test_question_length_limit_is_500_after_trimming() -> None:
    assert check_question(" " + "a" * 500 + " ") == "a" * 500

    with pytest.raises(DomainError) as info:
        check_question("a" * 501)

    assert info.value.code == "question.too_long"
    assert info.value.kind is Kind.VALIDATION
