"""Puerto que convierte una pregunta en una consulta sin validar."""

from datetime import date
from typing import Protocol


class QuestionInterpreter(Protocol):
    def interpret(self, question: str, today: date) -> object:
        """Devuelve la salida del modelo ya decodificada; el dominio la valida.

        Un fallo del modelo lanza `OfferChatModelError`.
        """
        ...
