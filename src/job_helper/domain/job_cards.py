"""Tarjetas de resultados de búsqueda de LinkedIn."""

import re

from .job_offer import JobOffer
from .modality import Modality, find_modality
from .visible_text import VisibleElement, VisibleLine, VisibleText, visible_text

_JOB_LINK = re.compile(r"/jobs/view/([^/?#]*)")
_CANONICAL_URL = "https://www.linkedin.com/jobs/view/{linkedin_id}"
_CARD_KEY = re.compile(r"job-card-component-ref-([0-9]+)")
_DISMISS_LABEL = re.compile(r"Descartar\b[^«]*«(.+)»", re.IGNORECASE)
_PARENTHESIS = re.compile(r"(.*\S)\s*\(([^()]*)\)")


def _link_id(element: VisibleElement) -> str | None:
    if element.tag != "a":
        return None
    match = _JOB_LINK.search(element.attributes.get("href", ""))
    if match is None:
        return None
    return match.group(1).strip() or None


def _is_inside_any(element: VisibleElement, anchors: list[VisibleElement]) -> bool:
    return any(element.is_within(anchor) for anchor in anchors)


def _component_cards(text: VisibleText) -> dict[str, VisibleElement]:
    """Devuelve el elemento más externo de cada tarjeta `componentkey`."""
    cards: dict[str, VisibleElement] = {}
    for element in text.elements:
        found = _CARD_KEY.fullmatch(element.attributes.get("componentkey", ""))
        if found is not None:
            # En orden de documento, el elemento externo llega antes.
            cards.setdefault(found.group(1), element)
    return cards


def _dismiss_title(text: VisibleText, card: VisibleElement) -> str:
    for element in text.elements:
        if element.tag != "button" or not element.is_within(card):
            continue
        label = " ".join(element.attributes.get("aria-label", "").split())
        found = _DISMISS_LABEL.fullmatch(label)
        if found is not None:
            return found.group(1).strip()
    return ""


def _split_modality(location: str | None) -> tuple[str | None, Modality]:
    """Separa la modalidad entre paréntesis del final de la ubicación."""
    if location is not None:
        found = _PARENTHESIS.fullmatch(location)
        if found is not None:
            modality = find_modality(found.group(2))
            if modality is not None:
                return found.group(1), modality
    return location, Modality.UNKNOWN


def _component_offer(
    text: VisibleText, linkedin_id: str, card: VisibleElement
) -> JobOffer | None:
    lines = [
        line
        for line in text.lines
        if line.element.is_within(card) and any(c.isalnum() for c in line.text)
    ]
    title = _dismiss_title(text, card) or (lines[0].text if lines else "")
    if not title:
        return None
    company, location = _company_and_location(
        title, [line for line in lines if line.text != title]
    )
    location, modality = _split_modality(location)
    return JobOffer(
        linkedin_id=linkedin_id,
        title=title,
        company=company,
        modality=modality,
        url=_CANONICAL_URL.format(linkedin_id=linkedin_id),
        location=location,
    )


def extract_cards(html: str) -> tuple[JobOffer, ...]:
    """Extrae las ofertas mínimas de las tarjetas de una página de resultados.

    No usa clases CSS. Si hay elementos con `componentkey`
    `job-card-component-ref-<id>`, las tarjetas son solo esas, una por ID. El
    título sale del `aria-label` del botón de descartar o, sin él, de la
    primera línea visible; sin título, la tarjeta se omite. Empresa y
    ubicación son las líneas siguientes distintas del título, y una modalidad
    final entre paréntesis pasa de la ubicación a `modality`.

    Sin esos elementos, cada enlace `/jobs/view/<id>` es una tarjeta; la
    tarjeta es el elemento más interno que contiene el enlace y texto fuera
    de él, sin cruzar a una tarjeta de otro ID. `title` es la primera línea
    dentro del enlace, `company` la primera línea fuera del enlace distinta
    del título y `location` la siguiente, o `None`. Sin empresa, `company`
    queda vacía. Salen en el orden del documento, sin ID repetidos (gana la
    primera) y con la modalidad `unknown`.
    """
    text = visible_text(html)
    components = _component_cards(text)
    if components:
        found = (_component_offer(text, key, el) for key, el in components.items())
        return tuple(offer for offer in found if offer is not None)
    anchors = [(el, _link_id(el)) for el in text.elements]
    links = [(el, link_id) for el, link_id in anchors if link_id is not None]

    def contains_other_id(container: VisibleElement, link_id: str) -> bool:
        return any(
            other_id != link_id and other.is_within(container)
            for other, other_id in links
        )

    offers: dict[str, JobOffer] = {}
    for anchor, link_id in links:
        if link_id in offers:
            continue
        same_id = [el for el, other_id in links if other_id == link_id]
        card: VisibleElement | None = None
        container = anchor.parent
        while container is not None and not contains_other_id(container, link_id):
            card = container
            if any(
                line.element.is_within(container)
                and not _is_inside_any(line.element, same_id)
                for line in text.lines
            ):
                break
            container = container.parent
        if card is None:
            card = anchor
        card_anchors = [el for el in same_id if el.is_within(card)]
        card_lines = [line for line in text.lines if line.element.is_within(card)]
        inside = [
            line for line in card_lines if _is_inside_any(line.element, card_anchors)
        ]
        outside = [
            line
            for line in card_lines
            if not _is_inside_any(line.element, card_anchors)
        ]
        title = inside[0].text if inside else ""
        company, location = _company_and_location(title, outside)
        offers[link_id] = JobOffer(
            linkedin_id=link_id,
            title=title,
            company=company,
            modality=Modality.UNKNOWN,
            url=_CANONICAL_URL.format(linkedin_id=link_id),
            location=location,
        )
    return tuple(offers.values())


def _company_and_location(
    title: str, outside: list[VisibleLine]
) -> tuple[str, str | None]:
    for index, line in enumerate(outside):
        if line.text != title:
            following = outside[index + 1 :]
            return line.text, following[0].text if following else None
    return "", None
