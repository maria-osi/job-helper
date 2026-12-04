"""Puerto HTTP JSON mínimo para adaptadores de infraestructura."""

from collections.abc import Mapping
from typing import Protocol


class JsonHttpClient(Protocol):
    """Ejecuta una petición y devuelve un valor JSON decodificado."""

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: object | None = None,
    ) -> object: ...
