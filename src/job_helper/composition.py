"""Raíz de composición: aquí se montan las dependencias concretas."""

from job_helper.infrastructure.browser.cdp_connector import PlaywrightCdpConnector
from job_helper.infrastructure.browser.chrome_launcher import (
    SubprocessChromeLauncher,
    find_free_port,
    is_port_free,
)
from job_helper.infrastructure.browser.chrome_session import ChromeSession


def first_login() -> None:
    """Abre Chrome visible con el perfil dedicado para iniciar sesión a mano.

    Termina cuando la persona cierra Chrome. No automatiza ningún paso.
    """
    session = ChromeSession(
        launcher=SubprocessChromeLauncher(),
        connector=PlaywrightCdpConnector(),
        find_port=find_free_port,
        port_is_free=is_port_free,
    )
    session.first_login()
