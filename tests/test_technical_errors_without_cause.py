"""RNF-03: los errores técnicos nuevos no encadenan la causa ni filtran datos.

Cada test provoca el fallo real con `tmp_path` y dobles, sin red ni `launchctl`.
"""

import ast
import json
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from openpyxl import Workbook

from job_helper.application.application_files import (
    ApplicationContent,
    ApplicationFilesError,
)
from job_helper.application.application_writer import (
    ApplicationWriterError,
    WriteRequest,
)
from job_helper.application.correction_store import CorrectionStoreError
from job_helper.application.cv_source import CvSourceError
from job_helper.application.shortlist_publisher import (
    PUBLISH_ERROR_MESSAGES,
    ShortlistEntry,
    ShortlistPublishError,
)
from job_helper.bootstrap.publish_offers import (
    NOTION_DATA_SOURCE_VAR,
    NOTION_TIMEOUT_VAR,
    NOTION_TOKEN_VAR,
    OFFERS_PATH_VAR,
    PublishConfigError,
    load_publish_settings,
)
from job_helper.domain.application_document import CvContent, LetterContent
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.domain.voice_example import DocumentKind, VoiceExample
from job_helper.infrastructure.ai.groq_application_writer import (
    GroqApplicationWriter,
)
from job_helper.infrastructure.ai.groq_client import GroqClient
from job_helper.infrastructure.ai.settings import AiSettings
from job_helper.infrastructure.documents.latex_application_files import (
    LatexApplicationFiles,
)
from job_helper.infrastructure.notion.notion_api_publisher import (
    HttpResponse,
    NotionApiPublisher,
)
from job_helper.infrastructure.scheduling.launchd_plist import (
    LaunchdPlistError,
    build_launchd_plist,
    write_launchd_plist,
)
from job_helper.infrastructure.sources.excel_offer_source import (
    REQUIRED_HEADERS,
    ExcelOfferSource,
)
from job_helper.infrastructure.sources.offers_file_error import OffersFileError
from job_helper.infrastructure.storage.master_cv_file import MasterCvFile
from job_helper.infrastructure.storage.voice_corrections_file import (
    VoiceCorrectionsFile,
)

PATH_MARK = "RUTA-MARCADOR-555"
FILE_MARK = "LIBRO-MARCADOR-666"
CONTENT_MARK = "CONTENIDO-MARCADOR-999"
TOKEN = "secret_TOKEN-MARCADOR-777"
BODY_MARK = "CUERPO-RESPUESTA-MARCADOR-888"
DATA_SOURCE = "ds-MARCADOR-444"
ENV_VALUE_MARK = "VALOR-ENTORNO-MARCADOR-333"


def assert_no_cause(error: BaseException, forbidden: tuple[str, ...]) -> None:
    """Sin causa, sin contexto visible y sin marcadores en `str`, `repr` ni `args`."""
    assert error.__cause__ is None
    # Un `raise` fuera de un `except` no tiene contexto: basta con que no se vea.
    assert error.__suppress_context__ is True or error.__context__ is None
    texts = [str(error), repr(error), *(str(arg) for arg in error.args)]
    for mark in forbidden:
        for text in texts:
            assert mark not in text


def assert_message_is_fixed(first: BaseException, second: BaseException) -> None:
    assert type(first) is type(second)
    assert str(first) == str(second)
    assert first.args == second.args


def book_in(directory: Path, name: str = f"{FILE_MARK}.xlsx") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    return directory / name


def collect_error(path: Path) -> OffersFileError:
    with pytest.raises(OffersFileError) as caught:
        ExcelOfferSource(path).collect(None, set())  # type: ignore[arg-type]
    return caught.value


@pytest.mark.parametrize("reason", ["file_not_found", "file_unreadable"])
def test_offers_file_error_has_no_cause(tmp_path: Path, reason: str) -> None:
    directory = tmp_path / PATH_MARK
    path = book_in(directory)
    if reason == "file_unreadable":
        path.write_text(CONTENT_MARK, encoding="utf-8")

    error = collect_error(path)

    assert error.reason == reason
    assert_no_cause(error, (str(tmp_path), PATH_MARK, FILE_MARK, CONTENT_MARK))
    assert error.__context__ is None or error.__suppress_context__ is True
    assert_message_is_fixed(error, collect_error(path))


def test_offers_file_error_has_no_cause_for_unreadable_directory(
    tmp_path: Path,
) -> None:
    directory = tmp_path / PATH_MARK
    directory.mkdir()
    error = collect_error(directory / f"{FILE_MARK}.xlsx")
    assert error.reason == "file_not_found"
    assert_no_cause(error, (str(tmp_path), PATH_MARK, FILE_MARK))


