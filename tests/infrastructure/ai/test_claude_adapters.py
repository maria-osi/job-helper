"""Adaptadores de Claude con un cliente del SDK falso: sin red ni API real."""

import json
from collections.abc import Mapping
from datetime import date
from types import SimpleNamespace
from typing import Any

import anthropic
import pytest

from job_helper.application.answer_writer import OfferForWriter
from job_helper.application.offer_chat_model_error import OfferChatModelError
from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality
from job_helper.domain.offer_summary import OfferSummary
from job_helper.domain.scoring import Subscores
from job_helper.infrastructure.ai import anthropic_client
from job_helper.infrastructure.ai.anthropic_client import (
    ANTHROPIC_API_URL,
    TOOL_NAME,
    AnthropicClient,
)
from job_helper.infrastructure.ai.anthropic_settings import AnthropicSettings
from job_helper.infrastructure.ai.claude_answer_writer import (
    MAX_REASON_LENGTH,
    MAX_SUMMARY_LENGTH,
    ClaudeAnswerWriter,
)
from job_helper.infrastructure.ai.claude_question_interpreter import (
    ClaudeQuestionInterpreter,
)

KEY = "sk-ant-clave-secreta-999"
QUESTION = "ofertas con N8N este mes"
TODAY = date(2026, 12, 4)
FORBIDDEN = (
    "descripcion-privada https://linkedin.example/job/1 "
    "contacto@example.com perfil-privado"
)


class FakeMessages:
    def __init__(self, outcome: object) -> None:
        self.outcome = outcome
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> object:
        self.calls.append(kwargs)
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


class FakeSdk:
    def __init__(self, outcome: object) -> None:
        self.messages = FakeMessages(outcome)


def tool_response(payload: object, name: str = TOOL_NAME) -> object:
    block = SimpleNamespace(type="tool_use", name=name, input=payload)
    return SimpleNamespace(content=[block])


def make_client(outcome: object) -> tuple[AnthropicClient, FakeSdk]:
    sdk = FakeSdk(outcome)
    settings = AnthropicSettings(api_key=KEY, model="modelo-x")
    return AnthropicClient(settings, sdk_client=sdk), sdk


