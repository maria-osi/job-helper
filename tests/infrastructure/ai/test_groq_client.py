"""GroqClient con `post` y `sleep` falsos, y su envío real contra loopback."""

import json
import urllib.error
from collections.abc import Callable
from email.message import Message
from typing import Any

import pytest

from job_helper.infrastructure.ai import groq_client
from job_helper.infrastructure.ai.groq_client import (
    DEFAULT_RETRY_SECONDS,
    MAX_RETRIES,
    MAX_RETRY_SECONDS,
    GroqClient,
    GroqRequestError,
)
from job_helper.infrastructure.ai.settings import AiSettings

KEY = "gsk-clave-secreta-999"
SYSTEM = "sistema-privado"
USER = "pregunta-privada"
ANSWER = "respuesta-privada"
SETTINGS = AiSettings(api_key=KEY, chat_model="modelo-x")


def envelope(content: object) -> bytes:
    return json.dumps({"choices": [{"message": {"content": content}}]}).encode()


def http_error(code: int, retry_after: str | None = None) -> urllib.error.HTTPError:
    headers = Message()
    if retry_after is not None:
        headers["retry-after"] = retry_after
    return urllib.error.HTTPError(f"https://x/{KEY}", code, ANSWER, headers, None)


class FakePost:
    """Devuelve o lanza cada resultado en orden; el último se repite."""

    def __init__(self, *outcomes: object) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[tuple[str, dict[str, str], bytes]] = []

    def __call__(self, url: str, headers: dict[str, str], body: bytes) -> bytes:
        self.calls.append((url, headers, body))
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, BaseException):
            raise outcome
        assert isinstance(outcome, bytes)
        return outcome


def make(*outcomes: object) -> tuple[GroqClient, FakePost, list[float]]:
    post = FakePost(*outcomes)
    waits: list[float] = []
    return GroqClient(SETTINGS, waits.append, post=post), post, waits


def assert_safe(error: BaseException) -> None:
    text = f"{error} {error!r} {error.args}"
    for secret in (KEY, SYSTEM, USER, ANSWER):
        assert secret not in text
    assert error.__cause__ is None
    assert error.__context__ is None or error.__suppress_context__


def test_request_goes_to_groq_with_key_model_and_user_agent() -> None:
    client, post, waits = make(envelope(ANSWER))

    assert client.complete(SYSTEM, USER) == ANSWER

    url, headers, body = post.calls[0]
    assert url == "https://api.groq.com/openai/v1/chat/completions"
    assert headers["Authorization"] == f"Bearer {KEY}"
    assert headers["User-Agent"]
    assert "urllib" not in headers["User-Agent"].lower()
    payload = json.loads(body)
    assert payload["model"] == "modelo-x"
    assert payload["messages"] == [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": USER},
    ]
    assert "response_format" not in payload
    assert "max_completion_tokens" not in payload
    assert KEY not in body.decode()
    assert waits == []


def test_json_object_and_max_tokens_are_sent_when_asked() -> None:
    client, post, _ = make(envelope("{}"))

    client.complete(SYSTEM, USER, json_object=True, max_tokens=123)

    payload = json.loads(post.calls[0][2])
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["max_completion_tokens"] == 123


def test_waits_retry_after_on_429() -> None:
    client, post, waits = make(http_error(429, "7"), envelope(ANSWER))

    assert client.complete(SYSTEM, USER) == ANSWER
    assert waits == [7.0]
    assert len(post.calls) == 2
    assert post.calls[0] == post.calls[1]


@pytest.mark.parametrize(
    ("retry_after", "expected"),
    [
        (None, DEFAULT_RETRY_SECONDS),
        ("pronto", DEFAULT_RETRY_SECONDS),
        ("Wed, 21 Oct 2026 07:28:00 GMT", DEFAULT_RETRY_SECONDS),
        ("nan", DEFAULT_RETRY_SECONDS),
        ("-5", DEFAULT_RETRY_SECONDS),
        ("999999", MAX_RETRY_SECONDS),
        ("inf", MAX_RETRY_SECONDS),
        ("2.5", 2.5),
    ],
)
def test_retry_wait_is_defaulted_and_bounded(
    retry_after: str | None, expected: float
) -> None:
    client, _, waits = make(http_error(429, retry_after), envelope(ANSWER))

    client.complete(SYSTEM, USER)

    assert waits == [expected]


