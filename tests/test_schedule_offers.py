"""`schedule_offers` con `uv`, raíz, carpeta, uid y salidas inyectados."""

import ast
import io
import os
import plistlib
import shutil
import tomllib
from pathlib import Path

import pytest

from job_helper.bootstrap import schedule_offers
from job_helper.infrastructure.scheduling.launchd_plist import LAUNCHD_LABEL

REPO = Path(__file__).resolve().parents[1]
MODULE = REPO / "src/job_helper/bootstrap/schedule_offers.py"
PLIST_MODULE = REPO / "src/job_helper/infrastructure/scheduling/launchd_plist.py"
UV = "/opt/homebrew/bin/uv"
UID = 4242
TOKEN = "ntn-TOKEN-MARCADOR-777"


def run(
    tmp_path: Path,
    argv: list[str] | None = None,
    *,
    uv_path: str | None = UV,
    output: Path | None = None,
) -> tuple[int, str, str, Path, Path]:
    root = tmp_path / "proyecto con espacios"
    root.mkdir(exist_ok=True)
    folder = output if output is not None else tmp_path / "agents"
    out, err = io.StringIO(), io.StringIO()
    code = schedule_offers(
        [] if argv is None else argv,
        uv_path=uv_path,
        root=root,
        output_dir=folder,
        uid=UID,
        out=out,
        err=err,
    )
    return code, out.getvalue(), err.getvalue(), root, folder


def test_exported_from_bootstrap_package() -> None:
    assert callable(schedule_offers)


def test_writes_plist_in_output_dir(tmp_path: Path) -> None:
    code, _, err, root, folder = run(tmp_path)

    assert code == 0
    assert err == ""
    plist = folder / f"{LAUNCHD_LABEL}.plist"
    data = plistlib.loads(plist.read_bytes())
    assert data["WorkingDirectory"] == str(root.resolve())
    assert data["ProgramArguments"][0] == UV
    assert data["StartCalendarInterval"] == {"Hour": 10, "Minute": 30}
    assert (root.resolve() / "data").is_dir()
    assert [p.name for p in folder.iterdir()] == [f"{LAUNCHD_LABEL}.plist"]


def test_output_dir_option_is_used(tmp_path: Path) -> None:
    root = tmp_path / "proyecto"
    root.mkdir()
    target = tmp_path / "otra"
    out, err = io.StringIO(), io.StringIO()

    code = schedule_offers(
        ["--output-dir", str(target)],
        uv_path=UV,
        root=root,
        uid=UID,
        out=out,
        err=err,
    )

    assert code == 0
    assert (target / f"{LAUNCHD_LABEL}.plist").is_file()


