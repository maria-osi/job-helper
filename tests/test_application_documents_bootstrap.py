"""Montaje del CV y la carta: marcadores del entorno, carpeta personal y errores."""

import dataclasses
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.application_writer import Draft, WriteRequest
from job_helper.bootstrap import (
    PrepareApplicationError,
    list_catalog_offers,
    prepare_application,
    record_correction,
)
from job_helper.bootstrap import application_documents as module
from job_helper.domain.application_document import (
    CvContent,
    EducationEntry,
    ExperienceEntry,
    LetterContent,
    ProjectEntry,
    SkillGroup,
)
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.domain.voice_example import DocumentKind
from job_helper.infrastructure.storage.sqlite_offer_catalog import SqliteOfferCatalog

CRITERIA_EXAMPLE = Path(__file__).resolve().parent.parent / "criteria.example.yaml"
EMAIL, PHONE = "ana@example.test", "600111222"
API_KEY = "clave-ficticia-no-filtrar"
MASTER_CV = "Ana Pérez\nana@example.test\n\n## Experience\nPython since 2020\n"
CV_TEMPLATE = (
    "\\name{Ana Pérez}\n%%EMAIL%% | %%PHONE%%\n%%SUMMARY%%\n%%TECHNICAL_SKILLS%%\n"
    "%%PROJECTS%%\n%%EXPERIENCE%%\n%%EDUCATION%%\n"
)
LETTER_TEMPLATE = (
    "%%CONTACT%%\n%%DATE%%\n%%COMPANY_NAME%% %%JOB_TITLE%%\n%%OPENING%%\n"
    "%%RELEVANCE%%\n%%MOTIVATION%%\n"
)
CV = CvContent(
    summary=("Python since 2020.",),
    skills=(),
    projects=(),
    experience=(),
    education=(),
)
LETTER = LetterContent(
    opening="Hello, I am interested.", relevance="Fits.", motivation="Because."
)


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
        (personal / "master_cv.md").write_text(MASTER_CV, encoding="utf-8")
        (personal / "cv_template.tex").write_text(CV_TEMPLATE, encoding="utf-8")
        (personal / "cover_letter_template.tex").write_text(
            LETTER_TEMPLATE, encoding="utf-8"
        )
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
    folder = tmp_path / "output" / "o1"
    final = (folder / "cv.tex").read_text(encoding="utf-8")
    assert f"{EMAIL} | {PHONE}" in final
    letter = (folder / "cover_letter.tex").read_text(encoding="utf-8")
    assert f"\\href{{mailto:{EMAIL}}}{{{EMAIL}}}" in letter
    draft = (folder / "cv.draft.tex").read_text(encoding="utf-8")
    assert "%%EMAIL%%" in draft
    assert EMAIL not in draft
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
    final = tmp_path / "output" / "o1" / "cv.tex"
    text = final.read_text(encoding="utf-8")
    final.write_text(text.replace("Ana Pérez", "Ana Pérez García"), encoding="utf-8")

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
    assert "%%EMAIL%%" in content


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
    assert "master_cv.md" in message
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


RICH_CV = CvContent(
    summary=("Python since 2020 & APIs.", "Second paragraph with 100% focus."),
    skills=(SkillGroup(label="Languages", items=("Python", "C#", "SQL_dialects")),),
    projects=(
        ProjectEntry(title="Tool_A", note="Open {source}", bullets=("Cut costs $5",)),
    ),
    experience=(
        ExperienceEntry(
            title="Engineer",
            organization="Acme & Co",
            dates="2020 - 2024",
            location="Madrid",
            bullets=("Built APIs", "Wrote tests ~ 90%"),
        ),
    ),
    education=(EducationEntry(title="BSc", dates="2016", bullets=()),),
)
RICH_CV_TEMPLATE = (
    "\\documentclass{article}\n\\begin{document}\n\\name{Ana Pérez}\n"
    "\\href{mailto:%%EMAIL%%}{%%EMAIL%%} | %%PHONE%%\n%%SUMMARY%%\n"
    "%%TECHNICAL_SKILLS%%\n%%PROJECTS%%\n%%EXPERIENCE%%\n%%EDUCATION%%\n"
    "\\end{document}\n"
)
RICH_LETTER_TEMPLATE = (
    "\\documentclass{letter}\n\\begin{document}\n%%CONTACT%%\n%%DATE%%\n"
    "%%COMPANY_NAME%% %%JOB_TITLE%%\n%%OPENING%%\n%%RELEVANCE%%\n"
    "%%MOTIVATION%%\nSincerely, Ana\n\\end{document}\n"
)


def balanced(tex: str) -> bool:
    """Llaves (sin las escapadas) y \\begin/\\end emparejados."""
    plain = re.sub(r"\\[{}\\]", "", tex)
    begins = re.findall(r"\\begin\{(\w+)\}", tex)
    ends = re.findall(r"\\end\{(\w+)\}", tex)
    return plain.count("{") == plain.count("}") and sorted(begins) == sorted(ends)


def test_end_to_end_documents_are_complete_private_and_well_formed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir, output_dir, personal = project(tmp_path)
    (personal / "master_cv.md").write_text(
        MASTER_CV + "Figures 100 5 90 2024 2016 2020 1 2\n", encoding="utf-8"
    )
    (personal / "cv_template.tex").write_text(RICH_CV_TEMPLATE, encoding="utf-8")
    (personal / "cover_letter_template.tex").write_text(
        RICH_LETTER_TEMPLATE, encoding="utf-8"
    )
    rich_letter = LetterContent(
        opening="Hello %%EMAIL%% & team", relevance="R_1 #2", motivation="M {x}"
    )
    monkeypatch.setattr(
        FakeWriter, "write", lambda self, r: Draft(cv=RICH_CV, letter=rich_letter)
    )

    result = prepare_application(
        environ=environ(CV_EMAIL="ana_b%c@example.test"),
        data_dir=data_dir,
        output_dir=output_dir,
        external_id="o1",
    )

    assert result.written
    assert not result.unfilled_placeholders
    folder = output_dir / "o1"
    assert sorted(p.name for p in folder.iterdir()) == [
        "cover_letter.draft.tex",
        "cover_letter.tex",
        "cv.draft.tex",
        "cv.tex",
    ]
    texts = {p.name: p.read_text(encoding="utf-8") for p in folder.iterdir()}
    for name in ("cv.tex", "cover_letter.tex"):
        assert not re.search(r"%%[A-Z_]+%%", texts[name])
    for name, text in texts.items():
        assert balanced(text), name
        if name.endswith(".draft.tex"):
            assert "ana_b" not in text and PHONE not in text
        else:
            assert "ana\\_b\\%c@example.test" in text
    assert "%%EMAIL%%" in texts["cv.draft.tex"]
    assert "%%PHONE%%" in texts["cv.draft.tex"]
    assert "%%CONTACT%%" in texts["cover_letter.draft.tex"]
    assert PHONE in texts["cv.tex"]
    assert "\\role" in texts["cv.tex"]
    assert "Hello %%EMAIL%%" not in texts["cover_letter.tex"]
    assert "Hello \\%\\%EMAIL\\%\\%" in texts["cover_letter.tex"]
