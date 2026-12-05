"""Extracción de tecnologías de una oferta con la API de IA configurada.

Envía solo el título y la descripción. Todo fallo sale como
`TechnologyExtractionError` con un mensaje fijo y sin causa encadenada.
"""

import json
import re
import unicodedata
import urllib.request
from collections.abc import Callable

from job_helper.application.technology_extractor import (
    TechnologyExtractionError,
    TechnologyExtractor,
)
from job_helper.infrastructure.ai.settings import AiSettings

MAX_TECHNOLOGIES = 30
_TIMEOUT_SECONDS = 60
_ERROR = "No se pudieron extraer las tecnologías de las ofertas."
_SYSTEM_PROMPT = (
    "Lees una oferta de empleo. Devuelve solo un array JSON de textos con las "
    "tecnologías y habilidades que la oferta exige, sin explicaciones."
)

_FENCE = re.compile(r"^```[^\n`]*\n(.*?)\n?```$", re.DOTALL)

Post = Callable[[str, dict[str, str], bytes], bytes]


def _post(url: str, headers: dict[str, str], body: bytes) -> bytes:
    request = urllib.request.Request(  # noqa: S310
        url, data=body, headers=headers, method="POST"
    )
    with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:  # noqa: S310
        return response.read()


def _key(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def normalize_technologies(items: list[str]) -> tuple[str, ...]:
    """Recorta, descarta vacías y repetidas (sin mayúsculas ni tildes) y topa a 30."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        text = item.strip()
        key = _key(text)
        if not text or key in seen:
            continue
        seen.add(key)
        result.append(text)
        if len(result) == MAX_TECHNOLOGIES:
            break
    return tuple(result)


def _parse(content: str) -> tuple[str, ...]:
    text = content.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1).strip()
    data = json.loads(text)
    if not isinstance(data, list) or not all(isinstance(i, str) for i in data):
        raise ValueError
    return normalize_technologies(data)


class AiTechnologyExtractor(TechnologyExtractor):
    def __init__(self, settings: AiSettings, post: Post = _post) -> None:
        self._settings = settings
        self._post = post

    def extract(self, title: str, description: str | None) -> tuple[str, ...]:
        payload = {
            "model": self._settings.chat_model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Título: {title}\n\nDescripción:\n{description or ''}",
                },
            ],
        }
        url = f"{self._settings.api_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._settings.api_key}",
        }
        try:
            raw = self._post(url, headers, json.dumps(payload).encode("utf-8"))
            content = json.loads(raw)["choices"][0]["message"]["content"]
            return _parse(content)
        except Exception:
            raise TechnologyExtractionError(_ERROR) from None
