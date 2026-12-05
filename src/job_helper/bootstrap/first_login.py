"""Apertura de Chrome para iniciar sesión a mano la primera vez."""

from pathlib import Path

from job_helper.bootstrap.project_root import find_project_root
from job_helper.infrastructure.browser.cdp_connector import PlaywrightCdpConnector
from job_helper.infrastructure.browser.chrome_launcher import (
    SubprocessChromeLauncher,
    find_free_port,
    is_port_free,
)
from job_helper.infrastructure.browser.chrome_session import ChromeSession


def first_login() -> None:
    """Abre Chrome visible con el perfil dedicado para iniciar sesión a mano.

    Las rutas salen de la raíz del proyecto, no del directorio de trabajo.
    Termina cuando la persona cierra Chrome. No automatiza ningún paso.
    """
    root = find_project_root(Path(__file__).resolve())
    session = ChromeSession(
        profile_dir=root / ".job-helper" / "chrome-profile",
        data_dir=root / "data",
        launcher=SubprocessChromeLauncher(),
        connector=PlaywrightCdpConnector(),
        find_port=find_free_port,
        port_is_free=is_port_free,
    )
    session.first_login()
