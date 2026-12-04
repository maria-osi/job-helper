"""Señales de riesgo que muestra una página de LinkedIn."""

from enum import StrEnum
from urllib.parse import urlsplit


class RiskSignal(StrEnum):
    """Señales de riesgo. El orden de declaración es el de prioridad."""

    CAPTCHA = "captcha"
    UNUSUAL_ACTIVITY = "unusual_activity"
    SESSION_CLOSED = "session_closed"


CAPTCHA_PATH_PREFIX = "/checkpoint/"
CAPTCHA_TITLE_MARKERS = (
    "captcha",
    "security verification",
    "verificación de seguridad",
)
UNUSUAL_ACTIVITY_TITLE_MARKERS = (
    "unusual activity",
    "actividad inusual",
    "restricted",
    "restringida",
)
SESSION_CLOSED_PATHS = ("/login", "/uas/login", "/authwall")


def detect_risk(url: str, title: str) -> RiskSignal | None:
    """Decide si la página muestra una señal de riesgo.

    Compara sin distinguir mayúsculas. Si encaja con varias señales gana la
    primera en el orden de `RiskSignal`. Una URL que no se puede analizar no es
    señal.
    """
    try:
        path = urlsplit(url).path.casefold()
    except ValueError:
        return None
    lowered_title = title.casefold()
    if path.startswith(CAPTCHA_PATH_PREFIX) or _has_marker(
        lowered_title, CAPTCHA_TITLE_MARKERS
    ):
        return RiskSignal.CAPTCHA
    if _has_marker(lowered_title, UNUSUAL_ACTIVITY_TITLE_MARKERS):
        return RiskSignal.UNUSUAL_ACTIVITY
    if any(
        path == known or path.startswith(f"{known}/") for known in SESSION_CLOSED_PATHS
    ):
        return RiskSignal.SESSION_CLOSED
    return None


def _has_marker(text: str, markers: tuple[str, ...]) -> bool:
    return any(marker in text for marker in markers)
