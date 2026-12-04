"""Puerto para publicar la shortlist diaria."""

from datetime import date
from typing import Protocol, runtime_checkable

from .shortlist import ShortlistItem


@runtime_checkable
class ShortlistPublisher(Protocol):
    """Publica como máximo cinco ofertas ya filtradas y puntuadas."""

    def publish(self, items: tuple[ShortlistItem, ...], day: date) -> None: ...
