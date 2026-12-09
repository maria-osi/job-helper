"""AiTechnologyExtractor con un envío falso: sin red y con datos ficticios."""

import json
import urllib.error
from email.message import Message

import pytest

from job_helper.application.technology_extractor import TechnologyExtractionError
from job_helper.domain.profile_terms import extract_stack_text
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.infrastructure.ai.ai_technology_extractor import (
    MAX_TECHNOLOGIES,
    AiTechnologyExtractor,
)
from job_helper.infrastructure.ai.groq_client import (
    GROQ_API_URL,
    MAX_RETRIES,
    GroqClient,
)
from job_helper.infrastructure.ai.settings import AiSettings, load_ai_settings

API_KEY = "clave-ficticia-123"
SETTINGS = AiSettings(api_key=API_KEY, chat_model="modelo-x")
TITLE = "Titulo ficticio unico"
DESCRIPTION = "Descripcion ficticia unica"
STACK = "Stack ficticio unico"


def judged(*names: str) -> list[dict[str, str]]:
    return [{"skill": n, "coverage": "full"} for n in names]


class FakePost:
    def __init__(self, content: object = None, raw: bytes | None = None) -> None:
        self.raw = raw
        if raw is None:
            body = {"choices": [{"message": {"content": content}}]}
            self.raw = json.dumps(body).encode("utf-8")
        self.calls: list[tuple[str, dict[str, str], bytes]] = []

    def __call__(self, url: str, headers: dict[str, str], body: bytes) -> bytes:
        self.calls.append((url, headers, body))
        assert self.raw is not None
        return self.raw


def extractor_with(post, settings: AiSettings = SETTINGS) -> AiTechnologyExtractor:
    return AiTechnologyExtractor(GroqClient(settings, lambda _: None, post=post))


def extract(post: FakePost) -> tuple[SkillCoverage, ...]:
    return extractor_with(post).extract(TITLE, DESCRIPTION, STACK)


def test_normalizes_list() -> None:
    many = [f"Tec{i}" for i in range(40)]
    entries = judged("  Python ", "", "   ", "python", "PYTHON", "Café", "cafe", *many)

    result = extract(FakePost(json.dumps(entries)))

    names = [r.skill for r in result]
    assert names[:3] == ["Python", "Café", "Tec0"]
    assert len(result) == MAX_TECHNOLOGIES
    assert len({n.casefold() for n in names}) == len(names)
    assert "" not in names


def test_extraction_goes_to_groq_with_configured_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    intruder = "https://intruso.example.com/v1"
    monkeypatch.setenv("AI_BASE_URL", intruder)
    settings = load_ai_settings(
        {
            "AI_BASE_URL": intruder,
            "AI_API_KEY": API_KEY,
            "AI_CHAT_MODEL": "modelo-x",
        }
    )
    post = FakePost(json.dumps(judged("Python")))

    extractor_with(post, settings).extract(TITLE, DESCRIPTION, STACK)

    url, headers, body = post.calls[0]
    payload = json.loads(body)
    sent = json.dumps(payload, ensure_ascii=False)
    assert url == f"{GROQ_API_URL}/chat/completions"
    assert "response_format" not in payload
    assert payload["model"] == "modelo-x"
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert TITLE in sent
    assert DESCRIPTION in sent
    assert STACK in sent
    assert API_KEY not in sent


@pytest.mark.parametrize(
    "content",
    [
        "no es json",
        '{"a": 1}',
        "[1, 2]",
        '["a"]',
        '[{"skill": "a", "coverage": "mucho"}]',
        '[{"skill": 3, "coverage": "full"}]',
        '[{"skill": "a", "coverage": "full", "required": "no"}]',
        '[{"skill": "a", "coverage": "full", "required": null}]',
        '[{"skill": "a", "coverage": "full", "required": 1}]',
        None,
    ],
)
def test_invalid_response_raises(content: object) -> None:
    with pytest.raises(TechnologyExtractionError) as error:
        extract(FakePost(content))

    message = str(error.value)
    assert error.value.__cause__ is None
    for secret in (API_KEY, GROQ_API_URL, TITLE, DESCRIPTION):
        assert secret not in message


def test_transport_failure_raises_fixed_error() -> None:
    def failing(url: str, headers: dict[str, str], body: bytes) -> bytes:
        raise OSError(f"{API_KEY} {url}")

    extractor = extractor_with(failing)

    with pytest.raises(TechnologyExtractionError) as error:
        extractor.extract(TITLE, None, STACK)

    assert API_KEY not in str(error.value)
    assert GROQ_API_URL not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__


def test_exhausted_rate_limit_is_extraction_error() -> None:
    calls: list[str] = []

    def limited(url: str, headers: dict[str, str], body: bytes) -> bytes:
        calls.append(url)
        raise urllib.error.HTTPError(url, 429, API_KEY, Message(), None)

    with pytest.raises(TechnologyExtractionError) as error:
        extractor_with(limited).extract(TITLE, DESCRIPTION, STACK)

    assert len(calls) == MAX_RETRIES + 1
    assert API_KEY not in str(error.value)
    assert error.value.__cause__ is None


