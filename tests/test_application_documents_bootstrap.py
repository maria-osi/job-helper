"""Montaje del CV y la carta: marcadores del entorno, carpeta personal y errores."""

import dataclasses
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from docx import Document

from job_helper.application.application_writer import Draft, WriteRequest
from job_helper.bootstrap import (
    PrepareApplicationError,
    list_catalog_offers,
    prepare_application,
    record_correction,
)
from job_helper.bootstrap import application_documents as module
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.domain.voice_example import DocumentKind
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog

CRITERIA_EXAMPLE = Path(__file__).resolve().parent.parent / "criteria.example.yaml"
EMAIL, PHONE = "ana@example.test", "600111222"
API_KEY = "clave-ficticia-no-filtrar"
CV = ("Ana Pérez", "{EMAIL} · {TELEFONO}", "Python desde 2020")
LETTER = ("Hola, me interesa.", "Escribe a {EMAIL}.")


class FakeWriter:
    requests: list[WriteRequest] = []

    def __init__(self, client: object) -> None:
        pass

    def write(self, request: WriteRequest) -> Draft:
        FakeWriter.requests.append(request)
        return Draft(cv=CV, letter=LETTER)

    def review(self, draft: Draft, request: WriteRequest) -> Draft:
        FakeWriter.requests.append(request)
        return draft


