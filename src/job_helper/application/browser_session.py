"""Puerto de la sesión de navegador."""

from typing import Protocol


class BrowserSession(Protocol):
    """Abre y cierra la sesión de navegador de una ejecución.

    Se amplía con la navegación en la issue de recolección.
    """

    def connect(self) -> None: ...

    def close(self) -> None: ...
