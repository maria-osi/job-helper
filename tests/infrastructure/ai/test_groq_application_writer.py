"""`GroqApplicationWriter` con `post` falso: sin red."""

import json
from datetime import datetime
from typing import Any

import pytest

from job_helper.application.application_writer import (
    ApplicationWriterError,
    Draft,
    WriteRequest,
)
from job_helper.domain.voice_example import DocumentKind, VoiceExample
from job_helper.infrastructure.ai.groq_application_writer import (
    GroqApplicationWriter,
)
from job_helper.infrastructure.ai.groq_client import GroqClient
from job_helper.infrastructure.ai.settings import AiSettings

EMAIL = "ana.ficticia@example.com"
PHONE = "+34 600 000 000"
SECRET = "SECRETO-MODELO-555"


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
    settings = AiSettings(api_key="gsk-clave-falsa", chat_model="modelo-x")
    return GroqClient(settings, lambda _: None, post=post), post


def request() -> WriteRequest:
    example = VoiceExample(
        external_id="1",
        kind=DocumentKind.CV,
        draft="borrador {EMAIL}",
        final="final {EMAIL}",
        saved_at=datetime(2026, 12, 1),
    )
    return WriteRequest(
        title="Data Engineer",
        company="Acme Ficticia",
        description="Pipelines con Python",
        cv=("Ana", "{EMAIL} | {TELEFONO}", "Python"),
        profile_text="Resumen: ingeniera de datos",
        facts=("Hecho uno",),
        claim_limit="Sin inventar",
        style_rules=("Tono directo",),
        cv_examples=(example,),
        letter_examples=(),
    )


def writer_for(outcome: object) -> tuple[GroqApplicationWriter, FakePost]:
    client, post = make_client(outcome)
    return GroqApplicationWriter(client), post


def reply(cv: object, letter: object) -> str:
    return json.dumps({"cv": cv, "letter": letter})


def test_write_returns_draft_and_request_has_no_contact_data() -> None:
    writer, post = writer_for(reply(["a", "b", "c"], ["Hola"]))
    draft = writer.write(request())

    assert draft == Draft(cv=("a", "b", "c"), letter=("Hola",))
    body = post.calls[0][2].decode()
    assert EMAIL not in body
    assert PHONE not in body
    assert "{EMAIL}" in body
    assert post.payload()["response_format"] == {"type": "json_object"}


def test_review_sends_draft_and_returns_final() -> None:
    writer, post = writer_for(reply(["x", "y", "z"], ["Revisada"]))
    draft = Draft(cv=("a", "b", "c"), letter=("Hola",))
    result = writer.review(draft, request())

    assert result.letter == ("Revisada",)
    assert "<borrador>" in post.user()
    assert EMAIL not in post.calls[0][2].decode()


BAD_REPLIES = [
    "no es json " + SECRET,
    json.dumps([1, 2]),
    reply(["a", "b"], ["Hola"]),  # número de párrafos distinto
    reply(["a", "b", "c"], []),
    reply(["a", "b", "c"], ["  ", ""]),
    reply(["a", 2, "c"], ["Hola"]),
    reply("texto", ["Hola"]),
    json.dumps({"cv": ["a", "b", "c"]}),
]


@pytest.mark.parametrize("raw", BAD_REPLIES)
def test_invalid_shape_raises_fixed_error_without_cause(raw: str) -> None:
    writer, _ = writer_for(raw)
    with pytest.raises(ApplicationWriterError) as caught:
        writer.write(request())
    error = caught.value
    assert error.__cause__ is None
    assert SECRET not in str(error)
    assert str(error) == "El modelo no respondió con la estructura esperada."


def test_client_failure_raises_fixed_error_without_cause() -> None:
    writer, _ = writer_for(OSError(f"red caída {SECRET}"))
    for call in (
        lambda: writer.write(request()),
        lambda: writer.review(Draft(cv=("a", "b", "c"), letter=("x",)), request()),
    ):
        with pytest.raises(ApplicationWriterError) as caught:
            call()
        assert caught.value.__cause__ is None
        assert SECRET not in str(caught.value)
        assert caught.value.args == (
            "El modelo no respondió con la estructura esperada.",
        )
