"""Montaje del caso de uso de la lista diaria."""

import random
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.browser_session import (
    BrowserPage,
    BrowserSession,
    KeepOpenSession,
)
from job_helper.application.build_daily_shortlist import Run, build_daily_shortlist
from job_helper.application.run_brake import RunBrake
from job_helper.application.technology_extractor import TechnologyExtractionError
from job_helper.domain.errors import DomainError, RiskDetectedError
from job_helper.domain.human_pacer import HumanPacer
from job_helper.domain.scoring import ScoredOffer
from job_helper.infrastructure.ai.ai_technology_extractor import (
    AiTechnologyExtractor,
)
from job_helper.infrastructure.ai.groq_client import GroqClient
from job_helper.infrastructure.ai.mem0_memory import Mem0SemanticMemory
from job_helper.infrastructure.ai.offer_state_store import SqliteOfferStateStore
from job_helper.infrastructure.ai.settings import (
    AiConfigError,
    AiSettings,
    load_ai_settings,
    validate_ai_settings,
)
from job_helper.infrastructure.browser.cdp_connector import PlaywrightCdpConnector
from job_helper.infrastructure.browser.chrome_launcher import (
    SubprocessChromeLauncher,
    find_free_port,
    is_port_free,
)
from job_helper.infrastructure.browser.chrome_session import (
    ChromeSession,
    ChromeSessionError,
)
from job_helper.infrastructure.browser.linkedin_offer_source import (
    LinkedInOfferSource,
)
from job_helper.infrastructure.browser.pause import pause
from job_helper.infrastructure.storage.criteria_file import (
    CriteriaFileError,
    FileCriteriaSource,
)
from job_helper.infrastructure.storage.profile_file import (
    FileProfileSource,
    ProfileFileError,
)
from job_helper.infrastructure.storage.run_block_file import RunBlockFile
from job_helper.infrastructure.storage.run_log_file import RunLogFile
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog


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
        catalog=SqliteOfferCatalog(data_dir),
        extractor=AiTechnologyExtractor(GroqClient(ai, pause)),
        clock=_utc_now,
        new_run=new_run,
    )


GENERIC_MESSAGE = "No se pudo completar la lista diaria. Revisa tu configuración."
_KNOWN_ERRORS = (
    DomainError,
    CriteriaFileError,
    ProfileFileError,
    AiConfigError,
    TechnologyExtractionError,
    ChromeSessionError,
)

RISK_RECOVERY_STEPS = (
    "Chrome se ha dejado abierto en la página de la señal. Para continuar: "
    "1) resuelve la verificación en esa ventana; "
    "2) cierra Chrome del todo, porque un Chrome vivo con el mismo perfil "
    "impide lanzar el siguiente; "
    "3) borra data/run-block; "
    "4) vuelve a ejecutar."
)


class DailyShortlistError(Exception):
    """Fallo de la lista diaria; `message` es seguro para mostrar."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _keep_open_or_close(session: BrowserSession, error: BaseException) -> None:
    """Deja Chrome abierto ante un riesgo; si no puede, lo cierra."""
    if not isinstance(session, KeepOpenSession):
        session.close()
        return
    try:
        session.keep_open()
    except Exception as keep_open_error:
        error.add_note(f"keep_open() falló: {type(keep_open_error).__name__}")
        session.close()


def _default_session(data_dir: Path) -> BrowserSession:
    """Sesión de Chrome con las rutas de la raíz del proyecto.

    Supone que `data_dir` es `<raíz>/data`: la raíz es su padre.
    """
    return ChromeSession(
        profile_dir=data_dir.parent / ".job-helper" / "chrome-profile",
        data_dir=data_dir,
        launcher=SubprocessChromeLauncher(),
        connector=PlaywrightCdpConnector(),
        find_port=find_free_port,
        port_is_free=is_port_free,
    )


def list_daily_shortlist(
    *,
    environ: Mapping[str, str],
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
    session_factory: Callable[[], BrowserSession] | None = None,
) -> tuple[ScoredOffer, ...]:
    """Ejecuta la lista diaria para el notebook.

    Valida la IA con `environ` antes de abrir Chrome y cierra la sesión,
    salvo ante `RiskDetectedError`: si la sesión tiene `keep_open`, deja
    Chrome abierto y el mensaje añade los pasos de recuperación. Corre en un
    hilo propio sin bucle asyncio. Toda excepción sale como
    `DailyShortlistError`.
    """

    def work() -> tuple[ScoredOffer, ...]:
        ai = load_ai_settings(environ)
        validate_ai_settings(ai, data_dir)
        session = (
            session_factory()
            if session_factory is not None
            else _default_session(data_dir)
        )
        try:
            session.connect()
            execute = build_daily_shortlist_service(
                page=session.page(),
                profile_path=profile_path,
                criteria_path=criteria_path,
                data_dir=data_dir,
                ai=ai,
            )
            result = execute()
        except RiskDetectedError as error:
            _keep_open_or_close(session, error)
            raise
        except BaseException:
            session.close()
            raise
        session.close()
        return result

    try:
        # Hilo propio: Playwright síncrono no admite un bucle asyncio en marcha
        # (el kernel de Jupyter lo tiene). Toda su vida ocurre en ese hilo.
        with ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(work).result()
    except _KNOWN_ERRORS as error:
        message = str(error)
        if isinstance(error, RiskDetectedError):
            message = f"{message} {RISK_RECOVERY_STEPS}"
        raise DailyShortlistError(message) from None
    except Exception:
        raise DailyShortlistError(GENERIC_MESSAGE) from None
