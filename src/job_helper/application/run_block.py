"""Puerto del bloqueo que impide empezar otra ejecución tras una señal."""

from datetime import datetime
from typing import Protocol

from job_helper.domain.risk import RiskSignal


class RunBlockStore(Protocol):
    """Guarda el bloqueo. No ofrece borrado: la persona lo quita a mano."""

    def is_blocked(self) -> bool: ...

    def block(self, signal: RiskSignal, at: datetime) -> None: ...