def test_offers_file_error_has_no_cause_for_lock_file(tmp_path: Path) -> None:
    path = book_in(tmp_path / PATH_MARK, f"~${FILE_MARK}.xlsx")

    error = collect_error(path)

    assert error.reason == "lock_file"
    assert_no_cause(error, (str(tmp_path), PATH_MARK, FILE_MARK))


def test_offers_file_error_has_no_cause_for_missing_sheet(tmp_path: Path) -> None:
    path = book_in(tmp_path / PATH_MARK)
    book = Workbook()
    book.active.title = "Ofertas"
    for column, header in enumerate(REQUIRED_HEADERS["Ofertas"], start=1):
        book.active.cell(row=1, column=column, value=header)
    book.active.cell(row=2, column=1, value=CONTENT_MARK)
    book.save(path)

    error = collect_error(path)

    assert error.reason == "sheet_missing"
    assert_no_cause(error, (str(tmp_path), PATH_MARK, FILE_MARK, CONTENT_MARK))


def test_offers_file_error_has_no_cause_for_missing_header(tmp_path: Path) -> None:
    path = book_in(tmp_path / PATH_MARK)
    book = Workbook()
    book.active.title = "Ofertas"
    book.active.cell(row=1, column=1, value=CONTENT_MARK)
    book.create_sheet("Descripciones").cell(row=1, column=1, value=CONTENT_MARK)
    book.save(path)

    error = collect_error(path)

    assert error.reason == "header_missing"
    assert_no_cause(error, (str(tmp_path), PATH_MARK, FILE_MARK, CONTENT_MARK))


def make_entry() -> ShortlistEntry:
    return ShortlistEntry(
        day=date(2026, 12, 9),
        title=f"TITULO-{BODY_MARK}",
        company="Acme Ficticia",
        location="Madrid",
        modality=Modality.HYBRID,
        url="https://www.linkedin.com/jobs/view/4000000001",
        source="linkedin",
        external_id="4000000001",
        total=80,
        position=1,
        subscores=Subscores(
            stack_fit=1,
            seniority=2,
            modality_and_location=3,
            salary=4,
            company_trust=5,
            company_size=6,
        ),
        signals=(),
        note=None,
    )


