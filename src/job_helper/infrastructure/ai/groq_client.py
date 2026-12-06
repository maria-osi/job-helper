"""Cliente de la API de chat de Groq, compatible con OpenAI, con `urllib`.

La URL es fija y no se lee del entorno. Solo se reintenta ante un 429, con la
espera de `retry-after`. Todo fallo sube como `GroqRequestError` con un mensaje
fijo y sin causa encadenada, para que ninguna traza muestre la clave, la
petición ni la respuesta.
"""

import json
import math
import urllib.error
import urllib.request
from collections.abc import Callable

from job_helper.infrastructure.ai.settings import AiSettings

GROQ_API_URL = "https://api.groq.com/openai/v1"
USER_AGENT = "job-helper/0.1"
REQUEST_TIMEOUT_SECONDS = 60
MAX_RETRIES = 5
DEFAULT_RETRY_SECONDS = 10.0
MAX_RETRY_SECONDS = 60.0
_TOO_MANY_REQUESTS = 429
_ERROR = "La petición a Groq falló."

Post = Callable[[str, dict[str, str], bytes], bytes]


class GroqRequestError(Exception):
    """Fallo de la petición o respuesta sin la forma esperada."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Una redirección es un fallo: la clave no sale hacia otro destino."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _post(url: str, headers: dict[str, str], body: bytes) -> bytes:
    request = urllib.request.Request(  # noqa: S310
        url, data=body, headers=headers, method="POST"
    )
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        if response.status != 200:
            raise GroqRequestError(_ERROR)
        return response.read()


def _retry_seconds(error: urllib.error.HTTPError) -> float:
    try:
        seconds = float(error.headers.get("retry-after"))
    except (AttributeError, TypeError, ValueError):
        return DEFAULT_RETRY_SECONDS
    if math.isnan(seconds) or seconds < 0:
        return DEFAULT_RETRY_SECONDS
    return min(seconds, MAX_RETRY_SECONDS)


class GroqClient:
    def __init__(
        self,
        settings: AiSettings,
        sleep: Callable[[float], None],
        post: Post = _post,
    ) -> None:
        self._settings = settings
        self._sleep = sleep
        self._post = post

    def complete(
        self,
        system: str,
        user: str,
        *,
        json_object: bool = False,
        max_tokens: int | None = None,
    ) -> str:
        """Devuelve el texto de la respuesta; su forma la valida quien llama."""
        payload: dict[str, object] = {
            "model": self._settings.chat_model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_object:
            payload["response_format"] = {"type": "json_object"}
        if max_tokens is not None:
            payload["max_completion_tokens"] = max_tokens
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._settings.api_key}",
            # Groq responde 403 al `User-Agent` por defecto de `urllib`.
            "User-Agent": USER_AGENT,
        }
        try:
            raw = self._send(headers, json.dumps(payload).encode("utf-8"))
            content = json.loads(raw)["choices"][0]["message"]["content"]
        except Exception:
            raise GroqRequestError(_ERROR) from None
        if not isinstance(content, str):
            raise GroqRequestError(_ERROR)
        return content

    def _send(self, headers: dict[str, str], body: bytes) -> bytes:
        url = f"{GROQ_API_URL}/chat/completions"
        retries = 0
        while True:
            try:
                return self._post(url, headers, body)
            except urllib.error.HTTPError as error:
                if error.code != _TOO_MANY_REQUESTS or retries == MAX_RETRIES:
                    raise
                self._sleep(_retry_seconds(error))
                retries += 1
