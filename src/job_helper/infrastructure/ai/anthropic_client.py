"""Cliente del SDK oficial `anthropic`: el único módulo que lo importa.

Pide una salida estructurada con una herramienta que solo describe el esquema:
nunca se ejecuta. Cualquier fallo sube como `OfferChatModelError` sin causa
encadenada ni texto del SDK, para que ninguna traza muestre la clave, la
pregunta ni las ofertas.
"""

from collections.abc import Mapping
from typing import Any

import anthropic

from job_helper.application.offer_chat_model_error import OfferChatModelError
from job_helper.infrastructure.ai.anthropic_settings import AnthropicSettings

ANTHROPIC_API_URL = "https://api.anthropic.com"
REQUEST_TIMEOUT_SECONDS = 30.0
MAX_RETRIES = 1
MAX_OUTPUT_TOKENS = 1024
TOOL_NAME = "answer"
_SAFE_MESSAGE = "El modelo no respondió con la estructura esperada."


class AnthropicClient:
    def __init__(self, settings: AnthropicSettings, sdk_client: Any = None) -> None:
        self._model = settings.model
        if sdk_client is None:
            sdk_client = anthropic.Anthropic(
                api_key=settings.api_key,
                base_url=ANTHROPIC_API_URL,
                timeout=REQUEST_TIMEOUT_SECONDS,
                max_retries=MAX_RETRIES,
            )
        self._sdk = sdk_client

    def complete_json(
        self, system: str, user: str, schema: Mapping[str, object]
    ) -> Mapping[str, object]:
        """Devuelve el objeto de la herramienta; la forma la valida quien llama."""
        try:
            response = self._sdk.messages.create(
                model=self._model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": user}],
                tools=[
                    {
                        "name": TOOL_NAME,
                        "description": "Entrega la respuesta con este esquema.",
                        "input_schema": dict(schema),
                    }
                ],
                tool_choice={"type": "tool", "name": TOOL_NAME},
            )
            for block in response.content:
                if (
                    getattr(block, "type", None) == "tool_use"
                    and getattr(block, "name", None) == TOOL_NAME
                ):
                    result = block.input
                    if isinstance(result, Mapping):
                        return result
                    break
        except Exception:  # se traduce sin causa ni texto del SDK
            raise OfferChatModelError(_SAFE_MESSAGE) from None
        raise OfferChatModelError(_SAFE_MESSAGE)