def test_exhausted_retries_raise_safe_error() -> None:
    client, post, waits = make(http_error(429, "1"))

    with pytest.raises(GroqRequestError) as info:
        client.complete(SYSTEM, USER)

    assert len(post.calls) == MAX_RETRIES + 1
    assert waits == [1.0] * MAX_RETRIES
    assert_safe(info.value)


@pytest.mark.parametrize(
    "error",
    [
        http_error(401),
        http_error(403),
        http_error(500, "1"),
        urllib.error.URLError(f"sin red {KEY}"),
        TimeoutError(f"tiempo agotado {USER}"),
        OSError(f"{KEY} {ANSWER}"),
    ],
)
def test_other_failures_are_not_retried(error: Exception) -> None:
    client, post, waits = make(error)

    with pytest.raises(GroqRequestError) as info:
        client.complete(SYSTEM, USER)

    assert len(post.calls) == 1
    assert waits == []
    assert_safe(info.value)


@pytest.mark.parametrize(
    "raw",
    [
        f"no es json {ANSWER}".encode(),
        b"[]",
        b"{}",
        b'{"choices": []}',
        b'{"choices": [{"message": {}}]}',
        envelope(None),
        envelope({"texto": ANSWER}),
    ],
)
def test_unexpected_response_shape_raises_safe_error(raw: bytes) -> None:
    client, _, _ = make(raw)

    with pytest.raises(GroqRequestError) as info:
        client.complete(SYSTEM, USER)

    assert_safe(info.value)


def use_loopback(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    """Apunta el cliente a un servidor falso, sin proxies del sistema."""
    monkeypatch.setattr(groq_client, "GROQ_API_URL", url)
    monkeypatch.setenv("no_proxy", "*")


def test_real_post_sends_headers_and_honours_retry_after(
    monkeypatch: pytest.MonkeyPatch, loopback: Callable
) -> None:
    replies: list[tuple[int, dict[str, str], bytes]] = [
        (429, {"retry-after": "3"}, b"{}"),
        (200, {}, envelope(ANSWER)),
    ]
    server = loopback(lambda method, path: replies.pop(0))
    use_loopback(monkeypatch, server.url)
    waits: list[float] = []

    assert GroqClient(SETTINGS, waits.append).complete(SYSTEM, USER) == ANSWER

    assert waits == [3.0]
    request = server.received[-1]
    assert request.method == "POST"
    assert request.path == "/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    assert request.headers["User-Agent"] == groq_client.USER_AGENT


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_redirect_is_a_failure_and_key_does_not_follow_it(
    monkeypatch: pytest.MonkeyPatch, loopback: Callable, status: int
) -> None:
    elsewhere = loopback(lambda method, path: (200, {}, envelope(ANSWER)))
    location: dict[str, Any] = {"Location": f"{elsewhere.url}/robo"}
    server = loopback(lambda method, path: (status, location, b""))
    use_loopback(monkeypatch, server.url)
    waits: list[float] = []

    with pytest.raises(GroqRequestError) as info:
        GroqClient(SETTINGS, waits.append).complete(SYSTEM, USER)

    assert len(server.received) == 1
    assert elsewhere.received == []
    assert waits == []
    assert_safe(info.value)


def test_success_status_other_than_200_is_a_failure(
    monkeypatch: pytest.MonkeyPatch, loopback: Callable
) -> None:
    server = loopback(lambda method, path: (201, {}, envelope(ANSWER)))
    use_loopback(monkeypatch, server.url)

    with pytest.raises(GroqRequestError):
        GroqClient(SETTINGS, lambda _: None).complete(SYSTEM, USER)