def test_default_folder_is_user_launch_agents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    root = tmp_path / "proyecto"
    root.mkdir()
    out = io.StringIO()

    code = schedule_offers(
        [], uv_path=UV, root=root, uid=UID, out=out, err=io.StringIO()
    )

    assert code == 0
    assert (home / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist").is_file()


def test_path_is_shown_before_writing(tmp_path: Path) -> None:
    _, out, _, _, folder = run(tmp_path)

    first = out.splitlines()[0]
    assert str(folder / f"{LAUNCHD_LABEL}.plist") in first


def test_missing_uv_exits_one_with_fixed_message(tmp_path: Path) -> None:
    code, out, err, _, folder = run(tmp_path, uv_path="")

    assert code == 1
    assert err == "No se encontró `uv` en el PATH.\n"
    assert out == ""
    assert not folder.exists()


def test_uv_comes_from_which_when_not_injected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    root = tmp_path / "p"
    root.mkdir()
    err = io.StringIO()

    code = schedule_offers(
        [], root=root, output_dir=tmp_path / "a", uid=UID, out=io.StringIO(), err=err
    )

    assert code == 1
    assert "uv" in err.getvalue()


def test_uv_symlink_is_not_resolved(tmp_path: Path) -> None:
    real = tmp_path / "Cellar" / "uv" / "1.0" / "bin"
    real.mkdir(parents=True)
    (real / "uv").write_text("", encoding="utf-8")
    link = tmp_path / "bin" / "uv"
    link.parent.mkdir()
    link.symlink_to(real / "uv")

    code, _, _, _, folder = run(tmp_path, uv_path=str(link))

    assert code == 0
    data = plistlib.loads((folder / f"{LAUNCHD_LABEL}.plist").read_bytes())
    assert data["ProgramArguments"][0] == str(link)


def test_existing_plist_without_force_is_kept(tmp_path: Path) -> None:
    folder = tmp_path / "agents"
    folder.mkdir()
    plist = folder / f"{LAUNCHD_LABEL}.plist"
    plist.write_text("original", encoding="utf-8")

    code, out, err, _, _ = run(tmp_path)

    assert code != 0
    assert plist.read_text(encoding="utf-8") == "original"
    assert "--force" in err
    assert "launchctl" not in out


def test_force_overwrites_existing_plist(tmp_path: Path) -> None:
    folder = tmp_path / "agents"
    folder.mkdir()
    plist = folder / f"{LAUNCHD_LABEL}.plist"
    plist.write_text("original", encoding="utf-8")

    code, _, _, _, _ = run(tmp_path, ["--force"])

    assert code == 0
    assert plistlib.loads(plist.read_bytes())["Label"] == LAUNCHD_LABEL


def test_prints_launchctl_commands_as_text(tmp_path: Path) -> None:
    _, out, _, _, folder = run(tmp_path)

    plist = folder / f"{LAUNCHD_LABEL}.plist"
    lines = out.splitlines()
    assert f"  launchctl bootstrap gui/{UID} {plist}" in lines
    assert f"  launchctl bootout gui/{UID}/{LAUNCHD_LABEL}" in lines


def test_plist_path_with_spaces_is_quoted_in_command(tmp_path: Path) -> None:
    _, out, _, _, folder = run(tmp_path, output=tmp_path / "con espacios")

    plist = folder / f"{LAUNCHD_LABEL}.plist"
    assert f"launchctl bootstrap gui/{UID} '{plist}'" in out


def test_uid_defaults_to_current_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 777)
    root = tmp_path / "p"
    root.mkdir()
    out = io.StringIO()

    schedule_offers(
        [],
        uv_path=UV,
        root=root,
        output_dir=tmp_path / "a",
        out=out,
        err=io.StringIO(),
    )

    assert "gui/777" in out.getvalue()


def test_token_never_in_plist_or_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NOTION_API_TOKEN", TOKEN)

    _, out, err, _, folder = run(tmp_path)

    plist = (folder / f"{LAUNCHD_LABEL}.plist").read_text(encoding="utf-8")
    for text in (plist, out, err):
        assert TOKEN not in text
        assert "NOTION_API_TOKEN" not in text


def test_unknown_option_exits_with_argparse_error(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as caught:
        run(tmp_path, ["--nope"])

    assert caught.value.code == 2


def imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {
        node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    }
    names |= {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    return names


@pytest.mark.parametrize("path", [MODULE, PLIST_MODULE])
def test_modules_do_not_use_subprocess(path: Path) -> None:
    assert not [n for n in imported_names(path) if n.split(".")[0] == "subprocess"]
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = [
        ast.unparse(node)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and any(
            word in ast.unparse(node.func)
            for word in ("system", "popen", "Popen", "spawn", "exec")
        )
    ]
    assert calls == []
    # `launchctl` solo aparece en cadenas impresas, nunca como argumento de proceso.
    assert "shell=True" not in source


def test_scheduling_package_imports_no_other_adapter() -> None:
    names = imported_names(PLIST_MODULE)
    for adapter in ("ai", "storage", "browser", "sources", "notion"):
        assert not [n for n in names if f"infrastructure.{adapter}" in n]


def test_pyproject_declares_script_and_contract_package() -> None:
    data = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))

    assert (
        data["project"]["scripts"]["job-helper-schedule-offers"]
        == "job_helper.bootstrap:schedule_offers"
    )
    modules = [
        m
        for contract in data["tool"]["importlinter"]["contracts"]
        if contract["type"] == "independence"
        for m in contract["modules"]
    ]
    assert "job_helper.infrastructure.scheduling" in modules