def test_malformed_envelope_raises() -> None:
    with pytest.raises(TechnologyExtractionError):
        extract(FakePost(raw=b'{"sin": "choices"}'))


ENTRIES = judged("  Python ", "Docker", "python", "Café")


def test_reads_fenced_json_with_label() -> None:
    plain = extract(FakePost(json.dumps(ENTRIES)))
    fenced = f"```json\n{json.dumps(ENTRIES)}\n```"

    assert extract(FakePost(fenced)) == plain
    assert extract(FakePost(f"\n  {fenced}\n\n")) == plain
    assert [p.skill for p in plain] == ["Python", "Docker", "Café"]
    assert all(p.coverage is Coverage.FULL for p in plain)


def test_reads_fenced_json_without_label() -> None:
    plain = extract(FakePost(json.dumps(ENTRIES)))
    fenced = f"```\n{json.dumps(ENTRIES)}\n```"

    assert extract(FakePost(fenced)) == plain
    assert extract(FakePost(f" \n{fenced}\n ")) == plain


@pytest.mark.parametrize(
    "content",
    [
        "texto libre",
        "```json\ntexto libre\n```",
        '{"a": 1}',
        '```json\n{"a": 1}\n```',
        '["a", 3]',
        '```\n["a", 3]\n```',
        "```json\n```",
        '```json\n["Python"]',
        "```json\n\n```",
    ],
)
def test_non_array_text_still_fails(content: str) -> None:
    with pytest.raises(TechnologyExtractionError) as error:
        extract(FakePost(content))

    message = str(error.value)
    assert message == "No se pudieron extraer las tecnologías de las ofertas."
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__
    for secret in (API_KEY, GROQ_API_URL, TITLE, DESCRIPTION):
        assert secret not in message


PROFILE_WITH_SEARCH = """# Perfil

## Dominado
Python y SQL

## En aprendizaje
Rust

## Qué busco
Secreto de busqueda ficticio
"""


def test_request_has_only_offer_and_stack_text() -> None:
    post = FakePost(json.dumps(judged("Python")))
    stack = extract_stack_text(PROFILE_WITH_SEARCH)

    extractor_with(post).extract(TITLE, DESCRIPTION, stack)

    payload = json.loads(post.calls[0][2])
    sent = json.dumps(payload, ensure_ascii=False)
    assert "Python y SQL" in sent
    assert "Rust" in sent
    assert TITLE in sent
    assert DESCRIPTION in sent
    assert "Qué busco" not in sent
    assert "Secreto de busqueda" not in sent
    assert "# Perfil" not in sent


def test_unknown_coverage_invalidates_whole_response() -> None:
    mixed = [
        {"skill": "Python", "coverage": "full"},
        {"skill": "Docker", "coverage": "mucho"},
    ]

    with pytest.raises(TechnologyExtractionError) as error:
        extract(FakePost(json.dumps(mixed)))

    assert str(error.value) == "No se pudieron extraer las tecnologías de las ofertas."
    assert error.value.__cause__ is None


def test_parse_reads_required() -> None:
    entries = [
        {"skill": "Python", "coverage": "full", "required": True},
        {"skill": "Kubernetes", "coverage": "none", "required": False},
        {"skill": "Docker", "coverage": "partial"},
    ]

    result = extract(FakePost(json.dumps(entries)))

    assert result == (
        SkillCoverage("Python", Coverage.FULL, True),
        SkillCoverage("Kubernetes", Coverage.NONE, False),
        SkillCoverage("Docker", Coverage.PARTIAL, True),
    )


def test_normalization_keeps_required() -> None:
    entries = [
        {"skill": "  Go ", "coverage": "none", "required": False},
        {"skill": "go", "coverage": "full", "required": True},
    ]

    assert extract(FakePost(json.dumps(entries))) == (
        SkillCoverage("Go", Coverage.NONE, False),
    )


def test_non_boolean_required_invalidates_whole_response() -> None:
    mixed = [
        {"skill": "Python", "coverage": "full", "required": True},
        {"skill": "Docker", "coverage": "full", "required": "false"},
    ]

    with pytest.raises(TechnologyExtractionError) as error:
        extract(FakePost(json.dumps(mixed)))

    assert error.value.__cause__ is None


def test_prompt_asks_for_required_and_optional_markers() -> None:
    post = FakePost(json.dumps(judged("Python")))

    extractor_with(post).extract(TITLE, DESCRIPTION, STACK)

    system = json.loads(post.calls[0][2])["messages"][0]["content"]
    assert '"required"' in system
    for marker in ("se valorará", "deseable", "plus"):
        assert marker in system
