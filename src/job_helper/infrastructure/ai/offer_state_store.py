"""Estado de las ofertas sobre `SqliteStore` de LangGraph."""

import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from langgraph.store.sqlite import SqliteStore

from job_helper.application.offer_state_store import OfferStateStore
from job_helper.domain.offer_state import OfferState

STATE_FILE_NAME = "offer-state.sqlite"
NAMESPACE = ("offer_state",)
_PAGE_SIZE = 100


def _utc_now() -> datetime:
    return datetime.now(UTC)


class SqliteOfferStateStore(OfferStateStore):
    """Guarda `{estado, fecha}` por `linkedin_id` en `data/offer-state.sqlite`.

    Abre el fichero en el primer uso. La última escritura gana, sin historial.
    """

    def __init__(
        self,
        data_dir: Path = Path("data"),
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._path = data_dir / STATE_FILE_NAME
        self._clock = clock
        self._conn: sqlite3.Connection | None = None
        self._store: SqliteStore | None = None

    def _open(self) -> SqliteStore:
        if self._store is None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(
                self._path, check_same_thread=False, isolation_level=None
            )
            self._store = SqliteStore(self._conn)
            self._store.setup()
        return self._store

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
        self._conn = None
        self._store = None

    def load_known_ids(self) -> frozenset[str]:
        store = self._open()
        ids: set[str] = set()
        offset = 0
        while True:
            page = store.search(NAMESPACE, limit=_PAGE_SIZE, offset=offset)
            ids.update(item.key for item in page)
            if len(page) < _PAGE_SIZE:
                return frozenset(ids)
            offset += _PAGE_SIZE

    def mark_state(self, linkedin_id: str, state: OfferState) -> None:
        checked = OfferState(state)
        marked_at = self._clock().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._open().put(
            NAMESPACE, linkedin_id, {"state": checked.value, "marked_at": marked_at}
        )

    def mark_rejected(self, linkedin_id: str) -> None:
        self.mark_state(linkedin_id, OfferState.RECHAZADO)

    def mark_applied(self, linkedin_id: str) -> None:
        self.mark_state(linkedin_id, OfferState.APLICADO)
