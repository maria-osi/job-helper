"""Registro de ejecuciones en un fichero JSON Lines de `data/`."""

import json
from pathlib import Path

from job_helper.application.run_log import RunLogStore, RunRecord

LOG_FILE_NAME = "runs.jsonl"


class RunLogFile(RunLogStore):
    """Añade una línea JSON por ejecución a `data/runs.jsonl`.

    Crea `data/` si falta. Los `OSError` salen tal cual, sin reintento.
    """

    def __init__(self, data_dir: Path = Path("data")) -> None:
        self._path = data_dir / LOG_FILE_NAME

    def append(self, record: RunRecord) -> None:
        line = json.dumps(
            {
                "started_at": record.started_at.isoformat(),
                "finished_at": record.finished_at.isoformat(),
                "pages": [
                    {"url": page.url, "at": page.at.isoformat()}
                    for page in record.pages
                ],
                "limits": {
                    "max_searches": record.max_searches,
                    "max_offers_opened": record.max_offers_opened,
                    "max_profiles_visited": record.max_profiles_visited,
                },
                "signal": record.signal.value if record.signal else None,
                "result": record.result.value,
            }
        )
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
