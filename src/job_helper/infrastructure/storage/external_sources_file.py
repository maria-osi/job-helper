"""Lee la selección local de fuentes externas desde `sources.yaml`."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from job_helper.application.external_sources import ExternalSources
from job_helper.infrastructure.storage.external_sources_schema import (
    ExternalSourcesSchema,
)

DEFAULT_SOURCES_PATH = "sources.yaml"


class ExternalSourcesFileError(Exception):
    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"No se puede cargar la configuración de fuentes {path}.")
        self.path = path
        self.reason = reason


def find_external_sources(
    path: str | Path = DEFAULT_SOURCES_PATH,
) -> ExternalSources:
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise ExternalSourcesFileError(file_path, "file_not_found") from error
    except (OSError, UnicodeDecodeError) as error:
        raise ExternalSourcesFileError(file_path, "file_unreadable") from error
    try:
        content = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise ExternalSourcesFileError(file_path, "yaml_invalid") from error
    try:
        schema = ExternalSourcesSchema.model_validate(content)
        return schema.to_application()
    except (ValidationError, ValueError, TypeError) as error:
        raise ExternalSourcesFileError(file_path, "content_invalid") from error