def offer(**changes: Any) -> OfferForWriter:
    data: dict[str, Any] = {
        "linkedin_id": "111",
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


def test_valid_invalid_and_failing_sdk_client() -> None:
    client, sdk = make_client(tool_response({"period": "month", "terms": ["n8n"]}))
    interpreter = ClaudeQuestionInterpreter(client)

    assert interpreter.interpret(QUESTION, TODAY) == {
        "period": "month",
        "terms": ["n8n"],
    }
    call = sdk.messages.calls[0]
    assert call["model"] == "modelo-x"
    assert call["tool_choice"] == {"type": "tool", "name": TOOL_NAME}

    bad, _ = make_client(SimpleNamespace(content=[]))
    with pytest.raises(OfferChatModelError):
        ClaudeQuestionInterpreter(bad).interpret(QUESTION, TODAY)

    failing, _ = make_client(RuntimeError(KEY))
    with pytest.raises(OfferChatModelError):
        ClaudeAnswerWriter(failing).write(QUESTION, (offer(),), SUMMARY)


def test_interpreter_sends_only_question_and_date() -> None:
    client, sdk = make_client(tool_response({"period": "any", "terms": []}))

    ClaudeQuestionInterpreter(client).interpret(QUESTION, TODAY)

    call = sdk.messages.calls[0]
    assert len(call["messages"]) == 1
    user = call["messages"][0]["content"]
    assert QUESTION in user
    assert "2026-12-04" in user
    assert set(call) == {
        "model",
        "max_tokens",
        "system",
        "messages",
        "tools",
        "tool_choice",
    }
    assert KEY not in json.dumps(call, default=str)


def test_writer_never_sends_description_url_contact_or_profile() -> None:
    client, sdk = make_client(tool_response({"summary": "ok", "reasons": {}}))
    # El tipo de entrada no tiene esos campos: lo que ve el modelo sale de él.
    fields = set(OfferForWriter.__dataclass_fields__)
    assert not fields & {"description", "url", "contact", "profile"}

    ClaudeAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    sent = json.dumps(sdk.messages.calls[0], ensure_ascii=False, default=str)
    for fragment in FORBIDDEN.split():
        assert fragment not in sent
    for fragment in ("111", "Ingeniero N8N", "Acme", QUESTION, "remote", "80"):
        assert fragment in sent
    assert KEY not in sent


def test_writer_accepts_offer_without_salary() -> None:
    client, _ = make_client(tool_response({"summary": "ok", "reasons": {"111": "x"}}))

    draft = ClaudeAnswerWriter(client).write(QUESTION, (offer(salary=None),), SUMMARY)

    assert draft.summary_text == "ok"
    assert draft.reasons == {"111": "x"}


@pytest.mark.parametrize("summary", ["", "   ", None, 5, ["a"], {"a": 1}])
def test_empty_or_non_text_summary_is_dropped(summary: object) -> None:
    client, _ = make_client(
        tool_response({"summary": summary, "reasons": {"111": "x"}})
    )

    draft = ClaudeAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.summary_text is None
    assert draft.reasons == {"111": "x"}


def test_invalid_reasons_are_dropped() -> None:
    reasons = {"111": "  buena  ", "222": "", "333": 7, "444": None, "555": "   "}
    client, _ = make_client(tool_response({"summary": "ok", "reasons": reasons}))

    draft = ClaudeAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.reasons == {"111": "buena"}


@pytest.mark.parametrize("reasons", [None, "texto", ["a"], 3])
def test_reasons_that_are_not_a_mapping_give_no_reasons(reasons: object) -> None:
    client, _ = make_client(tool_response({"summary": "ok", "reasons": reasons}))

    draft = ClaudeAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.summary_text == "ok"
    assert draft.reasons == {}


def test_long_texts_are_truncated() -> None:
    payload = {
        "summary": "s" * (MAX_SUMMARY_LENGTH + 50),
        "reasons": {"111": "r" * (MAX_REASON_LENGTH + 50)},
    }
    client, _ = make_client(tool_response(payload))

    draft = ClaudeAnswerWriter(client).write(QUESTION, (offer(),), SUMMARY)

    assert draft.summary_text is not None
    assert len(draft.summary_text) == MAX_SUMMARY_LENGTH
    assert len(draft.reasons["111"]) == MAX_REASON_LENGTH


@pytest.mark.parametrize(
    "outcome",
    [
        SimpleNamespace(content=[]),
        SimpleNamespace(content=[SimpleNamespace(type="text", text="hola")]),
        tool_response({"a": 1}, name="otra"),
        tool_response("no es un objeto"),
        tool_response(["lista"]),
        tool_response(None),
    ],
)
def test_responses_without_the_expected_structure_raise_safe_error(
    outcome: object,
) -> None:
    client, _ = make_client(outcome)

    with pytest.raises(OfferChatModelError) as info:
        client.complete_json("sistema", "usuario", {"type": "object"})

    assert str(info.value) == "El modelo no respondió con la estructura esperada."
    assert info.value.__cause__ is None
    assert info.value.__context__ is None


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError(f"401 clave {KEY} rechazada"),
        TimeoutError(f"tiempo agotado {QUESTION}"),
        ValueError("límite de uso"),
    ],
)
def test_sdk_errors_become_safe_error_without_cause_or_sdk_text(
    error: Exception,
) -> None:
    client, _ = make_client(error)

    with pytest.raises(OfferChatModelError) as info:
        client.complete_json("sistema", QUESTION, {"type": "object"})

    text = f"{info.value} {info.value!r} {info.value.args}"
    assert KEY not in text
    assert QUESTION not in text
    assert str(error) not in text
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True


def test_returns_the_tool_object_without_validating_its_shape() -> None:
    payload: Mapping[str, object] = {"cualquier": "cosa"}
    client, sdk = make_client(tool_response(payload))

    assert client.complete_json("sis", "usr", {"type": "object"}) == payload
    call = sdk.messages.calls[0]
    assert call["system"] == "sis"
    assert call["tools"][0]["name"] == TOOL_NAME
    assert call["tools"][0]["input_schema"] == {"type": "object"}


def test_real_sdk_client_uses_fixed_url_and_ignores_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://intruso.example.com")
    created: list[dict[str, Any]] = []

    class RecordingSdk:
        def __init__(self, **kwargs: Any) -> None:
            created.append(kwargs)

    monkeypatch.setattr(anthropic_client.anthropic, "Anthropic", RecordingSdk)

    AnthropicClient(AnthropicSettings(api_key=KEY, model="modelo-x"))

    assert created[0]["base_url"] == ANTHROPIC_API_URL == "https://api.anthropic.com"
    assert created[0]["api_key"] == KEY
    assert created[0]["timeout"] == anthropic_client.REQUEST_TIMEOUT_SECONDS
    assert created[0]["max_retries"] == anthropic_client.MAX_RETRIES


def test_real_sdk_base_url_is_fixed_even_with_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://intruso.example.com")

    client = AnthropicClient(AnthropicSettings(api_key=KEY, model="modelo-x"))

    sdk = client._sdk  # noqa: SLF001
    assert isinstance(sdk, anthropic.Anthropic)
    assert str(sdk.base_url).startswith("https://api.anthropic.com")
    assert "intruso" not in str(sdk.base_url)
