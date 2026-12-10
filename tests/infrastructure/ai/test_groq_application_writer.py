"""`GroqApplicationWriter` con `post` falso: sin red."""

import json
from dataclasses import replace
from datetime import datetime
from typing import Any

import pytest

from job_helper.application.application_writer import (
    ApplicationWriterError,
    Draft,
    WriteRequest,
)
from job_helper.domain.application_document import CvContent, LetterContent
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
        draft="line one\nold line\nline three",
        final="line one\nnew line %%EMAIL%%\nline three",
        saved_at=datetime(2026, 12, 1),
    )
    return WriteRequest(
        title="Data Engineer",
        company="Acme Ficticia",
        description="Pipelines with Python",
        cv_text="## Experience\n- Built pipelines",
        profile_text="Summary: data engineer",
        facts=("Fact one",),
        claim_limit="No invention",
        style_rules=("Direct tone",),
        cv_examples=(example,),
        letter_examples=(),
    )


def writer_for(outcome: object) -> tuple[GroqApplicationWriter, FakePost]:
    client, post = make_client(outcome)
    return GroqApplicationWriter(client), post


def valid(**cv_overrides: object) -> dict[str, Any]:
    cv: dict[str, Any] = {
        "summary": ["I build data tools."],
        "skills": [{"label": "Languages", "items": ["Python"]}],
        "projects": [{"title": "P", "note": "n", "bullets": ["b"]}],
        "experience": [
            {
                "title": "Dev",
                "organization": "Acme",
                "dates": "2020",
                "location": "Madrid",
                "bullets": ["x"],
            }
        ],
        "education": [{"title": "BSc", "dates": "2015", "bullets": []}],
    }
    cv.update(cv_overrides)
    return {
        "cv": cv,
        "letter": {"opening": "Hi", "relevance": "Rel", "motivation": "Mot"},
    }


def test_write_returns_structured_draft_and_request_has_no_contact_data() -> None:
    writer, post = writer_for(json.dumps(valid()))
    draft = writer.write(request())

    assert isinstance(draft, Draft)
    assert draft.cv.summary == ("I build data tools.",)
    assert draft.cv.skills[0].items == ("Python",)
    assert draft.cv.experience[0].organization == "Acme"
    assert draft.letter.opening == "Hi"
    body = post.calls[0][2].decode()
    assert EMAIL not in body
    assert PHONE not in body
    assert post.payload()["response_format"] == {"type": "json_object"}
    user = post.user()
    for tag in ("<offer>", "<master_cv>", "<profile>", "<facts>", "<rules>"):
        assert tag in user
    assert "## Experience" in user


def test_examples_are_changed_fragments_only() -> None:
    writer, post = writer_for(json.dumps(valid()))
    writer.write(request())

    user = post.user()
    assert '"before": "old line"' in user
    assert "new line %%EMAIL%%" in user
    assert "line one" not in user
    assert "line three" not in user


def test_prompts_are_in_english() -> None:
    writer, post = writer_for(json.dumps(valid()))
    writer.write(request())

    system = post.payload()["messages"][0]["content"]
    assert "You tailor a CV" in system
    assert "DOCX" not in system


def test_missing_description_is_flagged() -> None:
    writer, post = writer_for(json.dumps(valid()))
    req = replace(request(), description=None)

    writer.write(req)

    assert "no description" in post.user()


def test_review_sends_draft_and_returns_final() -> None:
    reviewed = valid()
    reviewed["letter"]["opening"] = "Reviewed"
    writer, post = writer_for(json.dumps(reviewed))
    draft = Draft(
        cv=CvContent(
            summary=("a",), skills=(), projects=(), experience=(), education=()
        ),
        letter=LetterContent(opening="o", relevance="r", motivation="m"),
    )
    result = writer.review(draft, request())

    assert result.letter.opening == "Reviewed"
    assert "<draft>" in post.user()
    assert EMAIL not in post.calls[0][2].decode()


def _reply(**changes: Any) -> str:
    data = valid()
    data.update(changes)
    return json.dumps(data)


def _without(section: str, key: str) -> str:
    data = valid()
    del data[section][key]
    return json.dumps(data)


BAD_REPLIES = [
    "not json " + SECRET,
    json.dumps([1, 2]),
    _reply(cv="text"),
    _reply(letter=None),
    _without("cv", "summary"),
    _without("cv", "education"),
    _without("letter", "motivation"),
    json.dumps(valid(summary=[])),
    json.dumps(valid(summary=["  "])),
    json.dumps(valid(summary="text")),
    json.dumps(valid(skills=[{"label": 1, "items": []}])),
    json.dumps(valid(projects=[{"title": "t", "note": "n", "bullets": [2]}])),
    json.dumps(valid(experience=["text"])),
    _reply(letter={"opening": "", "relevance": "r", "motivation": "m"}),
    _reply(letter={"opening": "o", "relevance": 3, "motivation": "m"}),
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


def test_empty_lists_are_valid() -> None:
    data = valid(skills=[], projects=[], experience=[], education=[])
    writer, _ = writer_for(json.dumps(data))

    draft = writer.write(request())

    assert draft.cv.skills == ()
    assert draft.cv.experience == ()


def test_client_failure_raises_fixed_error_without_cause() -> None:
    writer, _ = writer_for(OSError(f"red caída {SECRET}"))
    draft = Draft(
        cv=CvContent(
            summary=("a",), skills=(), projects=(), experience=(), education=()
        ),
        letter=LetterContent(opening="o", relevance="r", motivation="m"),
    )
    for call in (
        lambda: writer.write(request()),
        lambda: writer.review(draft, request()),
    ):
        with pytest.raises(ApplicationWriterError) as caught:
            call()
        assert caught.value.__cause__ is None
        assert SECRET not in str(caught.value)
        assert caught.value.args == (
            "El modelo no respondió con la estructura esperada.",
        )
