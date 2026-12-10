"""Puertos de la sesión de navegador y de la página que entrega."""

from typing import Protocol, runtime_checkable


class BrowserPage(Protocol):
    """Página de navegador: navegar, desplazar, leer y buscar.

    Solo escribe en el cuadro de búsqueda: sin clics sobre ofertas ni
    formularios.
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

    def frame_urls(self) -> tuple[str, ...]:
        """URLs de los iframes visibles de la página, sin el marco principal."""
        ...

    def clear_search(self) -> None:
        """Vacía el cuadro de búsqueda."""
        ...

    def type_character(self, character: str) -> None:
        """Escribe `character` en el cuadro de búsqueda."""
        ...

    def submit_search(self) -> None:
        """Envía la búsqueda y espera a que carguen los resultados."""
        ...


class BrowserSession(Protocol):
    """Abre y cierra la sesión de navegador de una ejecución y entrega su página."""

    def connect(self) -> None: ...

    def close(self) -> None: ...

    def page(self) -> BrowserPage:
        """Entrega la página de la sesión conectada."""
        ...


@runtime_checkable
class KeepOpenSession(BrowserSession, Protocol):
    """Sesión que puede soltarse sin cerrar el navegador."""

    def keep_open(self) -> None:
        """Suelta la conexión y deja el navegador abierto en su página actual."""
        ...
