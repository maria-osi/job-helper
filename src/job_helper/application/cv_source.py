"""Puerto que entrega el cuerpo del CV maestro."""

from dataclasses import dataclass
from typing import Protocol


class CvSourceError(Exception):
    """Fallo al leer el CV. El mensaje nombra el fichero esperado, no su contenido."""


@dataclass(frozen=True, slots=True, kw_only=True)
class CvText:
    text: str
    """Cuerpo del CV maestro, sin la cabecera de contacto."""


class CvSource(Protocol):
    def read(self) -> CvText:
        """Lee el cuerpo del CV maestro. Lanza `CvSourceError`."""
        ...
