"""Ajustes de IA: los errores nombran el campo, nunca el valor."""

from pathlib import Path

import pytest

from job_helper.infrastructure.ai.settings import (
    AiConfigError,
    AiSettings,
    load_ai_settings,
    validate_ai_settings,
    validate_groq_settings,
)

SECRET = "valor-secreto-123"


VALID = {"api_key": SECRET, "chat_model": "modelo-x"}


def test_load_reads_only_the_mapping_given(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_API_KEY", "del-entorno")
    monkeypatch.setenv("AI_CHAT_MODEL", "del-entorno")

    settings = load_ai_settings({"AI_CHAT_MODEL": "modelo-x"})

    assert settings.chat_model == "modelo-x"
    assert settings.api_key == ""


def test_chat_model_has_no_default_and_base_url_is_gone() -> None:
    settings = load_ai_settings({"AI_BASE_URL": "https://intruso.example.com"})

    assert settings.chat_model == ""
    assert "intruso" not in repr(settings)
    assert not hasattr(settings, "api_base_url")


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"api_key": ""}, "AI_API_KEY"),
        ({"api_key": "  "}, "AI_API_KEY"),
        ({"chat_model": ""}, "AI_CHAT_MODEL"),
        ({"chat_model": "  "}, "AI_CHAT_MODEL"),
        ({"qdrant_url": f"http://{SECRET}.com:6334"}, "qdrant_url"),
        ({"qdrant_url": "http://127.0.0.1"}, "qdrant_url"),
        ({"ollama_url": f"http://{SECRET}.com:11434/v1"}, "ollama_url"),
        ({"ollama_url": "http://127.0.0.1/v1"}, "ollama_url"),
    ],
)
def test_invalid_settings_name_field_not_value(
    tmp_path: Path, changes: dict[str, str], field: str
) -> None:
    settings = AiSettings(**{**VALID, **changes})

    with pytest.raises(AiConfigError) as caught:
        validate_ai_settings(settings, tmp_path)

    assert caught.value.field == field
    assert field in str(caught.value)
    assert SECRET not in str(caught.value)
    assert SECRET not in repr(caught.value)


def test_groq_validation_does_not_need_local_services() -> None:
    settings = AiSettings(**VALID, qdrant_url="no-es-url", ollama_url="no-es-url")

    validate_groq_settings(settings)


def test_default_ollama_url_is_valid_loopback(tmp_path: Path) -> None:
    settings = load_ai_settings({"AI_API_KEY": SECRET, "AI_CHAT_MODEL": "modelo-x"})

    assert settings.ollama_url == "http://127.0.0.1:11434/v1"
    validate_ai_settings(settings, tmp_path)


def test_api_key_is_not_in_repr() -> None:
    settings = AiSettings(**VALID)

    assert SECRET not in repr(settings)
    assert SECRET not in str(settings)
