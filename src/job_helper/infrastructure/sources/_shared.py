"""Conversión común de respuestas públicas a ofertas del dominio."""

import re
from html.parser import HTMLParser
from typing import Any

from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality


class OfferSourceResponseError(Exception):
    """Respuesta externa no válida, sin copiar contenido al mensaje."""

    def __init__(self, source: str) -> None:
        super().__init__(f"La respuesta de {source} no es válida.")
        self.source = source


def as_dict(value: object, source: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise OfferSourceResponseError(source)
    return value


def as_list(value: object, source: str) -> list[object]:
    if not isinstance(value, list):
        raise OfferSourceResponseError(source)
    return value


def text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def nested_text(value: object, key: str = "value") -> str:
    return text(value.get(key)) if isinstance(value, dict) else ""


def integer(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return int(value)
    candidate = nested_text(value) or text(value)
    digits = re.sub(r"[^0-9]", "", candidate)
    return int(digits) if digits else None


def annual_salary(minimum: object, maximum: object) -> AnnualSalary | None:
    low, high = integer(minimum), integer(maximum)
    if low is None and high is None:
        return None
    return AnnualSalary(minimum=low, maximum=high)


def modality_from_text(*values: object) -> Modality:
    combined = " ".join(text(value).casefold() for value in values)
    if any(term in combined for term in ("remote", "remoto", "teletrabajo")):
        return Modality.REMOTE
    if any(term in combined for term in ("hybrid", "híbrido", "hibrido")):
        return Modality.HYBRID
    if any(term in combined for term in ("on-site", "onsite", "presencial")):
        return Modality.ONSITE
    return Modality.UNKNOWN


class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        value = " ".join(data.split())
        if value:
            self.parts.append(value)


def plain_text(value: object) -> str | None:
    candidate = text(value)
    if not candidate:
        return None
    parser = _TextParser()
    parser.feed(candidate)
    result = "\n".join(parser.parts).strip()
    return result or None
