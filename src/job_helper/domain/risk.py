"""Señales de riesgo que muestra una página de LinkedIn."""

from collections.abc import Iterable
from enum import StrEnum
from urllib.parse import urlsplit


class RiskSignal(StrEnum):
    """Señales de riesgo. El orden de declaración es el de prioridad."""

    CAPTCHA = "captcha"
    UNUSUAL_ACTIVITY = "unusual_activity"
    SESSION_CLOSED = "session_closed"


CAPTCHA_PATH_PREFIX = "/checkpoint/"
CAPTCHA_URL_MARKERS = ("uc=scraping",)
CAPTCHA_FRAME_MARKERS = ("/checkpoint", "captcha", "uc=scraping")
TELEMETRY_FRAME_MARKERS = (
    "li.protechts.net",
    "cs.ns1p.net",
    "merchantpool1.linkedin.com",
    "www.google.com/recaptcha/enterprise/anchor",
)
CAPTCHA_TITLE_MARKERS = (
    "captcha",
    "uc=scraping",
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


def detect_risk(
    url: str, title: str, frame_urls: Iterable[str] = ()
) -> RiskSignal | None:
    """Decide si la página muestra una señal de riesgo.

    Compara sin distinguir mayúsculas. Si encaja con varias señales gana la
    primera en el orden de `RiskSignal`. Una URL que no se puede analizar no es
    señal. Las URLs de los iframes visibles (`frame_urls`) se descartan si son de
    telemetría conocida y frenan como captcha si llevan un marcador de desafío.
    """
    try:
        path = urlsplit(url).path.casefold()
    except ValueError:
        return None
    lowered_url = url.casefold()
    lowered_title = title.casefold()
    if (
        path.startswith(CAPTCHA_PATH_PREFIX)
        or _has_marker(lowered_url, CAPTCHA_URL_MARKERS)
        or _has_marker(lowered_title, CAPTCHA_TITLE_MARKERS)
        or _has_challenge_frame(frame_urls)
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


def _has_challenge_frame(frame_urls: Iterable[str]) -> bool:
    for frame_url in frame_urls:
        lowered = frame_url.casefold()
        if _has_marker(lowered, TELEMETRY_FRAME_MARKERS):
            continue
        if _has_marker(lowered, CAPTCHA_FRAME_MARKERS):
            return True
    return False
