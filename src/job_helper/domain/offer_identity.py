"""Identidad de una oferta: la fuente y el identificador dentro de ella."""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

_LINKEDIN_VIEW = re.compile(r"/jobs/view/(?:[^/?#]*-)?(\d+)/?$")
_LINKEDIN_SOURCE = "linkedin"


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferIdentity:
    source: str
    external_id: str


def identify_offer(url: str) -> OfferIdentity:
    """Da la identidad de la oferta a partir de su URL.

    Una URL de `/jobs/view/…-<id>` de LinkedIn da `("linkedin", <id>)`. El resto
    da el host en minúsculas como fuente y la URL canónica (host en minúsculas,
    sin consulta, fragmento ni barra final) como identificador.
    """
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        match = _LINKEDIN_VIEW.search(parts.path)
        if match:
            return OfferIdentity(source=_LINKEDIN_SOURCE, external_id=match.group(1))
    netloc = host if parts.port is None else f"{host}:{parts.port}"
    canonical = f"{parts.scheme.lower()}://{netloc}{parts.path.rstrip('/')}"
    return OfferIdentity(source=host, external_id=canonical)
