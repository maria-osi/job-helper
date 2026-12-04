"""Lee `criteria.yaml` y lo entrega como `Criteria` del dominio.

Solo lee el fichero. Ni el mensaje de error ni los logs llevan valores del
fichero: son datos personales, así que solo se nombran la ruta y los campos.
"""

from pathlib import Path

import yaml
from pydantic import ValidationError

from job_helper.application.criteria_source import CriteriaSource
from job_helper.domain.criteria import Criteria
from job_helper.infrastructure.storage.criteria_schema import CriteriaSchema

DEFAULT_CRITERIA_PATH = "criteria.yaml"


class CriteriaFileError(Exception):
    """Error técnico al leer `criteria.yaml`.

    `reason` es uno de `file_not_found`, `file_unreadable`, `yaml_invalid` y
    `content_invalid`. `field` es el primer campo no válido, con índices de
    lista como `searches[0].modality`, o cadena vacía si no hay campo.
    """

    def __init__(
        self,
        path: Path,
        reason: str,
        message: str,
        field: str = "",
    ) -> None:
        super().__init__(message)
        self.path = path
        self.field = field
        self.reason = reason


def find_criteria(path: str | Path = DEFAULT_CRITERIA_PATH) -> Criteria:
    """Lee, valida y convierte el fichero de criterios en `Criteria`.

    Una ruta relativa se resuelve contra el directorio de trabajo en el momento
    de la llamada. Un fallo de las reglas del dominio sale como `DomainError`,
    sin envolver.
    """
    file_path = Path(path)
    text = _read_text(file_path)
    content = _parse_yaml(file_path, text)
    if not isinstance(content, dict):
        raise CriteriaFileError(
            file_path,
            "content_invalid",
            f"El contenido de {file_path} no es un mapa de claves.",
        )
    try:
        schema = CriteriaSchema.model_validate(content)
    except ValidationError as error:
        fields = _invalid_fields(error)
        raise CriteriaFileError(
            file_path,
            "content_invalid",
            f"El contenido de {file_path} no es válido en: {', '.join(fields)}.",
            field=fields[0],
        ) from error
    return schema.to_domain()


def _read_text(file_path: Path) -> str:
    try:
        return file_path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise CriteriaFileError(
            file_path,
            "file_not_found",
            f"No existe el fichero de criterios {file_path}.",
        ) from error
    except (OSError, UnicodeDecodeError) as error:
        raise CriteriaFileError(
            file_path,
            "file_unreadable",
            f"No se puede leer el fichero de criterios {file_path}.",
        ) from error


def _parse_yaml(file_path: Path, text: str) -> object:
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" (línea {mark.line + 1})" if mark is not None else ""
        raise CriteriaFileError(
            file_path,
            "yaml_invalid",
            f"El YAML de {file_path} no es válido{where}.",
        ) from error


def _invalid_fields(error: ValidationError) -> list[str]:
    """Nombres de campo de los errores, sin repetir y en el orden de Pydantic."""
    fields: list[str] = []
    for item in error.errors():
        name = _field_name(item["loc"])
        if name not in fields:
            fields.append(name)
    return fields


def _field_name(location: tuple[int | str, ...]) -> str:
    name = ""
    for part in location:
        if isinstance(part, int):
            name += f"[{part}]"
        else:
            name += f".{part}" if name else part
    return name


class FileCriteriaSource(CriteriaSource):
    """Entrega los criterios de `criteria.yaml` con `find_criteria`."""

    def __init__(self, path: str | Path = DEFAULT_CRITERIA_PATH) -> None:
        self._path = Path(path)

    def read(self) -> Criteria:
        return find_criteria(self._path)
