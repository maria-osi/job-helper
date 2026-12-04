"""Ajustes de Claude: los errores nombran la variable, nunca el valor."""

import dataclasses

import pytest

from job_helper.infrastructure.ai.anthropic_settings import (
    AnthropicConfigError,
    AnthropicSettings,
    load_anthropic_settings,
    validate_anthropic_settings,
)

SECRET = "sk-ant-valor-secreto-123"


def test_load_reads_only_the_mapping_given(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "del-entorno")
    monkeypatch.setenv("ANTHROPIC_MODEL", "del-entorno")

    settings = load_anthropic_settings({"ANTHROPIC_MODEL": "modelo-x"})

    assert settings.model == "modelo-x"
    assert settings.api_key == ""


def test_model_has_no_default() -> None:
    assert load_anthropic_settings({}).model == ""
    with pytest.raises(AnthropicConfigError) as info:
        validate_anthropic_settings(
            load_anthropic_settings({"ANTHROPIC_API_KEY": SECRET})
        )
    assert info.value.field == "ANTHROPIC_MODEL"


def test_valid_settings_pass() -> None:
    settings = AnthropicSettings(api_key=SECRET, model="modelo-x")

    validate_anthropic_settings(settings)


@pytest.mark.parametrize(
    ("api_key", "model", "field"),
    [
        ("", "modelo-x", "ANTHROPIC_API_KEY"),
        ("   ", "modelo-x", "ANTHROPIC_API_KEY"),
        (SECRET, "", "ANTHROPIC_MODEL"),
        (SECRET, "  ", "ANTHROPIC_MODEL"),
    ],
)
def test_invalid_settings_name_the_variable_not_the_value(
    api_key: str, model: str, field: str
) -> None:
    settings = AnthropicSettings(api_key=api_key, model=model)

    with pytest.raises(AnthropicConfigError) as info:
        validate_anthropic_settings(settings)

    assert info.value.field == field
    assert field in str(info.value)
    assert SECRET not in str(info.value)
    assert SECRET not in repr(info.value)


def test_api_key_never_shows_in_repr_or_str() -> None:
    settings = AnthropicSettings(api_key=SECRET, model="modelo-x")

    assert SECRET not in repr(settings)
    assert SECRET not in str(settings)
    assert SECRET not in str(dataclasses.asdict(settings)["model"])
