"""Estado de ofertas sobre `SqliteStore` real en un directorio temporal."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_helper.domain.offer_state import OfferState
from job_helper.infrastructure.ai.offer_state_store import (
    NAMESPACE,
    SqliteOfferStateStore,
)


def clock() -> datetime:
    return datetime(2030, 1, 1, tzinfo=UTC)


def stored_state(store: SqliteOfferStateStore, external_id: str) -> str:
    item = store._open().get(NAMESPACE, external_id)
    assert item is not None
    return item.value["state"]


def test_states_overwrite_and_persist(tmp_path: Path) -> None:
    store = SqliteOfferStateStore(tmp_path, clock)
    store.mark_state("1", OfferState.VISTO)
    store.mark_rejected("1")
    store.mark_applied("2")
    assert stored_state(store, "1") == "rechazado"
    store.close()

    reopened = SqliteOfferStateStore(tmp_path, clock)

    assert reopened.load_known_ids() == frozenset({"1", "2"})
    assert stored_state(reopened, "2") == "aplicado"
    reopened.close()


def test_invalid_state_raises_value_error(tmp_path: Path) -> None:
    store = SqliteOfferStateStore(tmp_path, clock)

    with pytest.raises(ValueError):
        store.mark_state("1", "pendiente")  # type: ignore[arg-type]

    assert store.load_known_ids() == frozenset()
    store.close()


def test_entry_without_date_is_known(tmp_path: Path) -> None:
    store = SqliteOfferStateStore(tmp_path, clock)
    store._open().put(NAMESPACE, "9", {"state": "visto"})

    assert store.load_known_ids() == frozenset({"9"})
    store.close()
