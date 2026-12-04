"""Caso de uso: suprimir las ofertas que cumplieron su plazo de conservación."""

from collections.abc import Callable
from datetime import datetime

from job_helper.application.offer_catalog import OfferCatalog
from job_helper.application.semantic_memory import OfferMemoryRetention
from job_helper.domain.retention import is_suppressible, suppression_cutoff


def build_purge_old_offers(
    *,
    retention: OfferMemoryRetention,
    catalog: OfferCatalog,
    clock: Callable[[], datetime],
) -> Callable[[], int]:
    def execute() -> int:
        now = clock()
        expired = tuple(
            stored.memory_id
            for stored in retention.list_saved_offers()
            if stored.saved_at is not None and is_suppressible(stored.saved_at, now)
        )
        if expired:
            retention.suppress(expired)
        catalog.suppress_before(suppression_cutoff(now))
        return len(expired)

    return execute
