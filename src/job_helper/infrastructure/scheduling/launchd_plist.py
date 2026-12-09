"""Generación y escritura del plist de usuario de `launchd`.

Programa `job-helper-publish-offers` cada día. No ejecuta `launchctl`: la
carga y la descarga del agente las hace la persona.
"""

import plistlib
import re
from pathlib import Path

LAUNCHD_LABEL = "com.job-helper.publish-offers"
# Segmentos de letras, dígitos, `_` o `-` separados por puntos. Se usa con
# `fullmatch`, así que no admite `/`, espacios, saltos de línea ni vacío.
LABEL_PATTERN = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*")
MAX_HOUR = 23
MAX_MINUTE = 59
ENTRY_POINT = "job-helper-publish-offers"
ENV_FILE = ".env"
DEFAULT_HOUR = 10
DEFAULT_MINUTE = 30
LOG_DIR_NAME = "data"
STDOUT_LOG_NAME = "publish-offers.out.log"
STDERR_LOG_NAME = "publish-offers.err.log"


class LaunchdPlistError(Exception):
    """Valor no válido para el plist o fichero que no se puede escribir."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


def _is_in_range(value: object, maximum: int) -> bool:
    """Entero (no `bool`) entre 0 y `maximum`; el tipo va antes que el rango."""
    return (
        isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= maximum
    )


def build_launchd_plist(
    *,
    label: str = LAUNCHD_LABEL,
    uv_path: Path,
    project_root: Path,
    hour: int = DEFAULT_HOUR,
    minute: int = DEFAULT_MINUTE,
    log_dir: Path | None = None,
) -> str:
    """Construye el XML del plist con `plistlib`; no hace entrada/salida.

    Ejecuta `<uv_path> run --env-file .env job-helper-publish-offers` en
    `project_root`. `uv run --env-file .env` lee el `.env` de ese directorio:
    el token no entra en el plist, no hay `EnvironmentVariables` y no se
    depende del `PATH` del usuario (la ruta de `uv` es absoluta).

    `StartCalendarInterval` usa la hora local del Mac (la de Madrid, para la
    persona). Si el Mac duerme a esa hora, `launchd` lanza el trabajo al
    despertar. Las salidas van a `log_dir` (por defecto `<project_root>/data`,
    no versionada) y solo llevan recuentos y errores fijos del entry point.

    Los argumentos van como elementos de lista, así que las rutas con
    espacios no necesitan comillas. Lanza `LaunchdPlistError`, con mensaje fijo
    que no incluye el valor recibido, si la etiqueta no cumple `LABEL_PATTERN`,
    una ruta no es absoluta, o la hora o el minuto no son enteros (no `bool`)
    dentro de rango. El tipo se comprueba antes que el rango.
    """
    if not isinstance(label, str) or LABEL_PATTERN.fullmatch(label) is None:
        raise LaunchdPlistError("La etiqueta del plist no es válida.")
    logs = project_root / LOG_DIR_NAME if log_dir is None else log_dir
    for path in (uv_path, project_root, logs):
        if not path.is_absolute():
            raise LaunchdPlistError("Las rutas del plist deben ser absolutas.")
    if not _is_in_range(hour, MAX_HOUR) or not _is_in_range(minute, MAX_MINUTE):
        raise LaunchdPlistError("La hora del plist no es válida.")
    content = {
        "Label": label,
        "ProgramArguments": [
            str(uv_path),
            "run",
            "--env-file",
            ENV_FILE,
            ENTRY_POINT,
        ],
        "WorkingDirectory": str(project_root),
        "StartCalendarInterval": {"Hour": hour, "Minute": minute},
        "StandardOutPath": str(logs / STDOUT_LOG_NAME),
        "StandardErrorPath": str(logs / STDERR_LOG_NAME),
    }
    return plistlib.dumps(content).decode("utf-8")


def write_launchd_plist(
    plist_path: Path,
    content: str,
    *,
    log_dir: Path,
    overwrite: bool = False,
) -> None:
    """Escribe el plist y crea la carpeta de logs, que `launchd` no crea.

    Si `plist_path` existe y `overwrite` es falso, lanza `LaunchdPlistError`
    sin tocar nada.
    """
    if plist_path.exists() and not overwrite:
        raise LaunchdPlistError("El plist ya existe; usa --force para sobrescribirlo.")
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        plist_path.parent.mkdir(parents=True, exist_ok=True)
        plist_path.write_text(content, encoding="utf-8")
    except OSError:
        raise LaunchdPlistError("No se pudo escribir el plist.") from None
