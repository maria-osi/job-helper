"""Detección de señales de riesgo a partir de la URL y el título de la página."""

import pytest

from job_helper.domain.risk import RiskSignal, detect_risk


@pytest.mark.parametrize(
    ("url", "title", "expected"),
    [
        ("https://www.linkedin.com/checkpoint/challenge/1", "", RiskSignal.CAPTCHA),
        (
            "https://www.linkedin.com/jobs",
            "Security Verification",
            RiskSignal.CAPTCHA,
        ),
        (
            "https://www.linkedin.com/jobs",
            "Actividad inusual detectada",
            RiskSignal.UNUSUAL_ACTIVITY,
        ),
        (
            "https://www.linkedin.com/jobs",
            "Cuenta restringida",
            RiskSignal.UNUSUAL_ACTIVITY,
        ),
        ("https://www.linkedin.com/uas/login", "", RiskSignal.SESSION_CLOSED),
        ("https://www.linkedin.com/authwall", "", RiskSignal.SESSION_CLOSED),
    ],
)
def test_detect_risk_recognizes_each_signal(
    url: str, title: str, expected: RiskSignal
) -> None:
    assert detect_risk(url, title) is expected


@pytest.mark.parametrize(
    ("url", "title"),
    [
        ("https://www.linkedin.com/jobs/view/1001", "Desarrollador backend"),
        ("https://www.linkedin.com/jobs/search/?keywords=login", "Ofertas"),
        ("http://[invalid", "Ofertas"),
    ],
)
def test_detect_risk_ignores_normal_pages(url: str, title: str) -> None:
    assert detect_risk(url, title) is None


def test_first_signal_in_order_wins() -> None:
    signal = detect_risk(
        "https://www.linkedin.com/uas/login", "Captcha: actividad inusual"
    )

    assert signal is RiskSignal.CAPTCHA


PAGE = "https://www.linkedin.com/jobs/view/1001"
TELEMETRY_FRAMES = (
    "https://li.protechts.net/x",
    "https://cs.ns1p.net/y",
    "https://merchantpool1.linkedin.com/z",
    "https://www.google.com/recaptcha/enterprise/anchor?k=1",
)


@pytest.mark.parametrize(
    "frame",
    [
        "https://www.linkedin.com/checkpoint/challenge/1",
        "https://www.linkedin.com/CAPTCHA/frame",
        "https://example.com/challenge?uc=scraping",
        "https://example.com/UC=Scraping",
    ],
)
def test_challenge_frame_is_captcha(frame: str) -> None:
    assert detect_risk(PAGE, "Oferta", [frame]) is RiskSignal.CAPTCHA


@pytest.mark.parametrize("frame", TELEMETRY_FRAMES)
def test_telemetry_frame_is_not_a_signal(frame: str) -> None:
    assert detect_risk(PAGE, "Oferta", (frame,)) is None


def test_all_telemetry_frames_together_are_not_a_signal() -> None:
    assert detect_risk(PAGE, "Oferta", TELEMETRY_FRAMES) is None


@pytest.mark.parametrize("frame", TELEMETRY_FRAMES)
def test_telemetry_wins_over_marker(frame: str) -> None:
    assert detect_risk(PAGE, "Oferta", (f"{frame}&captcha=1",)) is None


def test_telemetry_does_not_hide_another_challenge_frame() -> None:
    frames = (TELEMETRY_FRAMES[0], "https://www.linkedin.com/checkpoint/x")

    assert detect_risk(PAGE, "Oferta", frames) is RiskSignal.CAPTCHA


@pytest.mark.parametrize(
    ("url", "title"),
    [
        ("https://www.linkedin.com/jobs?uc=scraping", "Oferta"),
        ("https://www.linkedin.com/jobs?UC=Scraping", "Oferta"),
        (PAGE, "Error uc=scraping"),
    ],
)
def test_uc_scraping_in_url_and_title(url: str, title: str) -> None:
    assert detect_risk(url, title) is RiskSignal.CAPTCHA


def test_priority_with_frames() -> None:
    signal = detect_risk(
        "https://www.linkedin.com/uas/login",
        "Actividad inusual detectada",
        ("https://www.linkedin.com/checkpoint/x",),
    )

    assert signal is RiskSignal.CAPTCHA


def test_unusual_activity_still_beats_session_closed_with_clean_frames() -> None:
    signal = detect_risk(
        "https://www.linkedin.com/uas/login",
        "Actividad inusual detectada",
        TELEMETRY_FRAMES,
    )

    assert signal is RiskSignal.UNUSUAL_ACTIVITY


@pytest.mark.parametrize(
    ("url", "title"),
    [
        ("https://www.linkedin.com/checkpoint/x", ""),
        (PAGE, "Cuenta restringida"),
        ("https://www.linkedin.com/authwall", ""),
        (PAGE, "Oferta"),
    ],
)
def test_empty_or_default_frames_give_the_same_result(url: str, title: str) -> None:
    assert detect_risk(url, title, ()) == detect_risk(url, title)
    assert detect_risk(url, title, iter(())) == detect_risk(url, title)


@pytest.mark.parametrize("frame", ["", "   ", "about:blank", "http://[invalid"])
def test_empty_or_unreadable_frame_url_is_not_a_signal(frame: str) -> None:
    assert detect_risk(PAGE, "Oferta", (frame,)) is None


def test_frame_urls_accept_any_iterable() -> None:
    frames = (f for f in ("https://www.linkedin.com/checkpoint/x",))

    assert detect_risk(PAGE, "Oferta", frames) is RiskSignal.CAPTCHA
