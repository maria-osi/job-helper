"""Bloqueo de ejecuciones en un fichero de `data/`."""

import json
from datetime import datetime
from pathlib import Path

from job_helper.application.run_block import RunBlockStore
from job_helper.domain.risk import RiskSignal

BLOCK_FILE_NAME = "run-block"


class RunBlockFile(RunBlockStore):
    """Guarda el bloqueo en `data/run-block`.

    El bloqueo existe mientras exista el fichero, sin leer su contenido. Aquí
    no hay borrado: la persona lo borra a mano. Los `OSError` salen tal cual.
    """

    def __init__(self, data_dir: Path = Path("data")) -> None:
        self._path = data_dir / BLOCK_FILE_NAME

    def is_blocked(self) -> bool:
        return self._path.exists()

    def block(self, signal: RiskSignal, at: datetime) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        content = {"signal": signal.value, "at": at.isoformat()}
        self._path.write_text(json.dumps(content), encoding="utf-8")
