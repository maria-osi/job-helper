"""Puerto que entrega el texto del CV base."""

from dataclasses import dataclass
from typing import Protocol


class CvSourceError(Exception):
    """Fallo al leer el CV. El mensaje nombra el fichero esperado, no su contenido."""


@dataclass(frozen=True, slots=True, kw_only=True)
class CvText:
    paragraphs: tuple[str, ...]
    """Párrafos del CV en orden; el índice identifica cada uno."""
    extra_paragraphs: tuple[str, ...] = ()
    """Texto de tablas, cabeceras y pies: no va al modelo, solo cuenta marcadores."""


class CvSource(Protocol):
    def read(self) -> CvText:
        """Lee el CV con los marcadores sin rellenar. Lanza `CvSourceError`."""
        ...
