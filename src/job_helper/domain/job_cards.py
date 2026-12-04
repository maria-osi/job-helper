"""Tarjetas de resultados de búsqueda de LinkedIn."""

import re

from .job_offer import JobOffer
from .modality import Modality
from .visible_text import VisibleElement, VisibleLine, visible_text

_JOB_LINK = re.compile(r"/jobs/view/([^/?#]*)")
_CANONICAL_URL = "https://www.linkedin.com/jobs/view/{linkedin_id}"


def _link_id(element: VisibleElement) -> str | None:
    if element.tag != "a":
        return None
    match = _JOB_LINK.search(element.attributes.get("href", ""))
    if match is None:
        return None
    return match.group(1).strip() or None


def _is_inside_any(element: VisibleElement, anchors: list[VisibleElement]) -> bool:
    return any(element.is_within(anchor) for anchor in anchors)


def extract_cards(html: str) -> tuple[JobOffer, ...]:
    """Extrae las ofertas mínimas de las tarjetas de una página de resultados.

    No usa clases CSS. Cada enlace `/jobs/view/<id>` es una tarjeta; la
    tarjeta es el elemento más interno que contiene el enlace y texto fuera
    de él, sin cruzar a una tarjeta de otro ID. `title` es la primera línea
    dentro del enlace, `company` la primera línea fuera del enlace distinta
    del título y `location` la siguiente, o `None`. Sin empresa, `company`
    queda vacía. Salen en el orden del documento, sin ID repetidos (gana la
    primera) y con la modalidad `unknown`.
    """
    text = visible_text(html)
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
