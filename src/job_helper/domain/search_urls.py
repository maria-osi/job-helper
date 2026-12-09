"""Construcción de las URLs de búsqueda de LinkedIn a partir de los criterios."""

import re
from dataclasses import dataclass
from urllib.parse import quote, urlencode

from .criteria import Criteria, Search
from .modality import MODALITY_TEXTS, Modality

BASE_URL = "https://www.linkedin.com/jobs/search/"
"""Base de toda URL de búsqueda."""

KEYWORD_SEPARATOR = " OR "
"""Une roles y localizaciones en un solo parámetro de la URL."""

POSTED_PREFIX = "f_TPR="
"""Prefijo que puede traer `posted_within` y que no forma parte del valor."""

MODALITY_CODES: dict[Modality, str] = {
    Modality.ONSITE: "1",
    Modality.REMOTE: "2",
    Modality.HYBRID: "3",
}
"""Código `f_WT` de cada modalidad; `unknown` no aporta código."""

_POSTED_SECONDS = re.compile(r"r([0-9]+)")
_HOUR = 3600
_DAY = 86400


def _modality_codes(modalities: tuple[Modality, ...]) -> str:
    """Devuelve los códigos de las modalidades, unidos con coma."""
    codes = (MODALITY_CODES[m] for m in modalities if m in MODALITY_CODES)
    return ",".join(codes)


@dataclass(frozen=True, slots=True)
class SearchTarget:
    """Destino de una búsqueda: la URL de apertura y el texto que se escribe."""

    url: str
    keywords: str


def _posted_value(search: Search) -> str:
    """Devuelve `posted_within` sin espacios ni prefijo."""
    return search.posted_within.strip().removeprefix(POSTED_PREFIX).strip()


def _alternatives(values: list[str]) -> str:
    """Enumera los valores como alternativas: «a, b o c»."""
    if len(values) < 2:
        return "".join(values)
    return f"{', '.join(values[:-1])} o {values[-1]}"


def _age_text(search: Search) -> str:
    """Expresa la antigüedad en horas o días; vacío si no es `r<segundos>`."""
    found = _POSTED_SECONDS.fullmatch(_posted_value(search))
    if found is None:
        return ""
    seconds = int(found.group(1))
    if seconds <= 0:
        return ""
    if seconds > _DAY and seconds % _DAY == 0:
        return f"publicado en los últimos {seconds // _DAY} días"
    hours = -(-seconds // _HOUR)
    if hours == 1:
        return "publicado en la última hora"
    return f"publicado en las últimas {hours} horas"


def _phrase(search: Search) -> str:
    """Redacta la búsqueda en lenguaje natural; vacía si nada aporta texto."""
    roles = _alternatives([role.strip() for role in search.roles if role.strip()])
    places = _alternatives(
        [place.strip() for place in search.locations if place.strip()]
    )
    modalities = _alternatives(
        [MODALITY_TEXTS[m][0] for m in search.modalities if m in MODALITY_TEXTS]
    )
    age = _age_text(search)
    if not (roles or places or modalities or age):
        return ""
    head = "Empleo"
    if roles:
        head += f" de {roles}"
    if places:
        head += f" en {places}"
    return ", ".join(part for part in (head, modalities, age) if part)


def _search_url(search: Search, *, with_keywords: bool = True) -> str:
    """Construye la URL de una búsqueda, sin parámetros vacíos."""
    params = {
        "keywords": KEYWORD_SEPARATOR.join(search.roles) if with_keywords else "",
        "location": KEYWORD_SEPARATOR.join(search.locations),
        "f_TPR": _posted_value(search),
        "f_WT": _modality_codes(search.modalities),
    }
    present = {name: value for name, value in params.items() if value}
    if not present:
        return BASE_URL
    return f"{BASE_URL}?{urlencode(present, quote_via=quote)}"


def build_search_urls(criteria: Criteria) -> tuple[str, ...]:
    """Devuelve una URL por cada búsqueda, en orden y sin duplicados.

    Cada URL lleva las palabras en `keywords`. `LinkedInOfferSource` no la usa:
    abre la de `build_search_targets` y escribe las palabras en la página. Los
    idiomas aceptados no generan parámetro.
    """
    urls = dict.fromkeys(_search_url(search) for search in criteria.searches)
    return tuple(urls)


def build_search_targets(criteria: Criteria) -> tuple[SearchTarget, ...]:
    """Devuelve un destino por búsqueda, en orden y sin duplicados.

    La URL conserva ubicación y filtros pero no lleva `keywords`. El texto que
    se escribe en el cuadro de búsqueda es una frase en español con roles,
    ubicaciones, modalidades y antigüedad; vacío si ninguno aporta.
    """
    targets = dict.fromkeys(
        SearchTarget(
            url=_search_url(search, with_keywords=False),
            keywords=_phrase(search),
        )
        for search in criteria.searches
    )
    return tuple(targets)
