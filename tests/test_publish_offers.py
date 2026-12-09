"""`publish_offers` y sus ajustes, con entorno, raíz, fábrica y salidas inyectados."""

import ast
import io
import math
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.build_publish_offers import PublishSummary
from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.application.shortlist_publisher import ShortlistPublishError
from job_helper.application.technology_extractor import TechnologyExtractionError
from job_helper.bootstrap import build_publish_offers_service, publish_offers
from job_helper.bootstrap.project_root import ProjectRootError
from job_helper.bootstrap.publish_offers import (
    GENERIC_MESSAGE,
    PublishConfigError,
    PublishSettings,
    load_publish_settings,
)
from job_helper.domain.errors import domain_error
from job_helper.infrastructure.ai.settings import AiConfigError, AiSettings
from job_helper.infrastructure.notion.notion_api_publisher import (
    DEFAULT_TIMEOUT_SECONDS,
)
from job_helper.infrastructure.sources.offers_file_error import OffersFileError
from job_helper.infrastructure.storage.criteria_file import CriteriaFileError
from job_helper.infrastructure.storage.profile_file import ProfileFileError

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "ntn-TOKEN-MARCADOR-777"
DATA_SOURCE = "ds-marcador-ficticio-555"
OFFERS = "/ruta/ficticia/Ofertas_AI.xlsx"
GROQ_KEY = "gsk-clave-marcador-999"
ENV = {
    "OFFERS_XLSX_PATH": OFFERS,
    "NOTION_API_TOKEN": TOKEN,
    "NOTION_SHORTLIST_DATA_SOURCE_ID": DATA_SOURCE,
    "AI_API_KEY": GROQ_KEY,
    "AI_CHAT_MODEL": "modelo-x",
}
SUMMARY = PublishSummary(
    read=7, skipped=1, discarded=2, scored=4, created=3, already_present=1
)
REQUIRED = ["OFFERS_XLSX_PATH", "NOTION_API_TOKEN", "NOTION_SHORTLIST_DATA_SOURCE_ID"]


class Recorder:
    """Fábrica de servicio falsa: guarda los argumentos y devuelve un `execute`."""

    def __init__(self, result: object = SUMMARY) -> None:
        self.result = result
        self.kwargs: dict[str, Any] = {}
        self.executed = False

    def __call__(self, **kwargs: Any) -> Callable[[], PublishSummary]:
        self.kwargs = kwargs

        def execute() -> PublishSummary:
            self.executed = True
            if isinstance(self.result, BaseException):
                raise self.result
            assert isinstance(self.result, PublishSummary)
            return self.result

        return execute


def run(
    env: dict[str, str] | None = None,
    factory: Callable[..., Callable[[], PublishSummary]] | None = None,
    root: Path | None = None,
) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = publish_offers(
        environ=ENV if env is None else env,
        root=root or ROOT,
        service_factory=factory or Recorder(),
        out=out,
        err=err,
    )
    return code, out.getvalue(), err.getvalue()


def test_exported_from_bootstrap_package() -> None:
    assert callable(build_publish_offers_service)


def test_success_exits_zero_and_prints_only_six_counts() -> None:
    code, out, err = run()

    assert code == 0
    assert err == ""
    assert out.splitlines() == [
        "Leídas: 7",
        "Omitidas: 1",
        "Descartadas por regla: 2",
        "Puntuadas: 4",
        "Publicadas: 3",
        "Ya presentes: 1",
    ]
    for secret in (TOKEN, DATA_SOURCE, OFFERS, GROQ_KEY, "Ofertas_AI"):
        assert secret not in out


def test_zero_offers_is_not_an_error() -> None:
    empty = PublishSummary(
        read=0, skipped=0, discarded=0, scored=0, created=0, already_present=0
    )

    code, out, _ = run(factory=Recorder(empty))

    assert code == 0
    assert out.count("0") == 6


def test_factory_receives_paths_settings_and_ai(tmp_path: Path) -> None:
    recorder = Recorder()
    env = {
        **ENV,
        "PERSONAL_DATA_DIR": "mis datos",
        "NOTION_PUBLISH_TIMEOUT_SECONDS": "12",
    }

    code, _, _ = run(env=env, factory=recorder, root=tmp_path)

    assert code == 0
    assert recorder.executed
    assert recorder.kwargs["profile_path"] == tmp_path / "mis datos" / "profile.md"
    assert recorder.kwargs["criteria_path"] == tmp_path / "mis datos" / "criteria.yaml"
    assert recorder.kwargs["data_dir"] == tmp_path / "data"
    settings = recorder.kwargs["settings"]
    assert settings.offers_path == Path(OFFERS)
    assert settings.notion_timeout_seconds == 12.0
    assert recorder.kwargs["ai"] == AiSettings(api_key=GROQ_KEY, chat_model="modelo-x")


def test_personal_dir_defaults_to_root(tmp_path: Path) -> None:
    recorder = Recorder()

    run(factory=recorder, root=tmp_path)

    assert recorder.kwargs["profile_path"] == tmp_path / "profile.md"


