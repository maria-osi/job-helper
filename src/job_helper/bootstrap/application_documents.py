"""Montaje de los casos de uso del CV y la carta, y su entrada para el notebook."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.application_files import ApplicationFilesError
from job_helper.application.application_writer import ApplicationWriterError
from job_helper.application.build_prepare_application import (
    PreparedApplication,
    build_prepare_application,
)
from job_helper.application.build_record_correction import build_record_correction
from job_helper.application.correction_store import CorrectionStoreError
from job_helper.application.cv_source import CvSourceError
from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.application.placeholder_values import PlaceholderValueError
from job_helper.domain.application_text import EMAIL_MARKER, PHONE_MARKER
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.errors import DomainError
from job_helper.domain.fit_offers import select_fit_offers
from job_helper.domain.voice_example import DocumentKind
from job_helper.infrastructure.ai.groq_application_writer import (
    GroqApplicationWriter,
)
from job_helper.infrastructure.ai.groq_client import GroqClient
from job_helper.infrastructure.ai.settings import (
    AiConfigError,
    AiSettings,
    load_ai_settings,
    validate_groq_settings,
)
from job_helper.infrastructure.browser.pause import pause
from job_helper.infrastructure.documents.docx_application_files import (
    DocxApplicationFiles,
)
from job_helper.infrastructure.documents.docx_cv_source import DocxCvSource
from job_helper.infrastructure.storage.criteria_file import (
    CriteriaFileError,
    FileCriteriaSource,
)
from job_helper.infrastructure.storage.profile_file import (
    FileProfileSource,
    ProfileFileError,
)
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog
from job_helper.infrastructure.storage.voice_corrections_file import (
    DEFAULT_CORRECTIONS_FILE,
    VoiceCorrectionsFile,
)

PERSONAL_DATA_DIR_VAR = "PERSONAL_DATA_DIR"
EMAIL_VAR = "CV_EMAIL"
PHONE_VAR = "CV_PHONE"
CV_FILE = "cv.docx"
PROFILE_FILE = "profile.md"
CRITERIA_FILE = "criteria.yaml"

GENERIC_MESSAGE = "No se pudo completar la operación con el CV y la carta."
_KNOWN_ERRORS = (
    DomainError,
    OfferCatalogError,
    ApplicationFilesError,
    ApplicationWriterError,
    CorrectionStoreError,
    CvSourceError,
    PlaceholderValueError,
    ProfileFileError,
    CriteriaFileError,
    AiConfigError,
)


class PrepareApplicationError(Exception):
    """Fallo del CV y la carta; `message` es seguro para mostrar."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _personal_dir(environ: Mapping[str, str], root: Path) -> Path:
    return root / environ.get(PERSONAL_DATA_DIR_VAR, ".")


def _placeholder_values(environ: Mapping[str, str]) -> dict[str, str]:
    """Valores de los marcadores; los mismos para el caso de uso y los DOCX."""
    return {
        EMAIL_MARKER: environ.get(EMAIL_VAR, "").strip(),
        PHONE_MARKER: environ.get(PHONE_VAR, "").strip(),
    }


def _files(
    environ: Mapping[str, str], personal: Path, output_dir: Path
) -> DocxApplicationFiles:
    return DocxApplicationFiles(
        output_dir, personal / CV_FILE, _placeholder_values(environ)
    )


def build_prepare_application_service(
    *,
    environ: Mapping[str, str],
    data_dir: Path,
    output_dir: Path,
    ai: AiSettings,
) -> Callable[..., PreparedApplication]:
    """Devuelve `execute(external_id, replace=False)`.

    Valida las variables de Groq al construir, sin abrir red. No lee `.env`.
    """
    validate_groq_settings(ai)
    personal = _personal_dir(environ, data_dir.parent)
    return build_prepare_application(
        catalog=SqliteOfferCatalog(data_dir),
        profile=FileProfileSource(personal / PROFILE_FILE),
        cv_source=DocxCvSource(personal / CV_FILE),
        store=VoiceCorrectionsFile(personal / DEFAULT_CORRECTIONS_FILE),
        writer=GroqApplicationWriter(GroqClient(ai, pause)),
        files=_files(environ, personal, output_dir),
        placeholder_values=_placeholder_values(environ),
    )


def list_catalog_offers(
    *, environ: Mapping[str, str], data_dir: Path
) -> tuple[CatalogedOffer, ...]:
    """Ofertas del catálogo con `total` en el umbral de encaje o por encima.

    El umbral es `limits.fit_threshold` de `criteria.yaml`.
    """
    try:
        offers = SqliteOfferCatalog(data_dir).list_offers()
        criteria_path = _personal_dir(environ, data_dir.parent) / CRITERIA_FILE
        criteria = FileCriteriaSource(criteria_path).read()
        return select_fit_offers(offers, criteria.limits.fit_threshold)
    except _KNOWN_ERRORS as error:
        raise PrepareApplicationError(str(error)) from None
    except Exception:
        raise PrepareApplicationError(GENERIC_MESSAGE) from None


def prepare_application(
    *,
    environ: Mapping[str, str],
    data_dir: Path,
    output_dir: Path,
    external_id: str,
    replace: bool = False,
) -> PreparedApplication:
    """Prepara el CV y la carta de una oferta. Toda excepción sale segura."""
    try:
        ai = load_ai_settings(environ)
        execute = build_prepare_application_service(
            environ=environ, data_dir=data_dir, output_dir=output_dir, ai=ai
        )
        return execute(external_id, replace)
    except _KNOWN_ERRORS as error:
        raise PrepareApplicationError(str(error)) from None
    except Exception:
        raise PrepareApplicationError(GENERIC_MESSAGE) from None


def record_correction(
    *,
    environ: Mapping[str, str],
    data_dir: Path,
    output_dir: Path,
    external_id: str,
) -> tuple[DocumentKind, ...]:
    """Registra las correcciones del DOCX editado. No llama al modelo."""
    try:
        personal = _personal_dir(environ, data_dir.parent)
        execute = build_record_correction(
            files=_files(environ, personal, output_dir),
            store=VoiceCorrectionsFile(personal / DEFAULT_CORRECTIONS_FILE),
            placeholder_values=_placeholder_values(environ),
            clock=_utc_now,
        )
        return execute(external_id)
    except _KNOWN_ERRORS as error:
        raise PrepareApplicationError(str(error)) from None
    except Exception:
        raise PrepareApplicationError(GENERIC_MESSAGE) from None
