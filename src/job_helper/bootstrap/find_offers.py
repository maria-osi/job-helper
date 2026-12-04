"""Montaje del caso de uso del chatbot de ofertas y su entrada para el notebook."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.build_find_offers import FoundOffers, build_find_offers
from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.application.offer_chat_model_error import OfferChatModelError
from job_helper.domain.errors import DomainError
from job_helper.infrastructure.ai.anthropic_client import AnthropicClient
from job_helper.infrastructure.ai.anthropic_settings import (
    AnthropicConfigError,
    AnthropicSettings,
    load_anthropic_settings,
    validate_anthropic_settings,
)
from job_helper.infrastructure.ai.claude_answer_writer import ClaudeAnswerWriter
from job_helper.infrastructure.ai.claude_question_interpreter import (
    ClaudeQuestionInterpreter,
)
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog

GENERIC_MESSAGE = "No se pudo responder a la pregunta. Revisa tu configuración."
_KNOWN_ERRORS = (
    DomainError,
    OfferCatalogError,
    OfferChatModelError,
    AnthropicConfigError,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FindOffersError(Exception):
    """Fallo del chatbot de ofertas; `message` es seguro para mostrar."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def build_find_offers_service(
    *, data_dir: Path, anthropic: AnthropicSettings
) -> Callable[[str], FoundOffers]:
    """Devuelve `execute` del chatbot de ofertas.

    Valida `anthropic` al construir, sin abrir red. Solo lee el catálogo.
    """
    validate_anthropic_settings(anthropic)
    client = AnthropicClient(anthropic)
    return build_find_offers(
        catalog=SqliteOfferCatalog(data_dir),
        interpreter=ClaudeQuestionInterpreter(client),
        writer=ClaudeAnswerWriter(client),
        clock=_utc_now,
    )


def find_offers(
    *, environ: Mapping[str, str], data_dir: Path, question: str
) -> FoundOffers:
    """Responde a la pregunta para el notebook.

    Toda excepción sale como `FindOffersError` con un mensaje seguro.
    """
    try:
        settings = load_anthropic_settings(environ)
        return build_find_offers_service(data_dir=data_dir, anthropic=settings)(
            question
        )
    except _KNOWN_ERRORS as error:
        raise FindOffersError(str(error)) from None
    except Exception:
        raise FindOffersError(GENERIC_MESSAGE) from None
