"""Tests for ZIP backup create / list / restore / retention."""

from __future__ import annotations

import zipfile
from datetime import datetime
from pathlib import Path

import pytest

from backup_app.core import (
    BackupError,
    create_backup,
    delete_backup,
    list_backups,
    next_backup_filename,
    project_name_from_path,
    prune_old_backups,
    restore_backup,
)


def _make_project(root: Path, name: str = "MathGame") -> Path:
    project = root / name
    (project / "Assets" / "Scripts").mkdir(parents=True)
    (project / "Assets" / "Scripts" / "Player.cs").write_text("class Player {}", encoding="utf-8")
    (project / "ProjectSettings").mkdir()
    (project / "ProjectSettings" / "ProjectVersion.txt").write_text("2022.3", encoding="utf-8")
    (project / "Library" / "Cache").mkdir(parents=True)
    (project / "Library" / "Cache" / "big.bin").write_bytes(b"x" * 1024)
    (project / "Temp").mkdir()
    (project / "Temp" / "scratch.tmp").write_text("tmp", encoding="utf-8")
    return project


def test_project_name_from_path(tmp_path: Path) -> None:
    project = tmp_path / "My Cool Game"
    project.mkdir()
    assert project_name_from_path(project) == "My Cool Game"


def test_next_backup_filename_increments(tmp_path: Path) -> None:
    when = datetime(2026, 8, 9, 12, 0, 0)
    assert next_backup_filename(tmp_path, "MathGame", when=when) == "MathGame_2026-08-09_01.zip"
    (tmp_path / "MathGame_2026-08-09_01.zip").write_bytes(b"PK\x03\x04")
    (tmp_path / "MathGame_2026-08-09_02.zip").write_bytes(b"PK\x03\x04")
    assert next_backup_filename(tmp_path, "MathGame", when=when) == "MathGame_2026-08-09_03.zip"


def test_create_backup_skips_regenerable(tmp_path: Path) -> None:
    project = _make_project(tmp_path)
    backups = tmp_path / "backups"
    info = create_backup(project, backups, max_backups=10, skip_regenerable=True)

    assert info.path.is_file()
    assert info.path.name.startswith("MathGame_")
    assert info.path.name.endswith(".zip")

    with zipfile.ZipFile(info.path) as zf:
        names = set(zf.namelist())
    assert any(n.endswith("Player.cs") for n in names)
    assert any(n.endswith("ProjectVersion.txt") for n in names)
    assert not any("/Library/" in n or n.endswith("/Library/") for n in names)
    assert not any("/Temp/" in n for n in names)


def test_create_backup_includes_all_when_skip_disabled(tmp_path: Path) -> None:
    project = _make_project(tmp_path)
    backups = tmp_path / "backups"
    info = create_backup(project, backups, skip_regenerable=False)
    with zipfile.ZipFile(info.path) as zf:
        names = zf.namelist()
    assert any("Library" in n for n in names)
    assert any("Temp" in n for n in names)


def test_create_backup_rejects_nested_backup_folder(tmp_path: Path) -> None:
    project = _make_project(tmp_path)
    nested = project / "Backups"
    with pytest.raises(BackupError, match="inside the project"):
        create_backup(project, nested)


def test_list_and_prune(tmp_path: Path) -> None:
    project = _make_project(tmp_path)
    backups = tmp_path / "backups"
    for _ in range(4):
        create_backup(project, backups, max_backups=100, skip_regenerable=True)

    listed = list_backups(backups, "MathGame")
    assert len(listed) == 4
    assert listed[0].path.name.endswith("_04.zip")

    deleted = prune_old_backups(backups, "MathGame", max_backups=2)
    assert len(deleted) == 2
    remaining = list_backups(backups, "MathGame")
    assert len(remaining) == 2
    assert remaining[0].path.name.endswith("_04.zip")
    assert remaining[1].path.name.endswith("_03.zip")


def test_create_backup_applies_retention(tmp_path: Path) -> None:
    project = _make_project(tmp_path)
    backups = tmp_path / "backups"
    for _ in range(3):
        create_backup(project, backups, max_backups=2, skip_regenerable=True)
    assert len(list_backups(backups, "MathGame")) == 2


def test_restore_and_delete(tmp_path: Path) -> None:
    project = _make_project(tmp_path)
    backups = tmp_path / "backups"
    info = create_backup(project, backups, skip_regenerable=True)

    # Mutate project after backup
    (project / "Assets" / "Scripts" / "Player.cs").write_text("CHANGED", encoding="utf-8")
    (project / "Assets" / "Scripts" / "New.cs").write_text("// new", encoding="utf-8")

    restore_backup(info.path, project, clear_destination=True)
    assert (project / "Assets" / "Scripts" / "Player.cs").read_text(encoding="utf-8") == "class Player {}"
    assert not (project / "Assets" / "Scripts" / "New.cs").exists()
    # Library was not in backup; clear + restore should leave it gone
    assert not (project / "Library").exists()

    delete_backup(info.path)
    assert not info.path.exists()
    with pytest.raises(BackupError):
        delete_backup(info.path)


def test_list_filters_by_project(tmp_path: Path) -> None:
    a = _make_project(tmp_path, "GameA")
    b = _make_project(tmp_path, "GameB")
    backups = tmp_path / "backups"
    create_backup(a, backups)
    create_backup(b, backups)
    assert len(list_backups(backups, "GameA")) == 1
    assert len(list_backups(backups, "GameB")) == 1
    assert len(list_backups(backups)) == 2


def test_empty_project_errors(tmp_path: Path) -> None:
    project = tmp_path / "Empty"
    project.mkdir()
    (project / "Library").mkdir()
    (project / "Library" / "x.bin").write_bytes(b"1")
    with pytest.raises(BackupError, match="No files"):
        create_backup(project, tmp_path / "backups", skip_regenerable=True)