def failing_transport(outcome: BaseException | HttpResponse) -> Any:
    def transport(
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    return transport


NOTION_FAILURES = [
    ("timeout", TimeoutError(f"{BODY_MARK} {TOKEN} /tmp/{PATH_MARK}")),
    ("network_error", OSError(f"{BODY_MARK} {TOKEN} /tmp/{PATH_MARK}")),
    ("invalid_response", HttpResponse(200, None, f"no-json {BODY_MARK}".encode())),
    (
        "unauthorized",
        HttpResponse(401, None, json.dumps({"message": BODY_MARK}).encode()),
    ),
]


@pytest.mark.parametrize(("reason", "outcome"), NOTION_FAILURES)
def test_shortlist_publish_error_has_no_cause(
    reason: str, outcome: BaseException | HttpResponse
) -> None:
    publisher = NotionApiPublisher(
        DATA_SOURCE,
        TOKEN,
        transport=failing_transport(outcome),
        sleep=lambda _seconds: None,
    )

    with pytest.raises(ShortlistPublishError) as caught:
        publisher.publish((make_entry(),))
    error = caught.value

    assert error.reason == reason
    assert str(error) == PUBLISH_ERROR_MESSAGES[reason]
    assert error.args == (PUBLISH_ERROR_MESSAGES[reason],)
    forbidden = (TOKEN, BODY_MARK, PATH_MARK, DATA_SOURCE, "linkedin.com")
    assert_no_cause(error, forbidden)
    assert error.__context__ is None or error.__suppress_context__ is True
    assert error.__cause__ is None


def launchd_args(tmp_path: Path, **changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "label": "com.job-helper.publish-offers",
        "uv_path": tmp_path / "uv",
        "project_root": tmp_path,
        "hour": 10,
        "minute": 30,
    }
    values.update(changes)
    return values


@contextmanager
def read_only_directory(directory: Path) -> Iterator[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    original = stat.S_IMODE(directory.stat().st_mode)
    directory.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        yield directory
    finally:
        directory.chmod(original)


def test_launchd_plist_error_has_no_cause_when_write_fails_in_directory(
    tmp_path: Path,
) -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignora los permisos del directorio")
    with read_only_directory(tmp_path / PATH_MARK) as locked:
        plist_path = locked / f"{FILE_MARK}.plist"
        with pytest.raises(LaunchdPlistError) as caught:
            write_launchd_plist(
                plist_path, CONTENT_MARK, log_dir=tmp_path / "logs-" / "x"
            )
    error = caught.value

    assert str(error) == "No se pudo escribir el plist."
    assert error.args == ("No se pudo escribir el plist.",)
    assert_no_cause(error, (str(tmp_path), PATH_MARK, FILE_MARK, CONTENT_MARK))
    assert not (tmp_path / PATH_MARK / f"{FILE_MARK}.plist").exists()


def test_launchd_plist_error_has_no_cause_when_parent_is_a_file(
    tmp_path: Path,
) -> None:
    blocker = tmp_path / f"{PATH_MARK}.file"
    blocker.write_text(CONTENT_MARK, encoding="utf-8")
    with pytest.raises(LaunchdPlistError) as caught:
        write_launchd_plist(
            blocker / f"{FILE_MARK}.plist", CONTENT_MARK, log_dir=tmp_path / "logs"
        )
    error = caught.value

    assert str(error) == "No se pudo escribir el plist."
    assert_no_cause(error, (str(tmp_path), PATH_MARK, FILE_MARK, CONTENT_MARK))
    assert blocker.read_text(encoding="utf-8") == CONTENT_MARK


def test_launchd_plist_error_has_no_cause_when_plist_exists(tmp_path: Path) -> None:
    plist_path = tmp_path / f"{FILE_MARK}.plist"
    plist_path.write_text("previo", encoding="utf-8")
    with pytest.raises(LaunchdPlistError) as caught:
        write_launchd_plist(plist_path, CONTENT_MARK, log_dir=tmp_path / "logs")

    assert_no_cause(caught.value, (str(tmp_path), FILE_MARK, CONTENT_MARK))
    assert plist_path.read_text(encoding="utf-8") == "previo"


@pytest.mark.parametrize(
    "changes",
    [
        {"label": f"a/{PATH_MARK}"},
        {"label": f"con espacio {PATH_MARK}"},
        {"label": ""},
        {"uv_path": Path(f"relativa/{PATH_MARK}")},
        {"hour": 24},
        {"hour": f"10-{ENV_VALUE_MARK}"},
        {"hour": True},
        {"minute": 60},
        {"minute": None},
    ],
)
def test_launchd_plist_error_has_no_cause_on_invalid_input(
    tmp_path: Path, changes: dict[str, Any]
) -> None:
    with pytest.raises(LaunchdPlistError) as caught:
        build_launchd_plist(**launchd_args(tmp_path, **changes))

    assert_no_cause(
        caught.value, (PATH_MARK, ENV_VALUE_MARK, str(tmp_path), "relativa")
    )


def base_env(tmp_path: Path) -> dict[str, str]:
    return {
        OFFERS_PATH_VAR: str(tmp_path / f"{FILE_MARK}.xlsx"),
        NOTION_TOKEN_VAR: TOKEN,
        NOTION_DATA_SOURCE_VAR: DATA_SOURCE,
    }


def test_publish_config_error_has_no_cause_for_non_numeric_timeout(
    tmp_path: Path,
) -> None:
    env = {**base_env(tmp_path), NOTION_TIMEOUT_VAR: f"abc-{ENV_VALUE_MARK}"}
    with pytest.raises(PublishConfigError) as caught:
        load_publish_settings(env)
    error = caught.value

    assert error.variable == NOTION_TIMEOUT_VAR
    assert_no_cause(
        error, (ENV_VALUE_MARK, "abc-", TOKEN, DATA_SOURCE, str(tmp_path), FILE_MARK)
    )
    assert NOTION_TIMEOUT_VAR in str(error)


@pytest.mark.parametrize("value", ["abc", "0", "-3", "nan", "inf"])
def test_publish_config_error_has_no_cause_for_invalid_timeout_values(
    tmp_path: Path, value: str
) -> None:
    env = {**base_env(tmp_path), NOTION_TIMEOUT_VAR: value}
    with pytest.raises(PublishConfigError) as caught:
        load_publish_settings(env)

    assert caught.value.variable == NOTION_TIMEOUT_VAR
    assert_no_cause(caught.value, (TOKEN, DATA_SOURCE, str(tmp_path), FILE_MARK))
    assert str(caught.value) == f"Configuración no válida: {NOTION_TIMEOUT_VAR}."


@pytest.mark.parametrize(
    "missing", [OFFERS_PATH_VAR, NOTION_TOKEN_VAR, NOTION_DATA_SOURCE_VAR]
)
def test_publish_config_error_has_no_cause_for_missing_variable(
    tmp_path: Path, missing: str
) -> None:
    env = base_env(tmp_path)
    del env[missing]
    with pytest.raises(PublishConfigError) as caught:
        load_publish_settings(env)
    error = caught.value

    assert error.variable == missing
    assert_no_cause(error, (TOKEN, DATA_SOURCE, str(tmp_path), FILE_MARK))
    assert str(error) == f"Configuración no válida: {missing}."


def latex_files(tmp_path: Path, output: str = PATH_MARK) -> LatexApplicationFiles:
    return LatexApplicationFiles(
        tmp_path / output,
        tmp_path / f"{FILE_MARK}_cv.tex",
        tmp_path / f"{FILE_MARK}_letter.tex",
        {},
    )


def test_application_files_error_has_no_cause_for_invalid_id_and_missing_files(
    tmp_path: Path,
) -> None:
    files = latex_files(tmp_path)
    content = ApplicationContent(
        cv=CvContent(
            summary=(CONTENT_MARK,), skills=(), projects=(), experience=(), education=()
        ),
        letter=LetterContent(
            opening=CONTENT_MARK, relevance=CONTENT_MARK, motivation=CONTENT_MARK
        ),
        company_name=CONTENT_MARK,
        job_title=CONTENT_MARK,
        date_text=CONTENT_MARK,
    )
    calls = (
        lambda: files.exists(f"../{PATH_MARK}"),
        lambda: files.write("1", content),
        lambda: files.read_drafts("1"),
        lambda: files.read_final("1"),
    )
    for call in calls:
        with pytest.raises(ApplicationFilesError) as caught:
            call()
        assert_no_cause(caught.value, (CONTENT_MARK,))


def test_application_files_error_has_no_cause_for_unreadable_documents(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "out" / "1"
    folder.mkdir(parents=True)
    for name in (
        "cv.tex",
        "cover_letter.tex",
        "cv.draft.tex",
        "cover_letter.draft.tex",
    ):
        (folder / name).write_bytes(b"\xff\xfe" + CONTENT_MARK.encode())
    files = latex_files(tmp_path, "out")

    for call in (lambda: files.read_drafts("1"), lambda: files.read_final("1")):
        with pytest.raises(ApplicationFilesError) as caught:
            call()
        assert_no_cause(caught.value, (CONTENT_MARK,))


def test_cv_source_error_has_no_cause(tmp_path: Path) -> None:
    broken = tmp_path / "master_cv.md"
    broken.write_bytes(b"\xff\xfe" + CONTENT_MARK.encode())
    nameless = tmp_path / "sin_secciones.md"
    nameless.write_text(CONTENT_MARK, encoding="utf-8")
    for path in (broken, nameless, tmp_path / "ausente.md"):
        with pytest.raises(CvSourceError) as caught:
            MasterCvFile(path).read()
        assert_no_cause(caught.value, (CONTENT_MARK,))


def test_no_module_imports_docx() -> None:
    root = Path(__file__).resolve().parents[1]
    for folder in ("src", "tests"):
        for path in (root / folder).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    continue
                assert all(name.split(".")[0] != "docx" for name in names), path


def test_application_writer_error_has_no_cause() -> None:
    def post(url: str, headers: dict[str, str], body: bytes) -> bytes:
        raise OSError(f"{BODY_MARK} {TOKEN}")

    client = GroqClient(
        AiSettings(api_key=TOKEN, chat_model="m"), lambda _: None, post=post
    )
    request = WriteRequest(
        title="t",
        company="c",
        description=None,
        cv_text="a",
        profile_text="p",
        facts=(),
        claim_limit="l",
        style_rules=(),
        cv_examples=(),
        letter_examples=(),
    )
    with pytest.raises(ApplicationWriterError) as caught:
        GroqApplicationWriter(client).write(request)
    assert_no_cause(caught.value, (BODY_MARK, TOKEN))


def test_correction_store_error_has_no_cause(tmp_path: Path) -> None:
    path = tmp_path / f"{FILE_MARK}.jsonl"
    path.write_text(CONTENT_MARK, encoding="utf-8")
    with pytest.raises(CorrectionStoreError) as read_error:
        VoiceCorrectionsFile(path).recent(DocumentKind.CV, 3)
    assert_no_cause(read_error.value, (CONTENT_MARK, FILE_MARK, str(tmp_path)))

    blocker = tmp_path / "bloqueo"
    blocker.write_text(CONTENT_MARK, encoding="utf-8")
    example = VoiceExample(
        external_id="1",
        kind=DocumentKind.CV,
        draft=CONTENT_MARK,
        final=CONTENT_MARK,
        saved_at=datetime(2026, 12, 9),
    )
    with pytest.raises(CorrectionStoreError) as write_error:
        VoiceCorrectionsFile(blocker / "v.jsonl").save(example)
    assert_no_cause(write_error.value, (CONTENT_MARK, str(tmp_path)))
