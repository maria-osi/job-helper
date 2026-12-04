"""Construcción de las URLs de búsqueda de LinkedIn a partir de los criterios."""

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


def _search_url(search: Search) -> str:
    """Construye la URL de una búsqueda, sin parámetros vacíos."""
    posted = search.posted_within.strip().removeprefix(POSTED_PREFIX).strip()
    params = {
        "keywords": KEYWORD_SEPARATOR.join(search.roles),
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

    La URL solo se pasa a `page.goto`; nunca se escribe en la página. Los
    idiomas aceptados no generan parámetro.
    """
    urls = dict.fromkeys(_search_url(search) for search in criteria.searches)
    return tuple(urls)
