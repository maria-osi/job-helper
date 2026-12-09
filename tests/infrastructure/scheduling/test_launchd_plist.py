"""`build_launchd_plist` y `write_launchd_plist`, sin `launchd` ni `~/Library`."""

import plistlib
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from job_helper.infrastructure.scheduling import launchd_plist
from job_helper.infrastructure.scheduling.launchd_plist import (
    DEFAULT_HOUR,
    DEFAULT_MINUTE,
    LAUNCHD_LABEL,
    LaunchdPlistError,
    build_launchd_plist,
    write_launchd_plist,
)

UV = Path("/opt/homebrew/bin/uv")
ROOT = Path("/Users/ficticia/job-helper")
TOKEN = "ntn-TOKEN-MARCADOR-777"


def parse(content: str) -> dict[str, Any]:
    return plistlib.loads(content.encode("utf-8"))


def test_plist_has_schedule_and_paths() -> None:
    data = parse(build_launchd_plist(uv_path=UV, project_root=ROOT))

    assert data["Label"] == "com.job-helper.publish-offers"
    assert data["ProgramArguments"] == [
        str(UV),
        "run",
        "--env-file",
        ".env",
        "job-helper-publish-offers",
    ]
    assert data["WorkingDirectory"] == str(ROOT)
    assert data["StartCalendarInterval"] == {"Hour": 10, "Minute": 30}
    assert data["StandardOutPath"] == str(ROOT / "data" / "publish-offers.out.log")
    assert data["StandardErrorPath"] == str(ROOT / "data" / "publish-offers.err.log")


def test_plist_is_xml_with_header() -> None:
    content = build_launchd_plist(uv_path=UV, project_root=ROOT)

    assert content.startswith("<?xml")
    assert "<!DOCTYPE plist" in content


def test_plist_has_no_interval_environment_path_or_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("NOTION_API_TOKEN", TOKEN)
    monkeypatch.setenv("PATH", "/usr/bin:/marcador/path")

    content = build_launchd_plist(uv_path=UV, project_root=ROOT)

    data = parse(content)
    assert "StartInterval" not in data
    assert "EnvironmentVariables" not in data
    assert "RunAtLoad" not in data
    assert set(data) == {
        "Label",
        "ProgramArguments",
        "WorkingDirectory",
        "StartCalendarInterval",
        "StandardOutPath",
        "StandardErrorPath",
    }
    assert TOKEN not in content
    assert "NOTION_API_TOKEN" not in content
    assert "PATH" not in content
    assert "/marcador/path" not in content


def test_custom_values_are_used() -> None:
    data = parse(
        build_launchd_plist(
            label="com.ejemplo.otro",
            uv_path=UV,
            project_root=ROOT,
            hour=0,
            minute=59,
            log_dir=Path("/var/ficticio/logs"),
        )
    )

    assert data["Label"] == "com.ejemplo.otro"
    assert data["StartCalendarInterval"] == {"Hour": 0, "Minute": 59}
    assert data["StandardOutPath"] == "/var/ficticio/logs/publish-offers.out.log"
    assert data["StandardErrorPath"] == "/var/ficticio/logs/publish-offers.err.log"


def test_default_time_comes_from_single_constants() -> None:
    assert (DEFAULT_HOUR, DEFAULT_MINUTE) == (10, 30)
    assert LAUNCHD_LABEL == "com.job-helper.publish-offers"
    original = (launchd_plist.DEFAULT_HOUR, launchd_plist.DEFAULT_MINUTE)
    try:
        launchd_plist.DEFAULT_HOUR, launchd_plist.DEFAULT_MINUTE = 7, 5
        # Los valores por defecto se fijan al definir la función: la constante es
        # la única fuente, no hay otro literal 10 o 30 en el módulo.
        source = Path(launchd_plist.__file__).read_text(encoding="utf-8")
    finally:
        launchd_plist.DEFAULT_HOUR, launchd_plist.DEFAULT_MINUTE = original
    assert source.count("= 10\n") == 1
    assert source.count("= 30\n") == 1


