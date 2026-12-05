"""Extracción de tecnologías de una oferta con la API de IA configurada.

Envía el título, la descripción y el texto del stack del perfil. Todo fallo sale como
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
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.infrastructure.ai.settings import AiSettings

MAX_TECHNOLOGIES = 30
_TIMEOUT_SECONDS = 60
_ERROR = "No se pudieron extraer las tecnologías de las ofertas."
_SYSTEM_PROMPT = (
    "Lees una oferta de empleo y el stack de una persona. Devuelve solo un array "
    "JSON de objetos con las tecnologías y habilidades que la oferta exige: "
    '{"skill": texto, "coverage": "full" | "partial" | "none"}. "full" si el '
    'stack la cubre del todo, "partial" si en parte y "none" si nada. Sin '
    "explicaciones."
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


def normalize_skills(items: list[SkillCoverage]) -> tuple[SkillCoverage, ...]:
    """Recorta, descarta vacías y repetidas (sin mayúsculas ni tildes) y topa a 30."""
    seen: set[str] = set()
    result: list[SkillCoverage] = []
    for item in items:
        text = item.skill.strip()
        key = _key(text)
        if not text or key in seen:
            continue
        seen.add(key)
        result.append(SkillCoverage(text, item.coverage))
        if len(result) == MAX_TECHNOLOGIES:
            break
    return tuple(result)


def _parse(content: str) -> tuple[SkillCoverage, ...]:
    text = content.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1).strip()
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError
    items: list[SkillCoverage] = []
    for entry in data:
        if not isinstance(entry, dict):
            raise ValueError
        skill = entry.get("skill")
        coverage = entry.get("coverage")
        if not isinstance(skill, str) or not isinstance(coverage, str):
            raise ValueError
        items.append(SkillCoverage(skill, Coverage(coverage)))
    return normalize_skills(items)


class AiTechnologyExtractor(TechnologyExtractor):
    def __init__(self, settings: AiSettings, post: Post = _post) -> None:
        self._settings = settings
        self._post = post

    def extract(
        self, title: str, description: str | None, stack: str
    ) -> tuple[SkillCoverage, ...]:
        payload = {
            "model": self._settings.chat_model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Título: {title}\n\nDescripción:\n{description or ''}"
                        f"\n\nStack:\n{stack}"
                    ),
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
