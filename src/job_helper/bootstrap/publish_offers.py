"""Montaje del caso de uso que publica las ofertas del Excel en Notion."""

import math
import os
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from job_helper.application.build_publish_offers import (
    PublishSummary,
    build_publish_offers,
)
from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.application.shortlist_publisher import ShortlistPublishError
from job_helper.application.technology_extractor import TechnologyExtractionError
from job_helper.bootstrap.project_root import ProjectRootError, find_project_root
from job_helper.domain.errors import DomainError
from job_helper.infrastructure.ai.ai_technology_extractor import (
    AiTechnologyExtractor,
)
from job_helper.infrastructure.ai.groq_client import GroqClient
from job_helper.infrastructure.ai.offer_state_store import SqliteOfferStateStore
from job_helper.infrastructure.ai.settings import (
    AiConfigError,
    AiSettings,
    load_ai_settings,
    validate_groq_settings,
)
from job_helper.infrastructure.browser.pause import pause
from job_helper.infrastructure.notion.notion_api_publisher import (
    DEFAULT_TIMEOUT_SECONDS,
    NotionApiPublisher,
)
from job_helper.infrastructure.sources.excel_offer_source import ExcelOfferSource
from job_helper.infrastructure.sources.offers_file_error import OffersFileError
from job_helper.infrastructure.storage.criteria_file import (
    CriteriaFileError,
    FileCriteriaSource,
)
from job_helper.infrastructure.storage.profile_file import (
    FileProfileSource,
    ProfileFileError,
)
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog

OFFERS_PATH_VAR = "OFFERS_XLSX_PATH"
NOTION_TOKEN_VAR = "NOTION_API_TOKEN"
NOTION_DATA_SOURCE_VAR = "NOTION_SHORTLIST_DATA_SOURCE_ID"
NOTION_TIMEOUT_VAR = "NOTION_PUBLISH_TIMEOUT_SECONDS"
PERSONAL_DATA_DIR_VAR = "PERSONAL_DATA_DIR"

GENERIC_MESSAGE = "No se pudo publicar la lista de ofertas. Revisa tu configuración."
_KNOWN_ERRORS = (
    DomainError,
    CriteriaFileError,
    ProfileFileError,
    AiConfigError,
    TechnologyExtractionError,
    OfferCatalogError,
    OffersFileError,
    ShortlistPublishError,
)


class PublishConfigError(Exception):
    """Variable de entorno ausente o no válida; `variable` es solo su nombre."""

    def __init__(self, variable: str) -> None:
        super().__init__(f"Configuración no válida: {variable}.")
        self.variable = variable


@dataclass(frozen=True, slots=True, kw_only=True)
class PublishSettings:
    """Ajustes de la publicación; el token no sale en `repr`."""

    offers_path: Path
    notion_token: str = field(repr=False)
    notion_data_source_id: str
    notion_timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS


def load_publish_settings(env: Mapping[str, str]) -> PublishSettings:
    """Lee y valida las variables de la publicación.

    Lanza `PublishConfigError` con el nombre de la primera variable ausente o
    no válida; nunca con su valor.
    """
    values = {
        name: env.get(name, "").strip()
        for name in (OFFERS_PATH_VAR, NOTION_TOKEN_VAR, NOTION_DATA_SOURCE_VAR)
    }
    for name, value in values.items():
        if not value:
            raise PublishConfigError(name)
    timeout = DEFAULT_TIMEOUT_SECONDS
    raw_timeout = env.get(NOTION_TIMEOUT_VAR, "").strip()
    if raw_timeout:
        try:
            timeout = float(raw_timeout)
        except ValueError:
            raise PublishConfigError(NOTION_TIMEOUT_VAR) from None
        if not math.isfinite(timeout) or timeout <= 0:
            raise PublishConfigError(NOTION_TIMEOUT_VAR)
    return PublishSettings(
        offers_path=Path(values[OFFERS_PATH_VAR]),
        notion_token=values[NOTION_TOKEN_VAR],
        notion_data_source_id=values[NOTION_DATA_SOURCE_VAR],
        notion_timeout_seconds=timeout,
    )


def _utc_now() -> datetime:
    return datetime.now(UTC)


def build_publish_offers_service(
    *,
    settings: PublishSettings,
    ai: AiSettings,
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
) -> Callable[[], PublishSummary]:
    """Devuelve `execute` de la publicación de ofertas.

    Valida solo las variables de Groq: no necesita Qdrant, Ollama ni Chrome.
    No lee `.env` ni el entorno ni abre red al construir.
    """
    validate_groq_settings(ai)
    return build_publish_offers(
        criteria_source=FileCriteriaSource(criteria_path),
        profile_source=FileProfileSource(profile_path),
        state=SqliteOfferStateStore(data_dir),
        catalog=SqliteOfferCatalog(data_dir),
        extractor=AiTechnologyExtractor(GroqClient(ai, pause)),
        publisher=NotionApiPublisher(
            settings.notion_data_source_id,
            settings.notion_token,
            timeout=settings.notion_timeout_seconds,
        ),
        source=ExcelOfferSource(settings.offers_path),
        clock=_utc_now,
    )


def _summary_lines(summary: PublishSummary) -> tuple[str, ...]:
    """Solo recuentos: ni títulos, ni empresas, ni URL."""
    return (
        f"Leídas: {summary.read}",
        f"Omitidas: {summary.skipped}",
        f"Descartadas por regla: {summary.discarded}",
        f"Puntuadas: {summary.scored}",
        f"Publicadas: {summary.created}",
        f"Ya presentes: {summary.already_present}",
    )


def publish_offers(
    *,
    environ: Mapping[str, str] | None = None,
    root: Path | None = None,
    service_factory: Callable[..., Callable[[], PublishSummary]] | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """Entry point `job-helper-publish-offers`: devuelve el código de salida.

    Escribe en `out` solo recuentos y, en `err`, un mensaje fijo si falla
    (código 1). Ni una ni otra llevan datos de ofertas, rutas ni secretos.
    `environ`, `root`, `service_factory`, `out` y `err` entran por parámetro
    para probarlo sin red, sin ficheros reales ni terminal.
    """
    env = os.environ if environ is None else environ
    stdout = sys.stdout if out is None else out
    stderr = sys.stderr if err is None else err
    factory = (
        build_publish_offers_service if service_factory is None else service_factory
    )
    try:
        settings = load_publish_settings(env)
        ai = load_ai_settings(env)
        project = root if root is not None else find_project_root(Path(__file__))
        personal = project / env.get(PERSONAL_DATA_DIR_VAR, ".")
        execute = factory(
            settings=settings,
            ai=ai,
            profile_path=personal / "profile.md",
            criteria_path=personal / "criteria.yaml",
            data_dir=project / "data",
        )
        summary = execute()
    except PublishConfigError as error:
        print(str(error), file=stderr)
        return 1
    except _KNOWN_ERRORS as error:
        print(str(error), file=stderr)
        return 1
    except ProjectRootError as error:
        print(str(error), file=stderr)
        return 1
    except Exception:
        # Sin causa ni traza: pueden llevar datos de ofertas o el token.
        print(GENERIC_MESSAGE, file=stderr)
        return 1
    for line in _summary_lines(summary):
        print(line, file=stdout)
    return 0