@pytest.mark.parametrize(
    "root",
    [
        Path("/Users/ficticia/Mi Carpeta/job helper"),
        Path('/Users/ficticia/ñandú & <co> "x"/it\'s'),
    ],
)
def test_paths_with_spaces_and_special_characters_roundtrip(root: Path) -> None:
    uv = root / "bin con espacio" / "uv"

    content = build_launchd_plist(uv_path=uv, project_root=root)

    data = parse(content)
    assert data["ProgramArguments"][0] == str(uv)
    assert data["WorkingDirectory"] == str(root)
    assert data["StandardOutPath"].startswith(str(root))


@pytest.mark.parametrize(("hour", "minute"), [(24, 0), (-1, 0), (0, 60), (0, -1)])
def test_out_of_range_time_is_rejected(hour: int, minute: int) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(uv_path=UV, project_root=ROOT, hour=hour, minute=minute)


@pytest.mark.parametrize("label", ["", "   "])
def test_empty_label_is_rejected(label: str) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(label=label, uv_path=UV, project_root=ROOT)


@pytest.mark.parametrize("label", ["a/b", "/etc/x", "../x"])
def test_label_with_slash_is_rejected(label: str) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(label=label, uv_path=UV, project_root=ROOT)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"uv_path": Path("uv"), "project_root": ROOT},
        {"uv_path": UV, "project_root": Path("job-helper")},
        {"uv_path": UV, "project_root": ROOT, "log_dir": Path("data")},
    ],
)
def test_relative_paths_are_rejected(kwargs: dict[str, Path]) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(**kwargs)


@pytest.mark.parametrize(
    ("hour", "minute"), [("10", 30), (10, "30"), (10.5, 30), (10, 30.5), (None, 30)]
)
def test_non_integer_time_is_rejected(hour: Any, minute: Any) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(uv_path=UV, project_root=ROOT, hour=hour, minute=minute)


@pytest.mark.parametrize(
    "label",
    [
        "com.x\n",
        "com.x\r\n",
        "\ncom.x",
        "com.x\x00",
        "com.\x1b[0mx",
        "com.\tx",
        "com.ñandú",
        "com.世界",
        "com.x ",
        ".com.x",
        "com..x",
        "com.x.",
    ],
)
def test_label_with_newline_control_unicode_or_bad_dots_is_rejected(label: str) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(label=label, uv_path=UV, project_root=ROOT)


@pytest.mark.parametrize("label", [None, 123, b"com.x", ["com.x"]])
def test_non_string_label_raises_plist_error(label: Any) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(label=label, uv_path=UV, project_root=ROOT)


@pytest.mark.parametrize("label", ["com.x", "a", "A_b-1.c2", LAUNCHD_LABEL])
def test_valid_labels_are_accepted(label: str) -> None:
    data = parse(build_launchd_plist(label=label, uv_path=UV, project_root=ROOT))

    assert data["Label"] == label


@pytest.mark.parametrize(("hour", "minute"), [(True, 30), (False, 30)])
def test_bool_hour_is_rejected(hour: Any, minute: int) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(uv_path=UV, project_root=ROOT, hour=hour, minute=minute)


@pytest.mark.parametrize(("hour", "minute"), [(10, True), (10, False)])
def test_bool_minute_is_rejected(hour: int, minute: Any) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(uv_path=UV, project_root=ROOT, hour=hour, minute=minute)


@pytest.mark.parametrize(
    ("hour", "minute"), [(0, 0), (23, 59), (0, 59), (23, 0), (12, 30)]
)
def test_boundary_values_are_accepted(hour: int, minute: int) -> None:
    data = parse(
        build_launchd_plist(uv_path=UV, project_root=ROOT, hour=hour, minute=minute)
    )

    assert data["StartCalendarInterval"] == {"Hour": hour, "Minute": minute}


