"""Localiza la raíz del proyecto, con independencia del directorio de trabajo."""

from pathlib import Path

ROOT_MARKER = "pyproject.toml"


class ProjectRootError(Exception):
    """No se pudo localizar la raíz del proyecto."""

    def __init__(self) -> None:
        super().__init__("No se pudo localizar la raíz del proyecto.")


def find_project_root(start: Path) -> Path:
    """Sube desde `start` hasta el primer directorio con `pyproject.toml`.

    Si no hay ninguno, lanza `ProjectRootError` con un mensaje fijo.
    """
    for folder in (start, *start.parents):
        if (folder / ROOT_MARKER).is_file():
            return folder
    raise ProjectRootError
