"""Tests for backup create / list / restore / prune."""

from __future__ import annotations

import zipfile
from datetime import date
from pathlib import Path

import pytest

from game_backup_manager.backup import (
    create_backup,
    delete_backup,
    list_backups,
    next_backup_filename,
    parse_backup_filename,
    project_name_from_path,
    prune_backups,
    restore_backup,
    sanitize_project_name,
)


def _make_project(root: Path, name: str = "MyGame") -> Path:
    project = root / name
    (project / "Assets" / "Scripts").mkdir(parents=True)
    (project / "Library" / "Artifacts").mkdir(parents=True)
    (project / "Assets" / "Scripts" / "Game.cs").write_text("// game", encoding="utf-8")
    (project / "Library" / "Artifacts" / "big.bin").write_bytes(b"\x00" * 64)
    (project / "readme.txt").write_text("hello", encoding="utf-8")
    return project


def test_sanitize_and_project_name():
    assert sanitize_project_name("Cool Game!") == "Cool Game!"
    assert sanitize_project_name('bad<>:"/\\|?*name') == "bad_________name"
    assert sanitize_project_name("   ") == "Project"
    assert project_name_from_path(Path("/tmp/Space Shooter")) == "Space Shooter"


def test_next_backup_filename_sequences(tmp_path: Path):
    day = date(2026, 8, 9)
    assert next_backup_filename(tmp_path, "MyGame", on_date=day) == "MyGame_2026-08-09_01.zip"
    (tmp_path / "MyGame_2026-08-09_01.zip").write_bytes(b"PK\x03\x04")
    (tmp_path / "MyGame_2026-08-09_02.zip").write_bytes(b"PK\x03\x04")
    (tmp_path / "Other_2026-08-09_01.zip").write_bytes(b"PK\x03\x04")
    assert next_backup_filename(tmp_path, "MyGame", on_date=day) == "MyGame_2026-08-09_03.zip"


def test_create_backup_skips_library_and_names_zip(tmp_path: Path):
    project = _make_project(tmp_path)
    backup_dir = tmp_path / "backups"
    info = create_backup(project, backup_dir, on_date=date(2026, 8, 9))

    assert info.filename == "MyGame_2026-08-09_01.zip"
    assert info.path.is_file()
    assert info.project_name == "MyGame"

    with zipfile.ZipFile(info.path) as zf:
        names = sorted(zf.namelist())
    assert "MyGame/Assets/Scripts/Game.cs" in names
    assert "MyGame/readme.txt" in names
    assert not any("Library" in n for n in names)


def test_list_filter_and_parse(tmp_path: Path):
    project = _make_project(tmp_path, "Alpha")
    other = _make_project(tmp_path, "Beta")
    backup_dir = tmp_path / "backups"
    a1 = create_backup(project, backup_dir, on_date=date(2026, 8, 9))
    a2 = create_backup(project, backup_dir, on_date=date(2026, 8, 9))
    create_backup(other, backup_dir, on_date=date(2026, 8, 9))

    all_backups = list_backups(backup_dir)
    assert len(all_backups) == 3
    alpha = list_backups(backup_dir, project_name="Alpha")
    assert [b.filename for b in alpha] == [a2.filename, a1.filename]

    parsed = parse_backup_filename(a1.path)
    assert parsed is not None
    assert parsed.sequence == 1
    assert parsed.backup_date == date(2026, 8, 9)


def test_restore_and_delete(tmp_path: Path):
    project = _make_project(tmp_path)
    backup_dir = tmp_path / "backups"
    info = create_backup(project, backup_dir, on_date=date(2026, 1, 1))

    dest = tmp_path / "restored"
    restore_backup(info.path, dest)
    assert (dest / "MyGame" / "Assets" / "Scripts" / "Game.cs").is_file()
    assert not (dest / "MyGame" / "Library").exists()

    delete_backup(info.path)
    assert not info.path.exists()
    assert list_backups(backup_dir) == []


def test_restore_rejects_zip_slip(tmp_path: Path):
    evil = tmp_path / "Evil_2026-08-09_01.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../outside.txt", "pwned")
    with pytest.raises(ValueError, match="Unsafe path"):
        restore_backup(evil, tmp_path / "out")


def test_prune_keeps_last_n(tmp_path: Path):
    project = _make_project(tmp_path)
    backup_dir = tmp_path / "backups"
    created = [
        create_backup(project, backup_dir, on_date=date(2026, 8, day))
        for day in (1, 2, 3, 4, 5)
    ]
    deleted = prune_backups(backup_dir, keep_last=2, project_name="MyGame")
    assert len(deleted) == 3
    remaining = list_backups(backup_dir, project_name="MyGame")
    assert [b.filename for b in remaining] == [
        created[4].filename,
        created[3].filename,
    ]


def test_create_then_prune_via_keep_last_flow(tmp_path: Path):
    project = _make_project(tmp_path)
    backup_dir = tmp_path / "backups"
    for day in (1, 2, 3):
        create_backup(project, backup_dir, on_date=date(2026, 7, day))
        prune_backups(backup_dir, keep_last=2, project_name="MyGame")
    remaining = list_backups(backup_dir, project_name="MyGame")
    assert len(remaining) == 2
    assert remaining[0].backup_date == date(2026, 7, 3)
    assert remaining[1].backup_date == date(2026, 7, 2)
