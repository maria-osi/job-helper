"""Montaje del caso de uso de la lista diaria."""

import random
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.browser_session import BrowserPage
from job_helper.application.build_daily_shortlist import Run, build_daily_shortlist
from job_helper.application.run_brake import RunBrake
from job_helper.domain.human_pacer import HumanPacer
from job_helper.domain.scoring import ScoredOffer
from job_helper.infrastructure.ai.mem0_memory import Mem0SemanticMemory
from job_helper.infrastructure.ai.offer_state_store import SqliteOfferStateStore
from job_helper.infrastructure.ai.settings import AiSettings
from job_helper.infrastructure.browser.linkedin_offer_source import (
    LinkedInOfferSource,
)
from job_helper.infrastructure.storage.criteria_file import FileCriteriaSource
from job_helper.infrastructure.storage.profile_file import FileProfileSource
from job_helper.infrastructure.storage.run_block_file import RunBlockFile
from job_helper.infrastructure.storage.run_log_file import RunLogFile


def _utc_now() -> datetime:
    return datetime.now(UTC)


def build_daily_shortlist_service(
    *,
    page: BrowserPage,
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
    ai: AiSettings,
) -> Callable[[], tuple[ScoredOffer, ...]]:
    """Devuelve `execute` de la lista diaria.

    Valida `ai` y `data_dir` al construir `Mem0SemanticMemory`, sin abrir red
    ni navegador.
    No lee `.env` ni el entorno; quien llama abre y cierra Chrome.
    """
    memory = Mem0SemanticMemory(ai, data_dir)

    def new_run() -> Run:
        brake = RunBrake(RunBlockFile(data_dir), RunLogFile(data_dir), _utc_now)
        source = LinkedInOfferSource(page, brake, HumanPacer(random.Random()))
        return Run(brake=brake, source=source)

    return build_daily_shortlist(
        criteria_source=FileCriteriaSource(criteria_path),
        profile_source=FileProfileSource(profile_path),
        state=SqliteOfferStateStore(data_dir),
        memory=memory,
        new_run=new_run,
    )
