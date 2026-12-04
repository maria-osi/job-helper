"""Puertos de la sesión de navegador y de la página que entrega."""

from typing import Protocol


class BrowserPage(Protocol):
    """Página de navegador de solo lectura: navegar, desplazar y leer.

    No escribe en la página: sin clics, sin teclado y sin formularios.
    """

    @property
    def url(self) -> str:
        """URL real de la página, tras redirecciones."""
        ...

    def goto(self, url: str) -> None:
        """Navega a `url` y espera a que la página cargue."""
        ...

    def title(self) -> str:
        """Título real de la página."""
        ...

    def content(self) -> str:
        """HTML actual de la página."""
        ...

    def scroll(self, pixels: int) -> None:
        """Desplaza la página `pixels` hacia abajo."""
        ...


class BrowserSession(Protocol):
    """Abre y cierra la sesión de navegador de una ejecución y entrega su página."""

    def connect(self) -> None: ...

    def close(self) -> None: ...

    def page(self) -> BrowserPage:
        """Entrega la página de la sesión conectada."""
        ...
