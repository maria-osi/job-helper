"""Sesión de Chrome con un perfil dedicado, sin automatización visible.

Lanza Chrome como proceso normal y conecta con el protocolo de depuración.
En LinkedIn solo escribe las palabras de la búsqueda en el cuadro de búsqueda y
la envía; el resto es lectura. Los fallos salen como `ChromeSessionError`, cuyo
mensaje no lleva la ruta del perfil, la cookie, las palabras buscadas ni
detalles internos.
"""

import errno
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

from job_helper.application.browser_session import (
    BrowserPage,
    KeepOpenSession,
)
from job_helper.infrastructure.browser.pause import pause

LINKEDIN_URL = "https://www.linkedin.com"
SESSION_COOKIE = "li_at"
TERMINATE_TIMEOUT = 5.0

_MESSAGES = {
    "chrome_not_found": "No se pudo lanzar Chrome: ¿está instalado?",
    "process_exited": "Chrome terminó nada más arrancar.",
    "port_unavailable": "No se encontró un puerto libre para Chrome.",
    "cdp_failed": "No se pudo conectar con Chrome.",
    "event_loop": (
        "Playwright no puede arrancar con un bucle asyncio en marcha en este hilo."
    ),
    "webdriver_detected": "Chrome se anuncia como automatizado (navigator.webdriver).",
    "session_missing": (
        "No hay sesión de LinkedIn en el perfil dedicado: "
        "usa el modo «primer login» (job-helper-first-login)."
    ),
    "search_failed": "No se pudo escribir o enviar la búsqueda en LinkedIn.",
}


class ChromeSessionError(Exception):
    """Error técnico de la sesión de Chrome.

    `reason` es uno de `chrome_not_found`, `process_exited`,
    `port_unavailable`, `cdp_failed`, `event_loop`, `webdriver_detected`,
    `session_missing` y `search_failed`. La causa original, si la hay, va en
    `__cause__`; `search_failed` no la conserva porque puede llevar HTML de la
    página y las palabras buscadas.
    """

    def __init__(self, reason: str) -> None:
        super().__init__(_MESSAGES[reason])
        self.reason = reason


class ChromeProcess(Protocol):
    """El proceso de Chrome lanzado (`subprocess.Popen` lo cumple)."""

    def poll(self) -> int | None: ...

    def terminate(self) -> None: ...

    def kill(self) -> None: ...

    def wait(self, timeout: float | None = None) -> int: ...


class ChromeLauncher(Protocol):
    """Lanza el ejecutable de Chrome con los argumentos dados.

    Si no encuentra Chrome o no puede lanzarlo, lanza `OSError`.
    """

    def launch(self, args: Sequence[str]) -> ChromeProcess: ...


class CdpConnection(Protocol):
    """La conexión abierta con Chrome y su contexto por defecto."""

    def cookies(self, url: str) -> Sequence[Mapping[str, Any]]: ...

    def is_webdriver(self) -> bool: ...

    def page(self) -> BrowserPage: ...

    def detach(self) -> None: ...

    def close(self) -> None: ...


class CdpConnector(Protocol):
    """Conecta con el protocolo de depuración de Chrome en `127.0.0.1:port`."""

    def connect(self, port: int) -> CdpConnection: ...


