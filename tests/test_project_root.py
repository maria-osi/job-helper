"""`find_project_root` localiza la raíz por `pyproject.toml`, desde cualquier punto."""

from pathlib import Path

import pytest

from job_helper.bootstrap.project_root import ProjectRootError, find_project_root


def test_find_project_root_from_subfolder(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    nested = tmp_path / "notebooks" / "deep"
    nested.mkdir(parents=True)

    assert find_project_root(nested) == tmp_path


def test_find_project_root_from_root_itself(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")

    assert find_project_root(tmp_path) == tmp_path


def test_find_project_root_takes_the_nearest_marker(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    inner = tmp_path / "inner"
    inner.mkdir()
    (inner / "pyproject.toml").write_text("", encoding="utf-8")

    assert find_project_root(inner / "src") == inner


def test_find_project_root_without_marker_raises_fixed_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    # Un `pyproject.toml` fuera de `tmp_path` no debe contar: se acota la búsqueda.
    real_is_file = Path.is_file
    monkeypatch.setattr(
        Path,
        "is_file",
        lambda self: real_is_file(self) and tmp_path in self.parents,
    )

    with pytest.raises(ProjectRootError) as error:
        find_project_root(nested)

    assert str(error.value) == "No se pudo localizar la raíz del proyecto."
    assert str(tmp_path) not in str(error.value)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["a"]
