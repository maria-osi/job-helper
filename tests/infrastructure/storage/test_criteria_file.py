"""Carga de `criteria.yaml` desde disco: mapeo al dominio y errores técnicos.

Los ficheros son reales y viven en `tmp_path`; no hay dobles. El documento de
partida lo escribe el propio test y cumple el contrato de la spec.
"""

import os
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from job_helper.domain.criteria import CompanySize
from job_helper.domain.errors import DomainError, Kind
from job_helper.domain.modality import Modality
from job_helper.infrastructure.storage.criteria_file import (
    CriteriaFileError,
    find_criteria,
)

EXAMPLE_TEMPLATE = Path(__file__).resolve().parents[3] / "criteria.example.yaml"
TRUST_SIGNALS = [
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
]


@pytest.fixture
def document() -> dict[str, Any]:
    """Documento válido de partida; cada test recibe una copia nueva."""
    return {
        "accepted_languages": ["inglés", "español", "ruso"],
        "must_mention": ["IA", "machine learning"],
        "searches": [
            {
                "roles": ["desarrollador backend"],
                "locations": ["Madrid"],
                "modality": ["remote", "hybrid"],
                "posted_within": "f_TPR=r86400",
            }
        ],
        "limits": {
            "max_searches": 3,
            "max_offers_opened": 30,
            "max_profiles_visited": 3,
            "fit_threshold": 70,
        },
        "preferences": {
            "locations": ["Madrid"],
            "salary": {"minimum": 36000, "desired": 50000},
            "modality": "remote",
            "desired_seniority": "mid",
            "company_size": [
                {"minimum": 11, "maximum": 50},
                {"minimum": 51, "maximum": 200},
            ],
            "company_trust_signals": list(TRUST_SIGNALS),
        },
        "exclusions": {
            "title_words": ["prácticas"],
            "description_words": ["sin remunerar"],
            "technologies": ["cobol"],
            "required_languages": [],
            "seniority": ["director"],
            "companies": ["Ejemplo Selección S.A."],
            "sectors": ["juego de azar"],
            "contract_types": ["autónomo"],
        },
        "rubric": {
            "stack_fit": 30,
            "seniority": 15,
            "modality_and_location": 15,
            "salary": 15,
            "company_trust": 15,
            "company_size": 10,
        },
        "rules": {
            "missing_salary_does_not_penalize": True,
            "company_trust_signals": list(TRUST_SIGNALS),
        },
    }


def write_document(path: Path, content: dict[str, Any]) -> Path:
    path.write_text(
        yaml.safe_dump(content, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return path


def load_error(path: Path) -> CriteriaFileError:
    with pytest.raises(CriteriaFileError) as caught:
        find_criteria(path)
    return caught.value


def test_example_template_loads_into_criteria() -> None:
    criteria = find_criteria(EXAMPLE_TEMPLATE)

    assert criteria.accepted_languages == ("inglés", "español", "ruso")
    assert criteria.exclusions.required_languages == ()
    search = criteria.searches[0]
    assert search.roles == ("desarrollador backend",)
    assert search.locations == ("Madrid",)
    assert search.modalities == (Modality.REMOTE, Modality.HYBRID)
    assert search.posted_within == "f_TPR=r86400"
    limits = criteria.limits
    assert limits.max_searches == 3
    assert limits.max_offers_opened == 30
    assert limits.max_profiles_visited == 3
    assert limits.fit_threshold == 70
    rubric = criteria.rubric
    assert rubric.stack_fit == 30
    assert rubric.seniority == 15
    assert rubric.modality_and_location == 15
    assert rubric.salary == 15
    assert rubric.company_trust == 15
    assert rubric.company_size == 10
    assert criteria.preferences.modality == Modality.REMOTE
    assert criteria.preferences.company_size == (
        CompanySize(minimum=11, maximum=50),
        CompanySize(minimum=51, maximum=200),
    )


def test_default_path_reads_criteria_yaml_from_working_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    document: dict[str, Any],
) -> None:
    document["accepted_languages"] = ["francés"]
    write_document(tmp_path / "criteria.yaml", document)
    monkeypatch.chdir(tmp_path)

    criteria = find_criteria()

    assert criteria.accepted_languages == ("francés",)
    assert criteria.searches[0].roles == ("desarrollador backend",)


def test_explicit_relative_path_is_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    document: dict[str, Any],
) -> None:
    (tmp_path / "otros").mkdir()
    document["accepted_languages"] = ["italiano"]
    write_document(tmp_path / "otros" / "mis_criterios.yaml", document)
    monkeypatch.chdir(tmp_path)

    criteria = find_criteria("otros/mis_criterios.yaml")

    assert criteria.accepted_languages == ("italiano",)


