"""Adaptadores del chat sobre GroqClient con `post` falso: sin red."""

import json
from datetime import date
from typing import Any

import pytest

from job_helper.application.answer_writer import OfferForWriter
from job_helper.application.offer_chat_model_error import OfferChatModelError
from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality
from job_helper.domain.offer_summary import OfferSummary
from job_helper.domain.scoring import Subscores
from job_helper.infrastructure.ai.groq_answer_writer import (
    MAX_REASON_LENGTH,
    MAX_SUMMARY_LENGTH,
    GroqAnswerWriter,
)
from job_helper.infrastructure.ai.groq_client import GROQ_API_URL, GroqClient
from job_helper.infrastructure.ai.groq_question_interpreter import (
    GroqQuestionInterpreter,
)
from job_helper.infrastructure.ai.settings import AiSettings

KEY = "gsk-clave-secreta-999"
QUESTION = "ofertas con N8N este mes"
TODAY = date(2026, 12, 4)


class FakePost:
    def __init__(self, outcome: object) -> None:
        self.outcome = outcome
        self.calls: list[tuple[str, dict[str, str], bytes]] = []

    def __call__(self, url: str, headers: dict[str, str], body: bytes) -> bytes:
        self.calls.append((url, headers, body))
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        envelope = {"choices": [{"message": {"content": self.outcome}}]}
        return json.dumps(envelope).encode()

    def payload(self, index: int = 0) -> dict[str, Any]:
        return json.loads(self.calls[index][2])

    def user(self, index: int = 0) -> str:
        return self.payload(index)["messages"][1]["content"]


def make_client(outcome: object) -> tuple[GroqClient, FakePost]:
    post = FakePost(outcome)
    settings = AiSettings(api_key=KEY, chat_model="modelo-x")
    return GroqClient(settings, lambda _: None, post=post), post


def answering(payload: object) -> tuple[GroqClient, FakePost]:
    return make_client(json.dumps(payload))


def offer(**changes: Any) -> OfferForWriter:
    data: dict[str, Any] = {
        "external_id": "111",
        "title": "Ingeniero N8N",
        "company": "Acme",
        "modality": Modality.REMOTE,
        "salary": AnnualSalary(minimum=40000, maximum=50000),
        "total": 80,
        "subscores": Subscores(
            stack_fit=1,
            seniority=2,
            modality_and_location=3,
            salary=4,
            company_trust=5,
            company_size=6,
        ),
    }
    data.update(changes)
    return OfferForWriter(**data)


SUMMARY = OfferSummary(
    count=1,
    companies=("Acme",),
    modalities=((Modality.REMOTE, 1),),
    salary_minimum=40000,
    salary_maximum=50000,
)


def between(text: str, tag: str) -> str:
    return text.split(f"<{tag}>\n")[1].split(f"\n</{tag}>")[0]


def test_chat_adapters_send_minimal_data_to_groq() -> None:
    interpreter_client, asked = answering({"period": "month", "terms": ["n8n"]})
    writer_client, written = answering({"summary": "ok", "reasons": {"111": "x"}})

    query = GroqQuestionInterpreter(interpreter_client).interpret(QUESTION, TODAY)
    draft = GroqAnswerWriter(writer_client).write(QUESTION, (offer(),), SUMMARY)

    assert query == {"period": "month", "terms": ["n8n"]}
    assert draft.summary_text == "ok"
    assert draft.reasons == {"111": "x"}
    for post in (asked, written):
        url, headers, body = post.calls[0]
        assert url == f"{GROQ_API_URL}/chat/completions"
        assert headers["Authorization"] == f"Bearer {KEY}"
        payload = post.payload()
        assert payload["model"] == "modelo-x"
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["max_completion_tokens"] > 0
        assert "JSON" in payload["messages"][0]["content"]
        assert KEY not in body.decode()

    assert asked.user() == f"Hoy es 2026-12-04.\n<pregunta>\n{QUESTION}\n</pregunta>"

    assert between(written.user(), "pregunta") == QUESTION
    data = json.loads(between(written.user(), "datos"))
    assert set(data) == {"offers", "summary"}
    assert set(data["offers"][0]) == {
        "id",
        "title",
        "company",
        "modality",
        "salary",
        "total",
        "subscores",
    }
    assert set(data["summary"]) == {
        "count",
        "companies",
        "modalities",
        "salary_minimum",
        "salary_maximum",
    }
    # El tipo de entrada no admite descripción, URL, contacto ni perfil.
    fields = set(OfferForWriter.__dataclass_fields__)
    assert not fields & {"description", "url", "hiring_contact", "profile"}


def test_writer_accepts_offer_without_salary() -> None:
    client, post = answering({"summary": "ok", "reasons": {}})

    GroqAnswerWriter(client).write(QUESTION, (offer(salary=None),), SUMMARY)

    assert json.loads(between(post.user(), "datos"))["offers"][0]["salary"] is None


@pytest.mark.parametrize("summary", ["", "   ", None, 5, ["a"], {"a": 1}])
def test_empty_or_non_text_summary_is_dropped(summary: object) -> None:
    client, _ = answering({"summary": summary, "reasons": {"111": "x"}})

    draft = GroqAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.summary_text is None
    assert draft.reasons == {"111": "x"}


def test_invalid_reasons_are_dropped() -> None:
    reasons = {"111": "  buena  ", "222": "", "333": 7, "444": None, "555": "   "}
    client, _ = answering({"summary": "ok", "reasons": reasons})

    draft = GroqAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.reasons == {"111": "buena"}


@pytest.mark.parametrize("reasons", [None, "texto", ["a"], 3])
def test_reasons_that_are_not_a_mapping_give_no_reasons(reasons: object) -> None:
    client, _ = answering({"summary": "ok", "reasons": reasons})

    draft = GroqAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.summary_text == "ok"
    assert draft.reasons == {}


def test_long_texts_are_truncated() -> None:
    client, _ = answering(
        {
            "summary": "s" * (MAX_SUMMARY_LENGTH + 50),
            "reasons": {"111": "r" * (MAX_REASON_LENGTH + 50)},
        }
    )

    draft = GroqAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.summary_text is not None
    assert len(draft.summary_text) == MAX_SUMMARY_LENGTH
    assert len(draft.reasons["111"]) == MAX_REASON_LENGTH


def interpret(client: GroqClient) -> object:
    return GroqQuestionInterpreter(client).interpret(QUESTION, TODAY)


def write(client: GroqClient) -> object:
    return GroqAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)


@pytest.mark.parametrize("call", [interpret, write])
@pytest.mark.parametrize(
    "outcome",
    [
        f"texto libre {KEY}",
        '["lista"]',
        '"cadena"',
        "null",
        "",
        None,
        OSError(f"{KEY} {QUESTION}"),
        TimeoutError(QUESTION),
    ],
)
def test_failures_become_safe_chat_model_error(call: Any, outcome: object) -> None:
    client, _ = make_client(outcome)

    with pytest.raises(OfferChatModelError) as info:
        call(client)

    text = f"{info.value} {info.value!r}"
    assert KEY not in text
    assert QUESTION not in text
    assert info.value.__cause__ is None
    assert info.value.__context__ is None or info.value.__suppress_context__
