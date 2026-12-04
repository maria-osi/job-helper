"""RunLogFile con ficheros reales bajo `tmp_path`."""

import json
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.run_log import PageVisit, RunRecord, RunResult
from job_helper.domain.risk import RiskSignal
from job_helper.infrastructure.storage.run_log_file import RunLogFile

AT = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)


def record(signal: RiskSignal | None, result: RunResult) -> RunRecord:
    return RunRecord(
        started_at=AT,
        finished_at=AT,
        pages=(PageVisit(url="https://www.linkedin.com/in/", at=AT),),
        max_searches=3,
        max_offers_opened=30,
        max_profiles_visited=3,
        signal=signal,
        result=result,
    )


def test_record_has_only_the_listed_fields(tmp_path: Path) -> None:
    RunLogFile(tmp_path / "data").append(record(RiskSignal.CAPTCHA, RunResult.BRAKED))

    line = (tmp_path / "data" / "runs.jsonl").read_text(encoding="utf-8")
    assert json.loads(line) == {
        "started_at": AT.isoformat(),
        "finished_at": AT.isoformat(),
        "pages": [{"url": "https://www.linkedin.com/in/", "at": AT.isoformat()}],
        "limits": {
            "max_searches": 3,
            "max_offers_opened": 30,
            "max_profiles_visited": 3,
        },
        "signal": "captcha",
        "result": "braked",
    }


def test_append_adds_one_line_per_call(tmp_path: Path) -> None:
    store = RunLogFile(tmp_path)
    store.append(record(None, RunResult.COMPLETED))
    store.append(record(RiskSignal.CAPTCHA, RunResult.BRAKED))

    lines = (tmp_path / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["result"] for line in lines] == ["completed", "braked"]
    assert json.loads(lines[0])["signal"] is None