@pytest.fixture(autouse=True)
def fake_model(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeWriter.requests = []
    monkeypatch.setattr(module, "GroqClient", lambda *args: object())
    monkeypatch.setattr(module, "GroqApplicationWriter", FakeWriter)


def environ(**extra: str) -> dict[str, str]:
    base = {
        "AI_API_KEY": API_KEY,
        "AI_CHAT_MODEL": "modelo-x",
        "CV_EMAIL": EMAIL,
        "CV_PHONE": PHONE,
        "PERSONAL_DATA_DIR": "privado",
    }
    base.update(extra)
    return base


def offer() -> CatalogedOffer:
    return CatalogedOffer(
        external_id="o1",
        title="Backend",
        company="Acme",
        url="https://example.test/o1",
        modality=Modality.REMOTE,
        salary=None,
        description="Hacemos X.",
        subscores=Subscores(
            stack_fit=1,
            seniority=1,
            modality_and_location=1,
            salary=1,
            company_trust=1,
            company_size=1,
        ),
        total=6,
        saved_at=datetime(2030, 1, 1, tzinfo=UTC),
    )


def project(tmp_path: Path, with_cv: bool = True) -> tuple[Path, Path, Path]:
    data_dir, output_dir, personal = (
        tmp_path / "data",
        tmp_path / "output",
        tmp_path / "privado",
    )
    personal.mkdir()
    SqliteOfferCatalog(data_dir).save(offer())
    (personal / "profile.md").write_text("# Resumen\nPython.\n", encoding="utf-8")
    if with_cv:
        document = Document()
        for text in CV:
            document.add_paragraph(text)
        document.save(str(personal / "cv.docx"))
    return data_dir, output_dir, personal


def prepare(tmp_path: Path, env: dict[str, str], **kwargs: Any):
    data_dir, output_dir, _ = project(tmp_path, **kwargs)
    return prepare_application(
        environ=env, data_dir=data_dir, output_dir=output_dir, external_id="o1"
    )


def test_marker_values_come_from_env_and_never_reach_the_model(
    tmp_path: Path,
) -> None:
    result = prepare(tmp_path, environ())

    assert result.written
    final = Document(str(tmp_path / "output" / "o1" / "cv.docx"))
    assert final.paragraphs[1].text == f"{EMAIL} · {PHONE}"
    assert FakeWriter.requests
    for request in FakeWriter.requests:
        assert EMAIL not in repr(request)
        assert PHONE not in repr(request)


@pytest.mark.parametrize("variable", ["CV_EMAIL", "CV_PHONE"])
@pytest.mark.parametrize("value", ["", "   "])
def test_missing_marker_value_names_the_variable_and_skips_the_model(
    tmp_path: Path, variable: str, value: str
) -> None:
    with pytest.raises(PrepareApplicationError) as error:
        prepare(tmp_path, environ(**{variable: value}))

    assert variable in error.value.message
    assert error.value.__cause__ is None
    assert FakeWriter.requests == []
    assert not (tmp_path / "output").exists()


def test_personal_data_dir_decides_where_cv_and_pairs_live(tmp_path: Path) -> None:
    prepare(tmp_path, environ())
    final = tmp_path / "output" / "o1" / "cv.docx"
    edited = Document(str(final))
    edited.paragraphs[0].text = "Ana Pérez García"
    edited.save(str(final))

    recorded = record_correction(
        environ=environ(),
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        external_id="o1",
    )

    assert recorded == (DocumentKind.CV,)
    pairs = tmp_path / "privado" / "voice_corrections.jsonl"
    assert pairs.is_file()
    content = pairs.read_text(encoding="utf-8")
    assert "Ana Pérez García" in content
    assert EMAIL not in content
    assert PHONE not in content
    assert "{EMAIL}" in content


def test_record_without_changes_records_nothing(tmp_path: Path) -> None:
    prepare(tmp_path, environ())

    recorded = record_correction(
        environ=environ(),
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        external_id="o1",
    )

    assert recorded == ()
    assert not (tmp_path / "privado" / "voice_corrections.jsonl").exists()


def test_missing_cv_names_the_file_without_secrets(tmp_path: Path) -> None:
    with pytest.raises(PrepareApplicationError) as error:
        prepare(tmp_path, environ(), with_cv=False)

    message = error.value.message
    assert "cv.docx" in message
    for secret in (API_KEY, EMAIL, PHONE):
        assert secret not in message
    assert error.value.__cause__ is None


def test_missing_ai_key_names_the_variable_not_the_value(tmp_path: Path) -> None:
    with pytest.raises(PrepareApplicationError) as error:
        prepare(tmp_path, environ(AI_API_KEY=""))

    assert "AI_API_KEY" in error.value.message
    assert FakeWriter.requests == []


def test_unexpected_errors_are_generic_and_leak_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(self: Any, request: WriteRequest) -> Draft:
        raise RuntimeError(f"{EMAIL} {PHONE} {API_KEY}")

    monkeypatch.setattr(FakeWriter, "write", boom)

    with pytest.raises(PrepareApplicationError) as error:
        prepare(tmp_path, environ())

    assert error.value.message == module.GENERIC_MESSAGE
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__ is True
    for secret in (API_KEY, EMAIL, PHONE):
        assert secret not in str(error.value)


def test_record_errors_are_safe_when_files_are_missing(tmp_path: Path) -> None:
    with pytest.raises(PrepareApplicationError) as error:
        record_correction(
            environ=environ(),
            data_dir=tmp_path / "data",
            output_dir=tmp_path / "output",
            external_id="o1",
        )

    for secret in (API_KEY, EMAIL, PHONE):
        assert secret not in error.value.message
    assert error.value.__cause__ is None


def fit_offer(external_id: str, total: int) -> CatalogedOffer:
    return dataclasses.replace(offer(), external_id=external_id, total=total)


def catalog_with_criteria(tmp_path: Path, threshold: int = 70) -> Path:
    data_dir, personal = tmp_path / "data", tmp_path / "privado"
    personal.mkdir()
    catalog = SqliteOfferCatalog(data_dir)
    for external_id, total in (("low", 69), ("equal", 70), ("high", 90), ("mid", 80)):
        catalog.save(fit_offer(external_id, total))
    write_criteria(personal, threshold)
    return data_dir


def write_criteria(personal: Path, threshold: int) -> None:
    text = CRITERIA_EXAMPLE.read_text(encoding="utf-8")
    text = text.replace("fit_threshold: 70", f"fit_threshold: {threshold}")
    (personal / "criteria.yaml").write_text(text, encoding="utf-8")


def listed(env: dict[str, str], data_dir: Path) -> list[str]:
    return [o.external_id for o in list_catalog_offers(environ=env, data_dir=data_dir)]


def test_list_catalog_offers_keeps_only_fit_offers(tmp_path: Path) -> None:
    data_dir = catalog_with_criteria(tmp_path)

    assert listed(environ(), data_dir) == ["high", "mid", "equal"]


def test_list_catalog_offers_returns_empty_below_threshold(tmp_path: Path) -> None:
    data_dir = catalog_with_criteria(tmp_path, threshold=95)

    assert list_catalog_offers(environ=environ(), data_dir=data_dir) == ()


def test_list_catalog_offers_follows_the_criteria_threshold(tmp_path: Path) -> None:
    data_dir = catalog_with_criteria(tmp_path, threshold=70)
    assert listed(environ(), data_dir) == ["high", "mid", "equal"]

    write_criteria(tmp_path / "privado", 85)

    assert listed(environ(), data_dir) == ["high"]


def test_list_catalog_offers_without_catalog_returns_empty(tmp_path: Path) -> None:
    (tmp_path / "privado").mkdir()
    write_criteria(tmp_path / "privado", 70)

    assert list_catalog_offers(environ=environ(), data_dir=tmp_path / "vacio") == ()


def test_list_catalog_offers_wraps_missing_criteria(tmp_path: Path) -> None:
    data_dir = catalog_with_criteria(tmp_path)
    (tmp_path / "privado" / "criteria.yaml").unlink()

    with pytest.raises(PrepareApplicationError) as error:
        list_catalog_offers(environ=environ(), data_dir=data_dir)

    assert "criteria.yaml" in error.value.message
    assert error.value.message != module.GENERIC_MESSAGE
    assert error.value.__cause__ is None


def test_list_catalog_offers_wraps_criteria_errors(tmp_path: Path) -> None:
    data_dir = catalog_with_criteria(tmp_path)
    secret = "valor-personal-no-filtrar"
    (tmp_path / "privado" / "criteria.yaml").write_text(
        f"limits:\n  fit_threshold: {secret}\n", encoding="utf-8"
    )

    with pytest.raises(PrepareApplicationError) as error:
        list_catalog_offers(environ=environ(), data_dir=data_dir)

    assert error.value.message != module.GENERIC_MESSAGE
    assert secret not in error.value.message
    assert error.value.__cause__ is None