@pytest.mark.parametrize(
    ("hour", "minute"),
    [(24, 0), (0, 60), (-1, 0), (0, -1), (100, 100), (10**30, 0), (0, -(10**30))],
)
def test_values_just_outside_limits_are_rejected(hour: int, minute: int) -> None:
    with pytest.raises(LaunchdPlistError):
        build_launchd_plist(uv_path=UV, project_root=ROOT, hour=hour, minute=minute)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"label": "MARCADOR-ETIQUETA-901/x"},
        {"label": "MARCADOR-ETIQUETA-902\n"},
        {"label": 424242},
        {"hour": "MARCADOR-HORA-903"},
        {"hour": 987654},
        {"minute": "MARCADOR-MINUTO-904"},
        {"minute": 765432},
        {"hour": True},
        {"minute": 31.5},
    ],
)
def test_validation_messages_do_not_contain_received_value(
    kwargs: dict[str, Any],
) -> None:
    with pytest.raises(LaunchdPlistError) as caught:
        build_launchd_plist(uv_path=UV, project_root=ROOT, **kwargs)

    message = str(caught.value)
    assert message in {
        "La etiqueta del plist no es válida.",
        "La hora del plist no es válida.",
    }
    for value in kwargs.values():
        assert str(value) not in message


def test_plist_error_is_technical_not_domain_error() -> None:
    from job_helper.domain.errors import DomainError

    assert issubclass(LaunchdPlistError, Exception)
    assert not issubclass(LaunchdPlistError, DomainError)


def test_write_creates_plist_and_log_dir(tmp_path: Path) -> None:
    plist = tmp_path / "agents" / "x.plist"
    logs = tmp_path / "root" / "data"

    write_launchd_plist(plist, "contenido", log_dir=logs)

    assert plist.read_text(encoding="utf-8") == "contenido"
    assert logs.is_dir()


def test_write_does_not_overwrite_without_flag(tmp_path: Path) -> None:
    plist = tmp_path / "x.plist"
    plist.write_text("original", encoding="utf-8")
    logs = tmp_path / "logs"

    with pytest.raises(LaunchdPlistError):
        write_launchd_plist(plist, "nuevo", log_dir=logs)

    assert plist.read_text(encoding="utf-8") == "original"
    assert not logs.exists()


def test_write_overwrites_with_flag(tmp_path: Path) -> None:
    plist = tmp_path / "x.plist"
    plist.write_text("original", encoding="utf-8")

    write_launchd_plist(plist, "nuevo", log_dir=tmp_path / "logs", overwrite=True)

    assert plist.read_text(encoding="utf-8") == "nuevo"


def test_write_leaves_no_partial_files(tmp_path: Path) -> None:
    plist = tmp_path / "agents" / "x.plist"

    write_launchd_plist(plist, "contenido", log_dir=tmp_path / "logs")

    assert sorted(p.name for p in plist.parent.iterdir()) == ["x.plist"]


def test_write_failure_is_a_fixed_error_without_path(tmp_path: Path) -> None:
    blocker = tmp_path / "fichero"
    blocker.write_text("no es carpeta", encoding="utf-8")
    plist = blocker / "x.plist"

    with pytest.raises(LaunchdPlistError) as caught:
        write_launchd_plist(plist, "contenido", log_dir=tmp_path / "logs")

    assert str(tmp_path) not in str(caught.value)
    assert blocker.read_text(encoding="utf-8") == "no es carpeta"


@pytest.mark.skipif(shutil.which("plutil") is None, reason="plutil no está disponible")
def test_plist_passes_plutil_lint(tmp_path: Path) -> None:
    path = tmp_path / "x.plist"
    path.write_text(
        build_launchd_plist(uv_path=UV, project_root=ROOT), encoding="utf-8"
    )

    result = subprocess.run(
        ["plutil", "-lint", str(path)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout + result.stderr
