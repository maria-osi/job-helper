"""RunBlockFile con ficheros reales bajo `tmp_path`."""

import json
from datetime import UTC, datetime
from pathlib import Path

from job_helper.domain.risk import RiskSignal
from job_helper.infrastructure.storage.run_block_file import RunBlockFile

AT = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)


def test_block_writes_signal_and_date(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    store = RunBlockFile(data_dir)

    store.block(RiskSignal.CAPTCHA, AT)

    content = json.loads((data_dir / "run-block").read_text(encoding="utf-8"))
    assert content == {"signal": "captcha", "at": AT.isoformat()}
    assert store.is_blocked()


def test_is_blocked_depends_only_on_existence(tmp_path: Path) -> None:
    store = RunBlockFile(tmp_path)
    assert not store.is_blocked()

    (tmp_path / "run-block").write_text("no es json", encoding="utf-8")

    assert store.is_blocked()


def test_removed_block_file_allows_a_new_run(tmp_path: Path) -> None:
    store = RunBlockFile(tmp_path)
    store.block(RiskSignal.SESSION_CLOSED, AT)

    (tmp_path / "run-block").unlink()

    assert not store.is_blocked()
