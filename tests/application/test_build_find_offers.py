"""Caso de uso find_offers con dobles en memoria."""

import dataclasses
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from job_helper.application.answer_writer import DraftAnswer, OfferForWriter
from job_helper.application.build_find_offers import (
    FIND_OFFERS_SIZE,
    FoundOffers,
    build_find_offers,
)
from job_helper.application.offer_chat_model_error import OfferChatModelError
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.errors import DomainError
from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality
from job_helper.domain.offer_query import Period
from job_helper.domain.offer_summary import OfferSummary
from job_helper.domain.scoring import Subscores

NOW = datetime(2030, 6, 12, 15, 30, tzinfo=UTC)
SUBSCORES = Subscores(
    stack_fit=1,
    seniority=1,
    modality_and_location=1,
    salary=1,
    company_trust=1,
    company_size=1,
)


def cataloged(external_id: str, **changes: Any) -> CatalogedOffer:
    fields: dict[str, Any] = {
        "external_id": external_id,
        "title": f"Automatizador {external_id}",
        "company": f"Empresa {external_id}",
        "url": f"https://www.linkedin.com/jobs/view/{external_id}",
        "modality": Modality.REMOTE,
        "salary": AnnualSalary(minimum=40000, maximum=50000),
        "description": "Flujos con N8N y APIs. Contacta con Persona Ejemplo.",
        "subscores": SUBSCORES,
        "total": 70,
        "saved_at": NOW - timedelta(hours=1),
    }
    fields.update(changes)
    return CatalogedOffer(**fields)


class FakeCatalog:
    def __init__(self, offers: list[CatalogedOffer]) -> None:
        self.offers = offers
        self.reads = 0

    def save(self, offer: CatalogedOffer) -> None: ...

    def list_offers(self) -> tuple[CatalogedOffer, ...]:
        self.reads += 1
        return tuple(self.offers)

    def suppress_before(self, cutoff: datetime) -> int:
        return 0


class FakeInterpreter:
    def __init__(self, raw: object = None, error: Exception | None = None) -> None:
        self.raw = raw
        self.error = error
        self.calls: list[tuple[str, date]] = []

    def interpret(self, question: str, today: date) -> object:
        self.calls.append((question, today))
        if self.error:
            raise self.error
        return self.raw


class FakeWriter:
    def __init__(
        self,
        draft: DraftAnswer | None = None,
        error: Exception | None = None,
    ) -> None:
        self.draft = draft or DraftAnswer(summary_text="Resumen.", reasons={})
        self.error = error
        self.calls: list[tuple[str, tuple[OfferForWriter, ...], OfferSummary]] = []

    def write(
        self,
        question: str,
        offers: tuple[OfferForWriter, ...],
        summary: OfferSummary,
    ) -> DraftAnswer:
        self.calls.append((question, offers, summary))
        if self.error:
            raise self.error
        return self.draft


class Setup:
    def __init__(
        self,
        offers: list[CatalogedOffer],
        raw: object = None,
        draft: DraftAnswer | None = None,
    ) -> None:
        self.catalog = FakeCatalog(offers)
        self.interpreter = FakeInterpreter(
            raw if raw is not None else {"period": "this_month", "terms": ["n8n"]}
        )
        self.writer = FakeWriter(draft)
        self.find: Callable[[str], FoundOffers] = build_find_offers(
            catalog=self.catalog,
            interpreter=self.interpreter,
            writer=self.writer,
            clock=lambda: NOW,
        )


def test_find_offers_this_month_with_term() -> None:
    inside = cataloged("1")
    old = cataloged("2", saved_at=datetime(2030, 5, 20, tzinfo=UTC))
    other = cataloged("3", title="Contable", description="Hojas de cálculo.")
    setup = Setup([inside, old, other])

    result = setup.find("  dame ofertas de este mes con N8N ")

    assert [f.offer.external_id for f in result.offers] == ["1"]
    assert result.query.period is Period.THIS_MONTH
    assert result.query.terms == ("n8n",)
    assert setup.interpreter.calls == [("dame ofertas de este mes con N8N", NOW.date())]


def test_each_offer_carries_catalog_fields_and_reason() -> None:
    offer = cataloged("1")
    draft = DraftAnswer(summary_text="Piden N8N.", reasons={"1": "Encaja con N8N."})
    setup = Setup([offer], draft=draft)

    result = setup.find("n8n")

    found = result.offers[0]
    assert found.offer == offer
    assert found.offer.url == "https://www.linkedin.com/jobs/view/1"
    assert found.reason == "Encaja con N8N."
    assert result.summary_text == "Piden N8N."
    assert result.summary.count == 1


def test_offer_without_reason_has_none() -> None:
    setup = Setup([cataloged("1")], draft=DraftAnswer(summary_text=None, reasons={}))

    result = setup.find("n8n")

    assert result.offers[0].reason is None
    assert result.summary_text is None


def test_no_matches_does_not_call_writer() -> None:
    setup = Setup([cataloged("1", description="Otra cosa", title="Otro")])

    result = setup.find("n8n")

    assert result.offers == ()
    assert result.summary.count == 0
    assert result.summary_text is None
    assert setup.writer.calls == []


