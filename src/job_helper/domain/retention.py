"""Plazos de conservación de las ofertas guardadas en la memoria."""

from datetime import datetime, timedelta

BLOCK_AFTER = timedelta(days=30)
SUPPRESS_AFTER_BLOCK = timedelta(days=1825)


def is_blocked(saved_at: datetime, now: datetime) -> bool:
    """Una oferta se bloquea cuando pasan más de 30 días desde `saved_at`."""
    return now - saved_at > BLOCK_AFTER


def is_suppressible(saved_at: datetime, now: datetime) -> bool:
    """Se suprime cuando pasan más de 5 años (1825 días) de bloqueo."""
    return now - saved_at > BLOCK_AFTER + SUPPRESS_AFTER_BLOCK


def suppression_cutoff(now: datetime) -> datetime:
    """Fecha anterior a la cual se suprime: `now` menos bloqueo y supresión."""
    return now - (BLOCK_AFTER + SUPPRESS_AFTER_BLOCK)
