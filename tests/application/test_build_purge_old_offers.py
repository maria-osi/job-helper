"""Borrado manual por plazos, con una retención en memoria."""

from datetime import UTC, datetime, timedelta

from job_helper.application.build_purge_old_offers import build_purge_old_offers
from job_helper.application.semantic_memory import StoredOffer
from job_helper.domain.cataloged_offer import CatalogedOffer

NOW = datetime(2030, 1, 1, tzinfo=UTC)
LIMIT = timedelta(days=30 + 1825)


class FakeCatalog:
    def __init__(self) -> None:
        self.cutoffs: list[datetime] = []

    def save(self, offer: CatalogedOffer) -> None: ...

    def list_offers(self) -> tuple[CatalogedOffer, ...]:
        return ()

    def suppress_before(self, cutoff: datetime) -> int:
        self.cutoffs.append(cutoff)
        return 0


class FakeRetention:
    def __init__(self, stored: tuple[StoredOffer, ...]) -> None:
        self.stored = stored
        self.suppressed: list[tuple[str, ...]] = []

    def list_saved_offers(self) -> tuple[StoredOffer, ...]:
        return self.stored

    def suppress(self, memory_ids: tuple[str, ...]) -> None:
        self.suppressed.append(memory_ids)


def test_suppresses_only_after_five_years_blocked() -> None:
    retention = FakeRetention(
        (
            StoredOffer(memory_id="old", saved_at=NOW - LIMIT - timedelta(seconds=1)),
            StoredOffer(memory_id="edge", saved_at=NOW - LIMIT),
            StoredOffer(memory_id="recent", saved_at=NOW - timedelta(days=40)),
            StoredOffer(memory_id="undated", saved_at=None),
        )
    )

    count = build_purge_old_offers(
        retention=retention, catalog=FakeCatalog(), clock=lambda: NOW
    )()

    assert count == 1
    assert retention.suppressed == [("old",)]


def test_nothing_expired_does_not_call_suppress() -> None:
    retention = FakeRetention((StoredOffer(memory_id="a", saved_at=NOW),))

    assert (
        build_purge_old_offers(
            retention=retention, catalog=FakeCatalog(), clock=lambda: NOW
        )()
        == 0
    )
    assert retention.suppressed == []


def test_purge_suppresses_from_catalog() -> None:
    catalog = FakeCatalog()
    retention = FakeRetention(())

    count = build_purge_old_offers(
        retention=retention, catalog=catalog, clock=lambda: NOW
    )()

    assert count == 0
    assert catalog.cutoffs == [NOW - LIMIT]
