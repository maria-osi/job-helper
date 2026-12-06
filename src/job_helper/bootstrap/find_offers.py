"""Montaje del caso de uso del chatbot de ofertas y su entrada para el notebook."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.build_find_offers import FoundOffers, build_find_offers
from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.application.offer_chat_model_error import OfferChatModelError
from job_helper.domain.errors import DomainError
from job_helper.infrastructure.ai.groq_answer_writer import GroqAnswerWriter
from job_helper.infrastructure.ai.groq_client import GroqClient
from job_helper.infrastructure.ai.groq_question_interpreter import (
    GroqQuestionInterpreter,
)
from job_helper.infrastructure.ai.settings import (
    AiConfigError,
    AiSettings,
    load_ai_settings,
    validate_groq_settings,
)
from job_helper.infrastructure.browser.pause import pause
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog

GENERIC_MESSAGE = "No se pudo responder a la pregunta. Revisa tu configuración."
_KNOWN_ERRORS = (
    DomainError,
    OfferCatalogError,
    OfferChatModelError,
    AiConfigError,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FindOffersError(Exception):
    """Fallo del chatbot de ofertas; `message` es seguro para mostrar."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def build_find_offers_service(
    *, data_dir: Path, ai: AiSettings
) -> Callable[[str], FoundOffers]:
    """Devuelve `execute` del chatbot de ofertas.

    Valida las variables de Groq al construir, sin abrir red. Solo lee el
    catálogo.
    """
    validate_groq_settings(ai)
    client = GroqClient(ai, pause)
    return build_find_offers(
        catalog=SqliteOfferCatalog(data_dir),
        interpreter=GroqQuestionInterpreter(client),
        writer=GroqAnswerWriter(client),
        clock=_utc_now,
    )


def find_offers(
    *, environ: Mapping[str, str], data_dir: Path, question: str
) -> FoundOffers:
    """Responde a la pregunta para el notebook.

    Toda excepción sale como `FindOffersError` con un mensaje seguro.
    """
    try:
        ai = load_ai_settings(environ)
        return build_find_offers_service(data_dir=data_dir, ai=ai)(question)
    except _KNOWN_ERRORS as error:
        raise FindOffersError(str(error)) from None
    except Exception:
        raise FindOffersError(GENERIC_MESSAGE) from None
