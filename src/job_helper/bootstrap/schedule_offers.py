"""Montaje del comando que genera el plist de `launchd` de la publicación."""

import argparse
import os
import shlex
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from job_helper.bootstrap.project_root import ProjectRootError, find_project_root
from job_helper.infrastructure.scheduling.launchd_plist import (
    LAUNCHD_LABEL,
    LOG_DIR_NAME,
    LaunchdPlistError,
    build_launchd_plist,
    write_launchd_plist,
)

LAUNCH_AGENTS_DIR = Path("Library") / "LaunchAgents"


def schedule_offers(
    argv: Sequence[str] | None = None,
    *,
    uv_path: str | None = None,
    root: Path | None = None,
    output_dir: Path | None = None,
    uid: int | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """Entry point `job-helper-schedule-offers`: devuelve el código de salida.

    Genera el plist de usuario de `launchd` (10:30, hora local) y lo escribe
    en `~/Library/LaunchAgents/`, o en `--output-dir`. Muestra la ruta antes
    de escribir y no sobrescribe un plist existente sin `--force`. No ejecuta
    `launchctl`: solo muestra los comandos para cargarlo y descargarlo.
    `uv_path`, `root`, `output_dir`, `uid`, `out` y `err` entran por parámetro
    para probarlo sin `launchd`, sin `~/Library` y sin terminal.
    """
    stdout = sys.stdout if out is None else out
    stderr = sys.stderr if err is None else err
    parser = argparse.ArgumentParser(prog="job-helper-schedule-offers")
    parser.add_argument("--force", action="store_true", help="sobrescribe el plist")
    parser.add_argument("--output-dir", type=Path, help="carpeta del plist")
    args = parser.parse_args(argv)
    try:
        found_uv = shutil.which("uv") if uv_path is None else uv_path
        if not found_uv:
            print("No se encontró `uv` en el PATH.", file=stderr)
            return 1
        project = root if root is not None else find_project_root(Path(__file__))
        project = project.resolve()
        folder = output_dir if output_dir is not None else args.output_dir
        if folder is None:
            folder = Path.home() / LAUNCH_AGENTS_DIR
        plist_path = Path(folder) / f"{LAUNCHD_LABEL}.plist"
        log_dir = project / LOG_DIR_NAME
        content = build_launchd_plist(
            uv_path=Path(found_uv).absolute(),
            project_root=project,
        )
        print(f"Escribiendo el plist en {plist_path}", file=stdout)
        write_launchd_plist(plist_path, content, log_dir=log_dir, overwrite=args.force)
    except (ProjectRootError, LaunchdPlistError) as error:
        print(str(error), file=stderr)
        return 1
    domain = f"gui/{os.getuid() if uid is None else uid}"
    quoted = shlex.quote(str(plist_path))
    print("No se ha cargado nada. Para cargarlo:", file=stdout)
    print(f"  launchctl bootstrap {domain} {quoted}", file=stdout)
    print("Para descargarlo:", file=stdout)
    print(f"  launchctl bootout {domain}/{LAUNCHD_LABEL}", file=stdout)
    return 0