class ChromeSession(KeepOpenSession):
    """Sesión de Chrome: `connect`, `close` y el modo manual `first_login`.

    El lanzador, el conector y las funciones de puerto se inyectan para
    sustituirlos en los tests. `connect` espera hasta `ready_polls` veces,
    con `poll_interval` segundos entre una y otra, a que Chrome acepte la
    conexión. `profile_dir` y `data_dir` los entrega la raíz de composición:
    no hay valores por defecto relativos al directorio de trabajo.
    """

    def __init__(
        self,
        *,
        launcher: ChromeLauncher,
        connector: CdpConnector,
        find_port: Callable[[], int],
        port_is_free: Callable[[int], bool],
        profile_dir: Path,
        data_dir: Path,
        max_attempts: int = 3,
        ready_polls: int = 50,
        poll_interval: float = 0.2,
        wait: Callable[[float], None] = pause,
    ) -> None:
        self._launcher = launcher
        self._connector = connector
        self._find_port = find_port
        self._port_is_free = port_is_free
        self._profile_dir = profile_dir
        self._port_file = data_dir / "chrome-port"
        self._max_attempts = max_attempts
        self._ready_polls = ready_polls
        self._poll_interval = poll_interval
        self._wait = wait
        self._process: ChromeProcess | None = None
        self._connection: CdpConnection | None = None

    def connect(self) -> None:
        """Lanza Chrome, conecta y comprueba `webdriver` y la cookie `li_at`.

        Ante cualquier fallo deja Chrome terminado y `data/chrome-port`
        borrado antes de relanzar el error.
        """
        if self._process is not None or self._connection is not None:
            raise RuntimeError("La sesión de Chrome ya está conectada.")
        try:
            self._open()
        except BaseException as error:
            try:
                self.close()
            except Exception as close_error:
                error.add_note(f"close() también falló: {type(close_error).__name__}")
            raise

    def page(self) -> BrowserPage:
        """Entrega la página de la conexión abierta.

        Lanza `RuntimeError` si la sesión no está conectada.
        """
        if self._connection is None:
            raise RuntimeError("La sesión de Chrome no está conectada.")
        return self._connection.page()

    def first_login(self) -> None:
        """Abre Chrome visible con el mismo perfil y espera a que se cierre.

        No usa puerto de depuración, no arranca Playwright y no toca `data/`.
        """
        process = self._launch([self._profile_arg()])
        process.wait()

    def close(self) -> None:
        """Termina Chrome, suelta la conexión y borra `data/chrome-port`.

        Es idempotente. Intenta los tres pasos aunque uno falle y propaga el
        primer fallo al final.
        """
        process, connection = self._process, self._connection
        self._process = None
        self._connection = None
        steps = (
            lambda: self._terminate(process),
            lambda: self._release(connection),
            lambda: self._port_file.unlink(missing_ok=True),
        )
        first_error: Exception | None = None
        for step in steps:
            try:
                step()
            except Exception as error:
                if first_error is None:
                    first_error = error
        if first_error is not None:
            raise first_error

    def keep_open(self) -> None:
        """Suelta la conexión y borra `data/chrome-port`; Chrome sigue abierto.

        No termina el proceso. Es idempotente y no falla sin sesión. Intenta
        los dos pasos aunque uno falle y propaga el primer fallo al final.
        """
        connection = self._connection
        self._process = None
        self._connection = None
        steps = (
            lambda: connection.detach() if connection is not None else None,
            lambda: self._port_file.unlink(missing_ok=True),
        )
        first_error: Exception | None = None
        for step in steps:
            try:
                step()
            except Exception as error:
                if first_error is None:
                    first_error = error
        if first_error is not None:
            raise first_error

    def _open(self) -> None:
        self._port_file.parent.mkdir(parents=True, exist_ok=True)
        port = self._start_chrome()
        self._port_file.write_text(str(port), encoding="utf-8")
        self._check_session()

    def _start_chrome(self) -> int:
        for _ in range(self._max_attempts):
            port = self._find_port()
            if not self._port_is_free(port):
                continue
            args = [f"--remote-debugging-port={port}", self._profile_arg()]
            self._process = self._launch(args)
            connection = self._attach(self._process, port)
            if connection is not None:
                self._connection = connection
                return port
        cause = OSError(errno.EADDRINUSE, "Puerto ocupado")
        raise ChromeSessionError("port_unavailable") from cause

    def _attach(self, process: ChromeProcess, port: int) -> CdpConnection | None:
        """Conecta con Chrome o devuelve `None` si el puerto lo ocupó otro."""
        last_error: Exception | None = None
        for _ in range(self._ready_polls):
            exit_code = process.poll()
            if exit_code is not None:
                if self._port_is_free(port):
                    cause = last_error or ChildProcessError("Chrome terminó")
                    raise ChromeSessionError("process_exited") from cause
                self._process = None
                return None
            try:
                return self._connector.connect(port)
            except ChromeSessionError:
                raise
            except Exception as error:
                last_error = error
                self._wait(self._poll_interval)
        raise ChromeSessionError("cdp_failed") from last_error

    def _check_session(self) -> None:
        connection = self._connection
        assert connection is not None
        try:
            webdriver = connection.is_webdriver()
        except Exception as error:
            raise ChromeSessionError("cdp_failed") from error
        if webdriver:
            raise ChromeSessionError("webdriver_detected")
        try:
            cookies = connection.cookies(LINKEDIN_URL)
        except Exception as error:
            raise ChromeSessionError("cdp_failed") from error
        if not any(cookie.get("name") == SESSION_COOKIE for cookie in cookies):
            raise ChromeSessionError("session_missing")

    def _launch(self, args: Sequence[str]) -> ChromeProcess:
        try:
            return self._launcher.launch(args)
        except OSError as error:
            raise ChromeSessionError("chrome_not_found") from error

    def _profile_arg(self) -> str:
        return f"--user-data-dir={self._profile_dir}"

    @staticmethod
    def _terminate(process: ChromeProcess | None) -> None:
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=TERMINATE_TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    @staticmethod
    def _release(connection: CdpConnection | None) -> None:
        if connection is not None:
            connection.close()
