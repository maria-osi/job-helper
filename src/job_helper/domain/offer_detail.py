"""Datos del detalle de una oferta, extraídos del HTML visible."""

import re
from dataclasses import dataclass

from .job_offer import TrustSignal
from .text_match import normalize
from .visible_text import VisibleElement, visible_text

DESCRIPTION_HEADING = "Descripción"
HIRING_TEAM_HEADING = "Conoce al equipo de contratación"

_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_NUMBER = r"\d[\d.,]*"
_TRUST_PATTERNS: tuple[tuple[TrustSignal, re.Pattern[str]], ...] = (
    (TrustSignal.VERIFIED_PAGE, re.compile(r"(?<!\w)(?:verificada|verified)(?!\w)")),
    (TrustSignal.EMPLOYEE_COUNT, re.compile(rf"(?<!\w){_NUMBER}\s+empleados(?!\w)")),
    (TrustSignal.COMPANY_AGE, re.compile(r"(?<!\w)fundada\s+en\s+\d{4}(?!\d)")),
    (
        TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY,
        re.compile(r"(?<!\w)(?:agencia\s+de\s+seleccion|consultora)(?!\w)"),
    ),
    (TrustSignal.REPOST, re.compile(r"(?<!\w)(?:republicada|reposted)(?!\w)")),
)
_SIZE_RANGE = re.compile(
    rf"(?<!\w)({_NUMBER})\s*[-‐-―]\s*({_NUMBER})\s+empleados(?!\w)"
)
_SIZE_SINGLE = re.compile(rf"(?<!\w)({_NUMBER})\s+empleados(?!\w)")


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferDetail:
    """Campos que el detalle de una oferta aporta; vacíos si no aparecen."""

    description: str | None = None
    hiring_contact: str | None = None
    company_trust_signals: tuple[TrustSignal, ...] = ()
    company_size: tuple[int, int] | None = None


def _heading_of(element: VisibleElement) -> VisibleElement | None:
    current: VisibleElement | None = element
    while current is not None:
        if current.tag in _HEADING_TAGS:
            return current
        current = current.parent
    return None


def _to_int(number: str) -> int:
    return int(re.sub(r"[.,]", "", number))


def _company_size(text: str) -> tuple[int, int] | None:
    found = _SIZE_RANGE.search(text)
    if found:
        return _to_int(found.group(1)), _to_int(found.group(2))
    found = _SIZE_SINGLE.search(text)
    if found:
        size = _to_int(found.group(1))
        return size, size
    return None


def extract_offer_detail(html: str) -> OfferDetail:
    """Extrae descripción, contacto, señales de confianza y tamaño del detalle.

    Un encabezado es un `h1` a `h6` visible. La descripción empieza en el
    encabezado «Descripción» y el contacto en «Conoce al equipo de
    contratación»; cada sección acaba en el siguiente encabezado. Los
    encabezados se reconocen por su texto, sin mayúsculas ni tildes. Las
    líneas visibles no vacías de la sección, recortadas, se unen con salto de
    línea (descripción) o con «, » (contacto); sin encabezado o sin líneas, el
    campo es `None`. Señales y tamaño salen del texto visible fuera de esas dos
    secciones.
    """
    targets = {
        normalize(DESCRIPTION_HEADING): "description",
        normalize(HIRING_TEAM_HEADING): "contact",
    }
    heading_lines: dict[VisibleElement, list[str]] = {}
    sections: dict[str, list[str]] = {}
    outside: list[str] = []
    current_heading: VisibleElement | None = None
    current_section: str | None = None
    for line in visible_text(html).lines:
        heading = _heading_of(line.element)
        if heading is not None:
            if heading is not current_heading:
                current_heading = heading
                current_section = None
            heading_lines.setdefault(heading, []).append(line.text)
            key = targets.get(normalize(" ".join(heading_lines[heading])).strip())
            if key is not None and key not in sections:
                sections[key] = []
                current_section = key
            elif key is None:
                current_section = None
            continue
        current_heading = None
        text = line.text.strip()
        if current_section is not None:
            if text:
                sections[current_section].append(text)
        else:
            outside.append(text)
    outside_text = normalize("\n".join(outside))
    signals = tuple(
        signal for signal, pattern in _TRUST_PATTERNS if pattern.search(outside_text)
    )
    return OfferDetail(
        description="\n".join(sections["description"])
        if sections.get("description")
        else None,
        hiring_contact=", ".join(sections["contact"])
        if sections.get("contact")
        else None,
        company_trust_signals=signals,
        company_size=_company_size(outside_text),
    )
