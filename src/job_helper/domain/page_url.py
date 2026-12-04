"""Saneación de URLs antes de guardarlas en el registro."""

import re
from urllib.parse import urlsplit, urlunsplit

KEEPABLE_PATHS = (
    re.compile(r"/jobs/search/?"),
    re.compile(r"/jobs/view/\d+/?"),
)
"""Rutas que se conservan completas, ya en minúsculas."""

ROOT_PATH = "/"


def _reduce_path(path: str) -> str:
    """Devuelve la ruta conservable o, si no lo es, su primer segmento."""
    lowered = path.casefold()
    if any(pattern.fullmatch(lowered) for pattern in KEEPABLE_PATHS):
        return lowered
    segment = lowered.removeprefix("/").split("/", 1)[0]
    if not segment:
        return ROOT_PATH
    return f"/{segment}/"


def sanitize_url(url: str) -> str:
    """Deja el origen y una ruta de lista blanca, sin consulta ni fragmento.

    Quita las credenciales del origen. La ruta se conserva completa solo si,
    sin distinguir mayúsculas, es `/jobs/search/` o `/jobs/view/<id>` con un
    id de solo dígitos (la barra final es opcional). Cualquier otra ruta se
    reduce a su primer segmento en minúsculas y entre barras (`/in/`,
    `/login/`, `/jobs/`), y una ruta vacía queda en `/`. Una URL que no se
    puede analizar devuelve la cadena vacía.
    """
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit((parts.scheme, host, _reduce_path(parts.path), "", ""))