def test_does_not_read_the_real_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    recorder = Recorder()

    code, _, err = run(env={}, factory=recorder)

    assert code == 1
    assert not recorder.kwargs
    assert "OFFERS_XLSX_PATH" in err


@pytest.mark.parametrize("name", REQUIRED)
def test_missing_variable_is_named_and_exits_one(name: str) -> None:
    env = {key: value for key, value in ENV.items() if key != name}
    recorder = Recorder()

    code, out, err = run(env=env, factory=recorder)

    assert code == 1
    assert out == ""
    assert name in err
    assert not recorder.executed
    for value in (TOKEN, DATA_SOURCE, OFFERS):
        assert value not in err


@pytest.mark.parametrize("name", REQUIRED)
@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_variable_counts_as_missing(name: str, blank: str) -> None:
    with pytest.raises(PublishConfigError) as caught:
        load_publish_settings({**ENV, name: blank})

    assert caught.value.variable == name
    assert str(caught.value) == f"Configuración no válida: {name}."


def test_missing_variable_error_has_no_value_in_str_repr_args() -> None:
    env = {**ENV, "NOTION_SHORTLIST_DATA_SOURCE_ID": ""}

    with pytest.raises(PublishConfigError) as caught:
        load_publish_settings(env)

    text = f"{caught.value!s}{caught.value!r}{caught.value.args}"
    assert TOKEN not in text
    assert OFFERS not in text


def test_required_variables_are_stripped() -> None:
    env = {key: f"  {value}\t" for key, value in ENV.items()}

    settings = load_publish_settings(env)

    assert settings.offers_path == Path(OFFERS)
    assert settings.notion_token == TOKEN
    assert settings.notion_data_source_id == DATA_SOURCE


@pytest.mark.parametrize("raw", ["abc", "0", "-1", "-0.5", "nan", "inf", "-inf"])
def test_invalid_timeout_names_the_variable(raw: str) -> None:
    env = {**ENV, "NOTION_PUBLISH_TIMEOUT_SECONDS": raw}

    with pytest.raises(PublishConfigError) as caught:
        load_publish_settings(env)

    assert caught.value.variable == "NOTION_PUBLISH_TIMEOUT_SECONDS"
    assert raw not in str(caught.value)
    code, _, err = run(env=env)
    assert code == 1
    assert "NOTION_PUBLISH_TIMEOUT_SECONDS" in err


@pytest.mark.parametrize("raw", ["", "   "])
def test_blank_timeout_uses_default(raw: str) -> None:
    settings = load_publish_settings({**ENV, "NOTION_PUBLISH_TIMEOUT_SECONDS": raw})

    assert settings.notion_timeout_seconds == DEFAULT_TIMEOUT_SECONDS


def test_absent_timeout_uses_default() -> None:
    assert load_publish_settings(ENV).notion_timeout_seconds == DEFAULT_TIMEOUT_SECONDS


def test_valid_timeout_is_read() -> None:
    settings = load_publish_settings({**ENV, "NOTION_PUBLISH_TIMEOUT_SECONDS": " 7.5 "})

    assert settings.notion_timeout_seconds == 7.5
    assert math.isfinite(settings.notion_timeout_seconds)


def test_settings_repr_hides_token() -> None:
    settings = load_publish_settings(ENV)

    assert isinstance(settings, PublishSettings)
    assert TOKEN not in repr(settings)
    assert TOKEN not in str(settings)
    assert settings.notion_token == TOKEN


@pytest.mark.parametrize(
    "error",
    [
        OffersFileError("lock_file"),
        ShortlistPublishError("unauthorized"),
        CriteriaFileError(
            Path("criteria.yaml"), "file_not_found", "Falta criteria.yaml."
        ),
        ProfileFileError(Path("profile.md"), "file_not_found", "Falta profile.md."),
        AiConfigError("AI_API_KEY"),
        TechnologyExtractionError("x"),
        OfferCatalogError("x"),
        domain_error("query", "invalid"),
        ProjectRootError(),
    ],
    ids=lambda error: type(error).__name__,
)
def test_known_errors_print_their_message_and_exit_one(error: Exception) -> None:
    code, out, err = run(factory=Recorder(error))

    assert code == 1
    assert out == ""
    assert err == f"{error}\n"
    assert TOKEN not in err


def test_project_root_error_from_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    module = sys.modules["job_helper.bootstrap.publish_offers"]

    def no_root(_: Path) -> Path:
        raise ProjectRootError()

    monkeypatch.setattr(module, "find_project_root", no_root)
    out, err = io.StringIO(), io.StringIO()

    code = publish_offers(environ=ENV, service_factory=Recorder(), out=out, err=err)

    assert code == 1
    assert err.getvalue() == f"{ProjectRootError()}\n"