def test_search_modality_text_maps_to_one_modality(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["searches"][0]["modality"] = "hybrid"

    criteria = find_criteria(write_document(tmp_path / "c.yaml", document))

    assert criteria.searches[0].modalities == (Modality.HYBRID,)


def test_search_modality_list_keeps_order(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["searches"][0]["modality"] = ["onsite", "remote"]

    criteria = find_criteria(write_document(tmp_path / "c.yaml", document))

    assert criteria.searches[0].modalities == (Modality.ONSITE, Modality.REMOTE)


def test_preferences_modality_stays_single(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["preferences"]["modality"] = "onsite"

    criteria = find_criteria(write_document(tmp_path / "c.yaml", document))

    assert criteria.preferences.modality == Modality.ONSITE


def test_empty_exclusion_list_is_valid(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["exclusions"]["required_languages"] = []

    criteria = find_criteria(write_document(tmp_path / "c.yaml", document))

    assert criteria.exclusions.required_languages == ()


def test_rubric_weights_error_is_domain_error(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["rubric"]["company_size"] = 9
    path = write_document(tmp_path / "c.yaml", document)

    with pytest.raises(DomainError) as caught:
        find_criteria(path)

    assert not isinstance(caught.value, CriteriaFileError)
    assert caught.value.code == "rubric.weights_sum"
    assert caught.value.kind == Kind.VALIDATION


def test_missing_file_raises_file_not_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    error = load_error(Path("no_existe.yaml"))

    assert error.reason == "file_not_found"
    assert error.path == Path("no_existe.yaml")
    assert error.field == ""


def test_directory_raises_file_unreadable(tmp_path: Path) -> None:
    error = load_error(tmp_path)

    assert error.reason == "file_unreadable"
    assert error.path == tmp_path


def test_non_utf8_file_raises_file_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "c.yaml"
    path.write_bytes(b"\xff\xfe\x00")

    error = load_error(path)

    assert error.reason == "file_unreadable"
    assert error.path == path


def test_broken_yaml_raises_yaml_invalid(tmp_path: Path) -> None:
    path = tmp_path / "c.yaml"
    path.write_text("searches: [", encoding="utf-8")

    error = load_error(path)

    assert error.reason == "yaml_invalid"
    assert error.path == path


def test_unsafe_yaml_tag_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "c.yaml"
    path.write_text("searches: !!python/object/apply:os.getcwd []", encoding="utf-8")
    calls: list[str] = []
    real_getcwd = os.getcwd

    def spy() -> str:
        calls.append("getcwd")
        return real_getcwd()

    monkeypatch.setattr(os, "getcwd", spy)

    error = load_error(path)

    assert error.reason == "yaml_invalid"
    assert calls == []


@pytest.mark.parametrize("content", ["", "- a"], ids=["empty", "list"])
def test_non_mapping_root_raises_content_invalid(tmp_path: Path, content: str) -> None:
    path = tmp_path / "c.yaml"
    path.write_text(content, encoding="utf-8")

    error = load_error(path)

    assert error.reason == "content_invalid"
    assert error.field == ""


def test_missing_accepted_languages_names_field(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    del document["accepted_languages"]

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.reason == "content_invalid"
    assert error.field == "accepted_languages"


def test_missing_nested_field_names_indexed_path(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    del document["searches"][0]["posted_within"]

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.reason == "content_invalid"
    assert error.field == "searches[0].posted_within"


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("limits", "max_searches", "tres"),
        ("limits", "fit_threshold", "70"),
        ("rules", "missing_salary_does_not_penalize", "sí"),
    ],
)
def test_wrong_type_names_field(
    tmp_path: Path,
    document: dict[str, Any],
    section: str,
    key: str,
    value: str,
) -> None:
    document[section][key] = value

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.reason == "content_invalid"
    assert error.field == f"{section}.{key}"


@pytest.mark.parametrize(
    ("section", "value", "field"),
    [
        ("search", "remoto", "searches[0].modality"),
        ("search", ["remote", 3], "searches[0].modality"),
        ("search", [], "searches[0].modality"),
        ("preferences", ["remote", "hybrid"], "preferences.modality"),
    ],
    ids=["unknown", "wrong_item", "empty_list", "preferences_list"],
)
def test_invalid_modality_names_field(
    tmp_path: Path,
    document: dict[str, Any],
    section: str,
    value: Any,
    field: str,
) -> None:
    if section == "search":
        document["searches"][0]["modality"] = value
    else:
        document["preferences"]["modality"] = value

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.reason == "content_invalid"
    assert error.field == field


def test_unknown_key_is_rejected(tmp_path: Path, document: dict[str, Any]) -> None:
    document["idiomas"] = ["español"]

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.reason == "content_invalid"
    assert error.field == "idiomas"


def test_several_invalid_fields_are_all_named(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["limits"]["max_searches"] = "tres"
    document["rubric"]["salary"] = "mucho"

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.field == "limits.max_searches"
    assert str(error).count("limits.max_searches") == 1
    assert str(error).count("rubric.salary") == 1


def test_error_message_does_not_include_file_values(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["limits"]["max_searches"] = "valor-privado-123"
    path = write_document(tmp_path / "c.yaml", document)

    error = load_error(path)

    assert "valor-privado-123" not in str(error)
    assert "limits.max_searches" in str(error)
    assert str(path) in str(error)


def test_error_keeps_cause(tmp_path: Path, document: dict[str, Any]) -> None:
    broken = tmp_path / "broken.yaml"
    broken.write_text("searches: [", encoding="utf-8")
    document["limits"]["max_searches"] = "tres"
    wrong_type = write_document(tmp_path / "wrong_type.yaml", document)

    assert isinstance(load_error(tmp_path / "ausente.yaml").__cause__, OSError)
    assert isinstance(load_error(broken).__cause__, yaml.YAMLError)
    assert isinstance(load_error(wrong_type).__cause__, ValidationError)


def test_desired_seniority_required(tmp_path: Path, document: dict[str, Any]) -> None:
    del document["preferences"]["desired_seniority"]

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.reason == "content_invalid"
    assert error.field == "preferences.desired_seniority"


def test_example_template_loads_with_desired_seniority() -> None:
    criteria = find_criteria(EXAMPLE_TEMPLATE)

    assert criteria.preferences.desired_seniority.value == "mid"


def test_must_mention_is_required_and_read(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    criteria = find_criteria(write_document(tmp_path / "c.yaml", document))
    assert criteria.must_mention == ("IA", "machine learning")

    del document["must_mention"]
    error = load_error(write_document(tmp_path / "missing.yaml", document))
    assert error.reason == "content_invalid"
    assert error.field == "must_mention"


def test_must_mention_empty_list_is_valid(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    document["must_mention"] = []

    criteria = find_criteria(write_document(tmp_path / "c.yaml", document))

    assert criteria.must_mention == ()


@pytest.mark.parametrize(
    "value",
    ["IA", [1, 2], ["IA", {"a": "b"}], None],
    ids=["text", "numbers", "mapping_item", "null"],
)
def test_must_mention_wrong_type_names_field_without_values(
    tmp_path: Path, document: dict[str, Any], value: Any
) -> None:
    document["must_mention"] = value

    error = load_error(write_document(tmp_path / "c.yaml", document))

    assert error.reason == "content_invalid"
    assert error.field.startswith("must_mention")
    assert "machine learning" not in str(error)
    if isinstance(value, str):
        assert f"'{value}'" not in str(error)
