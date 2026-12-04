"""Plazos de conservación: 30 días de bloqueo y 5 años de supresión."""

from datetime import UTC, datetime, timedelta

from job_helper.domain.retention import is_blocked, is_suppressible

NOW = datetime(2030, 1, 1, tzinfo=UTC)
SECOND = timedelta(seconds=1)


def test_thresholds() -> None:
    assert not is_blocked(NOW - timedelta(days=30), NOW)
    assert is_blocked(NOW - timedelta(days=30) - SECOND, NOW)
    limit = timedelta(days=30 + 1825)
    assert not is_suppressible(NOW - limit, NOW)
    assert is_suppressible(NOW - limit - SECOND, NOW)
    assert not is_suppressible(NOW - timedelta(days=1825), NOW)


def test_suppression_cutoff_agrees_with_is_suppressible() -> None:
    from job_helper.domain.retention import suppression_cutoff

    cutoff = suppression_cutoff(NOW)

    assert cutoff == NOW - timedelta(days=30 + 1825)
    assert not is_suppressible(cutoff, NOW)
    assert is_suppressible(cutoff - SECOND, NOW)
