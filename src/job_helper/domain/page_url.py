"""Saneación de URLs antes de guardarlas en el registro."""

from urllib.parse import urlsplit, urlunsplit

PROFILE_PREFIX = "/in/"


def sanitize_url(url: str) -> str:
    """Deja el origen y la ruta de la URL, sin consulta ni fragmento.

    Quita también las credenciales del origen. Si el primer segmento de la ruta
    es `in` (sin distinguir mayúsculas) y hay barra tras él, la ruta queda en
    `/in/`: el alias del perfil y lo que cuelga de él no se conservan. Una URL
    que no se puede analizar devuelve la cadena vacía.
    """
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    path = parts.path
    if path.casefold().startswith(PROFILE_PREFIX):
        path = PROFILE_PREFIX
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit((parts.scheme, host, path, "", ""))