def test_empty_catalog_returns_empty_without_writer() -> None:
    setup = Setup([])

    result = setup.find("n8n")

    assert result.offers == ()
    assert setup.writer.calls == []


def test_shows_five_and_summarizes_all() -> None:
    offers = [
        cataloged(str(i), total=50 + i, company=f"Empresa {i}") for i in range(1, 8)
    ]
    setup = Setup(offers)

    result = setup.find("n8n")

    assert FIND_OFFERS_SIZE == 5
    assert [f.offer.external_id for f in result.offers] == ["7", "6", "5", "4", "3"]
    assert result.summary.count == 7
    assert len(result.summary.companies) == 7
    sent = setup.writer.calls[0]
    assert [o.external_id for o in sent[1]] == ["7", "6", "5", "4", "3"]
    assert sent[2] == result.summary


def test_cb02_any_period_without_terms_returns_best_five_unblocked() -> None:
    offers = [cataloged(str(i), total=i * 10) for i in range(1, 8)]
    offers.append(cataloged("blocked", total=100, saved_at=NOW - timedelta(days=31)))
    offers.append(cataloged("naive", total=100, saved_at=datetime(2030, 6, 12)))
    setup = Setup(offers, raw={"period": "any", "terms": []})

    result = setup.find("lo mejor")

    assert [f.offer.external_id for f in result.offers] == ["7", "6", "5", "4", "3"]
    assert result.summary.count == 7


def test_cb02_empty_mapping_means_any_period_and_no_terms() -> None:
    setup = Setup([cataloged("1")], raw={})

    result = setup.find("lo que haya")

    assert result.query.period is Period.ANY
    assert result.query.terms == ()
    assert len(result.offers) == 1


def test_invalid_query_does_not_read_catalog() -> None:
    setup = Setup([cataloged("1")], raw={"period": "forever", "terms": ["x"]})

    with pytest.raises(DomainError) as raised:
        setup.find("algo")

    assert raised.value.code == "query.invalid"
    assert setup.catalog.reads == 0
    assert setup.writer.calls == []


@pytest.mark.parametrize("raw", ["texto", ["a"], 3, {"extra": 1}, {"terms": "n8n"}])
def test_non_conforming_model_output_is_invalid(raw: object) -> None:
    setup = Setup([cataloged("1")], raw=raw)

    with pytest.raises(DomainError) as raised:
        setup.find("algo")

    assert raised.value.code == "query.invalid"
    assert setup.catalog.reads == 0


def test_reason_for_unknown_id_is_discarded() -> None:
    draft = DraftAnswer(
        summary_text="Resumen.",
        reasons={"1": "Buena.", "ghost": "Inventada.", "6": "Fuera del tope."},
    )
    offers = [cataloged(str(i), total=100 - i) for i in range(1, 7)]
    setup = Setup(offers, draft=draft)

    result = setup.find("n8n")

    assert [f.offer.external_id for f in result.offers] == ["1", "2", "3", "4", "5"]
    assert result.offers[0].reason == "Buena."
    assert all(f.reason is None for f in result.offers[1:])
    assert "ghost" not in {f.offer.external_id for f in result.offers}


def test_writer_receives_only_allowed_fields() -> None:
    setup = Setup([cataloged("1")])

    setup.find("n8n")

    question, offers, _ = setup.writer.calls[0]
    assert question == "n8n"
    assert len(offers) == 1
    sent = offers[0]
    assert isinstance(sent, OfferForWriter)
    fields = {f.name for f in dataclasses.fields(sent)}
    assert fields == {
        "external_id",
        "title",
        "company",
        "modality",
        "salary",
        "total",
        "subscores",
    }
    flat = repr(sent)
    assert "linkedin.com" not in flat
    assert "Persona Ejemplo" not in flat
    assert "N8N y APIs" not in flat


@pytest.mark.parametrize(
    ("question", "code"),
    [
        ("", "question.empty"),
        ("   \n", "question.empty"),
        ("x" * 501, "question.too_long"),
    ],
)
def test_cb01_bad_question_fails_before_model(question: str, code: str) -> None:
    setup = Setup([cataloged("1")])

    with pytest.raises(DomainError) as raised:
        setup.find(question)

    assert raised.value.code == code
    assert setup.interpreter.calls == []
    assert setup.catalog.reads == 0


def test_question_of_500_characters_is_accepted() -> None:
    setup = Setup([cataloged("1")])

    setup.find("x" * 500)

    assert len(setup.interpreter.calls) == 1


def test_interpreter_failure_propagates() -> None:
    setup = Setup([cataloged("1")])
    setup.interpreter.error = OfferChatModelError("fallo")

    with pytest.raises(OfferChatModelError):
        setup.find("n8n")

    assert setup.catalog.reads == 0


def test_writer_failure_propagates_without_partial_result() -> None:
    setup = Setup([cataloged("1")])
    setup.writer.error = OfferChatModelError("fallo")

    with pytest.raises(OfferChatModelError):
        setup.find("n8n")
