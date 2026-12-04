"""`find_offers` y su servicio con un catálogo SQLite temporal y un SDK falso."""

import importlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.application.offer_chat_model_error import OfferChatModelError
from job_helper.bootstrap import (
    FindOffersError,
    build_find_offers_service,
    find_offers,
)
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.errors import domain_error
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.infrastructure.ai import anthropic_client
from job_helper.infrastructure.ai.anthropic_client import TOOL_NAME
from job_helper.infrastructure.ai.anthropic_settings import (
    AnthropicConfigError,
    AnthropicSettings,
)
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog

module = importlib.import_module("job_helper.bootstrap.find_offers")
KEY = "sk-ant-clave-secreta-999"
SENSITIVE = "valor-sensible-ficticio-123"
ENV = {"ANTHROPIC_API_KEY": KEY, "ANTHROPIC_MODEL": "modelo-x"}
SETTINGS = AnthropicSettings(api_key=KEY, model="modelo-x")
SUBSCORES = Subscores(
    stack_fit=80,
    seniority=70,
    modality_and_location=100,
    salary=50,
    company_trust=60,
    company_size=40,
)


class FakeMessages:
    def __init__(self, payloads: list[object]) -> None:
        self.payloads = payloads
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> object:
        self.calls.append(kwargs)
        payload = self.payloads.pop(0)
        block = SimpleNamespace(type="tool_use", name=TOOL_NAME, input=payload)
        return SimpleNamespace(content=[block])


def use_sdk(monkeypatch: pytest.MonkeyPatch, payloads: list[object]) -> FakeMessages:
    messages = FakeMessages(payloads)

    def factory(**_: Any) -> object:
        return SimpleNamespace(messages=messages)

    monkeypatch.setattr(anthropic_client.anthropic, "Anthropic", factory)
    return messages


def offer(
    linkedin_id: str, title: str, total: int, saved_at: datetime, description: str
) -> CatalogedOffer:
    return CatalogedOffer(
        linkedin_id=linkedin_id,
        title=title,
        company=f"Empresa {linkedin_id}",
        url=f"https://example.com/jobs/{linkedin_id}",
        modality=Modality.REMOTE,
        salary=None,
        description=description,
        subscores=SUBSCORES,
        total=total,
        saved_at=saved_at,
    )


def fill_catalog(data_dir: Path) -> None:
    now = datetime.now(UTC)
    catalog = SqliteOfferCatalog(data_dir)
    catalog.save(offer("1", "Automatización", 60, now, "Flujos con N8N y Python."))
    catalog.save(offer("2", "Integraciones", 90, now, "Trabajo con N8N."))
    catalog.save(offer("3", "Backend", 95, now, "Solo Python y SQL."))
    old = now - timedelta(days=120)
    catalog.save(offer("4", "Antigua N8N", 99, old, "Con N8N."))


def test_this_month_with_n8n_end_to_end(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fill_catalog(tmp_path)
    messages = use_sdk(
        monkeypatch,
        [
            {"period": "this_month", "terms": ["N8N"]},
            {
                "summary": "Ofertas remotas de automatización.",
                "reasons": {"2": "Pide N8N"},
            },
        ],
    )

    answer = find_offers(
        environ=ENV, data_dir=tmp_path, question="ofertas de este mes con N8N"
    )

    assert [f.offer.linkedin_id for f in answer.offers] == ["2", "1"]
    assert answer.offers[0].reason == "Pide N8N"
    assert answer.offers[1].reason is None
    assert answer.summary_text == "Ofertas remotas de automatización."
    assert len(messages.calls) == 2


def test_no_matches_does_not_call_writer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fill_catalog(tmp_path)
    messages = use_sdk(monkeypatch, [{"period": "this_month", "terms": ["Rust"]}])

    answer = find_offers(
        environ=ENV, data_dir=tmp_path, question="ofertas de este mes con Rust"
    )

    assert answer.offers == ()
    assert answer.summary_text is None
    assert len(messages.calls) == 1


def test_service_validates_settings_without_network(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    messages = use_sdk(monkeypatch, [])
    with pytest.raises(AnthropicConfigError):
        build_find_offers_service(
            data_dir=tmp_path, anthropic=AnthropicSettings(api_key=" ", model="m")
        )
    assert messages.calls == []
    assert callable(build_find_offers_service(data_dir=tmp_path, anthropic=SETTINGS))
    assert messages.calls == []
    assert not (tmp_path / "offer-catalog.sqlite").exists()


@pytest.mark.parametrize(
    ("environ", "question", "expected"),
    [
        ({"ANTHROPIC_MODEL": "m"}, "hola", "ANTHROPIC_API_KEY"),
        ({"ANTHROPIC_API_KEY": KEY}, "hola", "ANTHROPIC_MODEL"),
        (ENV, "   ", "La pregunta está vacía."),
    ],
)
def test_known_errors_show_fixed_message(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    environ: dict[str, str],
    question: str,
    expected: str,
) -> None:
    use_sdk(monkeypatch, [])
    with pytest.raises(FindOffersError) as info:
        find_offers(environ=environ, data_dir=tmp_path, question=question)
    assert expected in info.value.message
    assert KEY not in info.value.message
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True


def test_invalid_model_output_is_find_offers_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_sdk(monkeypatch, [{"period": "nunca", "terms": []}])
    with pytest.raises(FindOffersError) as info:
        find_offers(environ=ENV, data_dir=tmp_path, question="algo")
    assert "La consulta del modelo no tiene un formato válido." in info.value.message
    assert info.value.__cause__ is None


@pytest.mark.parametrize(
    "error",
    [
        domain_error("query", "invalid"),
        OfferCatalogError("Catálogo no disponible."),
        OfferChatModelError("El modelo no respondió."),
        AnthropicConfigError("ANTHROPIC_API_KEY"),
    ],
)
def test_find_offers_wraps_every_failure_as_find_offers_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, error: Exception
) -> None:
    def boom(**_: Any) -> Any:
        raise error

    monkeypatch.setattr(module, "build_find_offers_service", boom)
    with pytest.raises(FindOffersError) as info:
        find_offers(environ=ENV, data_dir=tmp_path, question="algo")
    assert info.value.message == str(error)
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True


def test_unknown_error_gives_generic_text(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def boom(**_: Any) -> Any:
        raise RuntimeError(SENSITIVE)

    monkeypatch.setattr(module, "build_find_offers_service", boom)
    with pytest.raises(FindOffersError) as info:
        find_offers(environ=ENV, data_dir=tmp_path, question="algo")
    assert info.value.message == module.GENERIC_MESSAGE
    assert SENSITIVE not in str(info.value)
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True
