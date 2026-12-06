"""Construcción de las URLs de búsqueda de LinkedIn a partir de los criterios."""

from dataclasses import dataclass
from urllib.parse import quote, urlencode

from .criteria import Criteria, Search
from .modality import Modality

BASE_URL = "https://www.linkedin.com/jobs/search/"
"""Base de toda URL de búsqueda."""

KEYWORD_SEPARATOR = " OR "
"""Une roles y localizaciones en un solo parámetro."""

POSTED_PREFIX = "f_TPR="
"""Prefijo que puede traer `posted_within` y que no forma parte del valor."""

MODALITY_CODES: dict[Modality, str] = {
    Modality.ONSITE: "1",
    Modality.REMOTE: "2",
    Modality.HYBRID: "3",
}
"""Código `f_WT` de cada modalidad; `unknown` no aporta código."""


def _modality_codes(modalities: tuple[Modality, ...]) -> str:
    """Devuelve los códigos de las modalidades, unidos con coma."""
    codes = (MODALITY_CODES[m] for m in modalities if m in MODALITY_CODES)
    return ",".join(codes)


@dataclass(frozen=True, slots=True)
class SearchTarget:
    """Destino de una búsqueda: la URL de apertura y el texto que se escribe."""

    url: str
    keywords: str


def _keywords(search: Search) -> str:
    """Une los roles de la búsqueda con el separador."""
    return KEYWORD_SEPARATOR.join(search.roles)


def _search_url(search: Search, *, with_keywords: bool = True) -> str:
    """Construye la URL de una búsqueda, sin parámetros vacíos."""
    posted = search.posted_within.strip().removeprefix(POSTED_PREFIX).strip()
    params = {
        "keywords": _keywords(search) if with_keywords else "",
        "location": KEYWORD_SEPARATOR.join(search.locations),
        "f_TPR": posted,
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

    La URL conserva ubicación y filtros pero no lleva `keywords`: ese texto se
    escribe en el cuadro de búsqueda.
    """
    targets = dict.fromkeys(
        SearchTarget(
            url=_search_url(search, with_keywords=False),
            keywords=_keywords(search),
        )
        for search in criteria.searches
    )
    return tuple(targets)