def test_offers_and_publish_errors_exit_one_with_fixed_message_no_data() -> None:
    for error in (OffersFileError("header_missing"), ShortlistPublishError("timeout")):
        code, out, err = run(factory=Recorder(error))

        assert code == 1
        assert out == ""
        assert err.strip() == str(error)
        assert error.__cause__ is None
        for value in (TOKEN, DATA_SOURCE, OFFERS):
            assert value not in err


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError(f"fallo con {TOKEN} y Puesto Secreto en Empresa X"),
        ValueError(f"{TOKEN} https://example.com/jobs/1"),
        KeyError(TOKEN),
    ],
    ids=lambda error: type(error).__name__,
)
def test_unexpected_error_prints_generic_message_without_its_text(
    error: Exception,
) -> None:
    code, out, err = run(factory=Recorder(error))

    assert code == 1
    assert out == ""
    assert err == f"{GENERIC_MESSAGE}\n"
    assert TOKEN not in err
    assert "Traceback" not in err


def test_unexpected_error_when_building_the_service() -> None:
    def failing(**_: Any) -> Callable[[], PublishSummary]:
        raise RuntimeError(TOKEN)

    code, out, err = run(factory=failing)

    assert code == 1
    assert (out, err) == ("", f"{GENERIC_MESSAGE}\n")


def test_token_never_in_any_output() -> None:
    cases: list[object] = [
        SUMMARY,
        ShortlistPublishError("unauthorized"),
        RuntimeError(TOKEN),
    ]
    for result in cases:
        _, out, err = run(factory=Recorder(result))
        assert TOKEN not in out + err
        assert DATA_SOURCE not in out + err


def test_missing_groq_variable_is_named_by_default_factory(tmp_path: Path) -> None:
    env = {key: value for key, value in ENV.items() if key != "AI_API_KEY"}
    out, err = io.StringIO(), io.StringIO()

    code = publish_offers(environ=env, root=tmp_path, out=out, err=err)

    assert code == 1
    assert "AI_API_KEY" in err.getvalue()
    assert GROQ_KEY not in err.getvalue()


def test_service_validates_only_groq(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = sys.modules["job_helper.bootstrap.publish_offers"]
    calls: list[str] = []
    monkeypatch.setattr(
        module, "validate_groq_settings", lambda ai: calls.append("groq")
    )
    monkeypatch.setattr(
        module, "build_publish_offers", lambda **kwargs: calls.append("built")
    )
    ai = AiSettings(api_key=GROQ_KEY, chat_model="modelo-x")

    build_publish_offers_service(
        settings=load_publish_settings(ENV),
        ai=ai,
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
    )

    assert calls == ["groq", "built"]
    for name in ("validate_ai_settings", "Mem0", "Qdrant", "Ollama"):
        assert not hasattr(module, name)


def test_service_without_groq_key_fails_before_anything_else(tmp_path: Path) -> None:
    with pytest.raises(AiConfigError) as caught:
        build_publish_offers_service(
            settings=load_publish_settings(ENV),
            ai=AiSettings(api_key="", chat_model="modelo-x"),
            profile_path=tmp_path / "profile.md",
            criteria_path=tmp_path / "criteria.yaml",
            data_dir=tmp_path / "data",
        )

    assert caught.value.field == "AI_API_KEY"
    assert not (tmp_path / "data").exists()


def test_publish_module_does_not_import_memory_or_browser_adapters() -> None:
    tree = ast.parse(
        (ROOT / "src/job_helper/bootstrap/publish_offers.py").read_text(
            encoding="utf-8"
        )
    )
    imported = {
        node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    } | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }

    for forbidden in ("mem0", "qdrant", "ollama", "linkedin", "playwright"):
        assert not [name for name in imported if forbidden in name.lower()]


def test_lock_file_path_is_an_error_without_reading_it(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    shutil_copy(ROOT / "profile.example.md", tmp_path / "profile.md")
    shutil_copy(ROOT / "criteria.example.yaml", tmp_path / "criteria.yaml")
    lock = tmp_path / "~$Ofertas_AI.xlsx"
    lock.write_bytes(b"\x00no es un libro")
    env = {**ENV, "OFFERS_XLSX_PATH": str(lock)}
    out, err = io.StringIO(), io.StringIO()

    code = publish_offers(environ=env, root=tmp_path, out=out, err=err)

    assert code == 1
    assert out.getvalue() == ""
    assert err.getvalue().strip() == str(OffersFileError("lock_file"))
    assert TOKEN not in err.getvalue()


def shutil_copy(source: Path, target: Path) -> None:
    target.write_bytes(source.read_bytes())


def test_env_example_lists_publish_variables_empty() -> None:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    values = dict(
        line.split("=", 1) for line in lines if "=" in line and not line.startswith("#")
    )

    for name in (*REQUIRED, "NOTION_PUBLISH_TIMEOUT_SECONDS"):
        assert values[name] == ""
    assert "PERSONAL_DATA_DIR" in values
    text = "\n".join(lines)
    assert "/Users/" not in text
    assert "ntn_" not in text
    assert "secret_" not in text


def test_gitignore_has_offers_file_and_lock_files() -> None:
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert "/Ofertas_AI.xlsx" in lines
    assert "~$*" in lines


def test_pyproject_declares_the_script() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    scripts = data["project"]["scripts"]
    assert scripts["job-helper-publish-offers"] == "job_helper.bootstrap:publish_offers"
