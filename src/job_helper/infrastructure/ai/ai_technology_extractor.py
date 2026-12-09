"""Extracción de tecnologías de una oferta con la API de Groq.

Envía el título, la descripción y el texto del stack del perfil. Todo fallo sale como
`TechnologyExtractionError` con un mensaje fijo y sin causa encadenada.
"""

import json
import re
import unicodedata

from job_helper.application.technology_extractor import (
    TechnologyExtractionError,
    TechnologyExtractor,
)
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.infrastructure.ai.groq_client import GroqClient

MAX_TECHNOLOGIES = 30
_ERROR = "No se pudieron extraer las tecnologías de las ofertas."
_SYSTEM_PROMPT = (
    "Lees una oferta de empleo y el stack de una persona. Devuelve solo un array "
    "JSON de objetos con las tecnologías y habilidades que la oferta exige: "
    '{"skill": texto, "coverage": "full" | "partial" | "none", "required": '
    'true | false}. "full" si el stack la cubre del todo, "partial" si en '
    'parte y "none" si nada. "required" es false si la oferta la marca como '
    '"se valorará", "deseable", "plus" o equivalente, y true en el resto. Sin '
    "explicaciones."
)

_FENCE = re.compile(r"^```[^\n`]*\n(.*?)\n?```$", re.DOTALL)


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
        result.append(SkillCoverage(text, item.coverage, item.required))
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
        required = entry.get("required", True)
        if not isinstance(required, bool):
            raise ValueError
        items.append(SkillCoverage(skill, Coverage(coverage), required))
    return normalize_skills(items)


class AiTechnologyExtractor(TechnologyExtractor):
    def __init__(self, client: GroqClient) -> None:
        self._client = client

    def extract(
        self, title: str, description: str | None, stack: str
    ) -> tuple[SkillCoverage, ...]:
        user = (
            f"Título: {title}\n\nDescripción:\n{description or ''}\n\nStack:\n{stack}"
        )
        try:
            return _parse(self._client.complete(_SYSTEM_PROMPT, user))
        except Exception:
            raise TechnologyExtractionError(_ERROR) from None
