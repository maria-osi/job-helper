"""Lanzador real de Chrome y funciones de puerto local."""

import os
import shutil
import socket
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

LOOPBACK = "127.0.0.1"
_MACOS_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
_LINUX_NAMES = ("google-chrome", "google-chrome-stable")
_WINDOWS_ROOTS = ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
_WINDOWS_SUFFIX = Path("Google") / "Chrome" / "Application" / "chrome.exe"


def find_chrome_executable() -> str:
    """Busca Chrome en las rutas estándar. Lanza `FileNotFoundError` si no está."""
    if sys.platform == "darwin":
        candidates = [_MACOS_PATH]
    elif sys.platform == "win32":
        roots = (os.environ.get(name) for name in _WINDOWS_ROOTS)
        candidates = [str(Path(root) / _WINDOWS_SUFFIX) for root in roots if root]
    else:
        candidates = [shutil.which(name) or "" for name in _LINUX_NAMES]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise FileNotFoundError("Chrome no está instalado en las rutas estándar.")


class SubprocessChromeLauncher:
    """Lanza Chrome como proceso normal, sin ventana de consola ni salida."""

    def launch(self, args: Sequence[str]) -> subprocess.Popen[bytes]:
        return subprocess.Popen(
            [find_chrome_executable(), *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def find_free_port() -> int:
    """Elige un puerto libre de `127.0.0.1` y lo libera."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((LOOPBACK, 0))
        return probe.getsockname()[1]


def is_port_free(port: int) -> bool:
    """Dice si `127.0.0.1:port` se puede enlazar ahora."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((LOOPBACK, port))
        except OSError:
            return False
        return True
