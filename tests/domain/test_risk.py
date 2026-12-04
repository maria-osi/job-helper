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
