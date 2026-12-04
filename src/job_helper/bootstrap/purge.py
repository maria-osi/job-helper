"""Montaje del caso de uso de borrado manual de ofertas antiguas."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.build_purge_old_offers import build_purge_old_offers
from job_helper.infrastructure.ai.mem0_memory import Mem0SemanticMemory
from job_helper.infrastructure.ai.settings import AiSettings
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog


def _utc_now() -> datetime:
    return datetime.now(UTC)


def build_purge_old_offers_service(
    *, data_dir: Path, ai: AiSettings
) -> Callable[[], int]:
    """Devuelve `execute`, que suprime las ofertas pasados 30 días y 5 años.

    Devuelve cuántas suprimió. Nadie lo ejecuta de forma automática.
    """
    return build_purge_old_offers(
        retention=Mem0SemanticMemory(ai, data_dir),
        catalog=SqliteOfferCatalog(data_dir),
        clock=_utc_now,
    )
