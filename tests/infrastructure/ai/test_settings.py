"""Ajustes de IA: los errores nombran el campo, nunca el valor."""

from pathlib import Path

import pytest

from job_helper.infrastructure.ai.settings import (
    AiConfigError,
    AiSettings,
    load_ai_settings,
    validate_ai_settings,
)

SECRET = "valor-secreto-123"


def test_load_reads_only_the_mapping_given() -> None:
    settings = load_ai_settings({"OPENCODE_BASE_URL": "https://api.example.com"})

    assert settings.api_base_url == "https://api.example.com"
    assert settings.api_key == ""


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"api_base_url": f"ftp://{SECRET}"}, "OPENCODE_BASE_URL"),
        ({"api_key": "  "}, "OPENCODE_API_KEY"),
        ({"qdrant_url": f"http://{SECRET}.com:6334"}, "qdrant_url"),
        ({"qdrant_url": "http://127.0.0.1"}, "qdrant_url"),
    ],
)
def test_invalid_settings_name_field_not_value(
    tmp_path: Path, changes: dict[str, str], field: str
) -> None:
    values = {"api_base_url": "https://api.example.com", "api_key": SECRET}
    settings = AiSettings(**{**values, **changes})

    with pytest.raises(AiConfigError) as caught:
        validate_ai_settings(settings, tmp_path)

    assert caught.value.field == field
    assert SECRET not in str(caught.value)


def test_api_key_is_not_in_repr() -> None:
    settings = AiSettings(api_base_url="https://api.example.com", api_key=SECRET)

    assert SECRET not in repr(settings)
