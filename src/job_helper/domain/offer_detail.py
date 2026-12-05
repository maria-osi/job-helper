"""Datos del detalle de una oferta, extraídos del HTML visible."""

import re
from dataclasses import dataclass

from .job_offer import TrustSignal
from .modality import Modality
from .text_match import normalize
from .visible_text import VisibleElement, visible_text

DESCRIPTION_HEADINGS = (
    "Acerca del empleo",
    "About the job",
    "Descripción",
    "Description",
)
HIRING_TEAM_HEADINGS = ("Conoce al equipo de contratación", "Meet the hiring team")

_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_BOUNDARY_TAGS = frozenset({"footer", "nav", "aside"})
_NUMBER = r"\d[\d.,]*"
_TRUST_PATTERNS: tuple[tuple[TrustSignal, re.Pattern[str]], ...] = (
    (TrustSignal.VERIFIED_PAGE, re.compile(r"(?<!\w)(?:verificada|verified)(?!\w)")),
    (TrustSignal.EMPLOYEE_COUNT, re.compile(rf"(?<!\w){_NUMBER}\+?\s+empleados(?!\w)")),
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
_MODALITY_TEXTS = {
    "en remoto": Modality.REMOTE,
    "remoto": Modality.REMOTE,
    "remote": Modality.REMOTE,
    "hibrido": Modality.HYBRID,
    "hybrid": Modality.HYBRID,
    "presencial": Modality.ONSITE,
    "on-site": Modality.ONSITE,
    "onsite": Modality.ONSITE,
}
_APPLICANTS = re.compile(
    rf"^(?:{_NUMBER}\s+(?:solicitudes|applicants)"
    rf"|mas\s+de\s+{_NUMBER}\s+personas\s+han\s+hecho\s+clic\s+en\b.*solicitar\b.*"
    rf"|over\s+{_NUMBER}\s+people\s+clicked\s+apply)$"
)
_SIZE_SINGLE = re.compile(rf"(?<!\w)({_NUMBER})\+?\s+empleados(?!\w)")


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferDetail:
    """Campos que el detalle de una oferta aporta; vacíos si no aparecen."""

    description: str | None = None
    hiring_contact: str | None = None
    company_trust_signals: tuple[TrustSignal, ...] = ()
    company_size: tuple[int, int] | None = None
    modality: Modality | None = None
    location: str | None = None


def _heading_of(element: VisibleElement) -> VisibleElement | None:
    current: VisibleElement | None = element
    while current is not None:
        if current.tag in _HEADING_TAGS:
            return current
        current = current.parent
    return None


def _in_boundary(element: VisibleElement) -> bool:
    current: VisibleElement | None = element
    while current is not None:
        if current.tag in _BOUNDARY_TAGS:
            return True
        current = current.parent
    return False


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


def _modality(outside: list[str]) -> Modality | None:
    for line in outside:
        found = _MODALITY_TEXTS.get(normalize(line).strip())
        if found is not None:
            return found
    return None


def _location(outside: list[str]) -> str | None:
    previous: str | None = None
    for line in outside:
        if not line:
            continue
        if _APPLICANTS.match(normalize(line).strip()):
            return previous
        if not any(char.isalnum() for char in line):
            return previous
        previous = line
    return None


def extract_offer_detail(html: str) -> OfferDetail:
    """Extrae descripción, contacto, señales de confianza y tamaño del detalle.

    Un encabezado es un `h1` a `h6` visible. La descripción empieza en el
    encabezado «Acerca del empleo», «About the job», «Descripción» o
    «Description», y el contacto en «Conoce al equipo de contratación» o
    «Meet the hiring team»; cada sección acaba en el siguiente encabezado o en
    la primera línea visible dentro de un `footer`, `nav` o `aside`, y otros
    encabezados (como la promoción de Premium) no abren sección. Los
    encabezados se reconocen por su texto, sin mayúsculas ni tildes. Las
    líneas visibles no vacías de la sección, recortadas, se unen con salto de
    línea (descripción) o con «, » (contacto); sin encabezado o sin líneas, el
    campo es `None`. Señales y tamaño salen del texto visible fuera de esas dos
    secciones. La modalidad es la primera línea fuera de ellas cuyo texto es
    exactamente una modalidad conocida; la ubicación, entre las líneas
    anteriores a la primera de solicitudes, la línea inmediatamente anterior
    al primer separador (línea sin letras ni cifras, como «·») o, sin
    separador, la última con alguna letra o cifra. Solo usa texto
    y etiquetas, nunca clases ni atributos; sin coincidencia, `None`.
    """
    targets = {normalize(heading): "description" for heading in DESCRIPTION_HEADINGS}
    targets |= {normalize(heading): "contact" for heading in HIRING_TEAM_HEADINGS}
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
        if _in_boundary(line.element):
            current_section = None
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
        modality=_modality(outside),
        location=_location(outside),
    )
