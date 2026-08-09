"""Tests for settings persistence."""

from pathlib import Path

from game_backup_manager.config import AppSettings, load_settings, save_settings


def test_save_and_load_roundtrip(tmp_path: Path):
    path = tmp_path / "settings.json"
    settings = AppSettings(
        project_folder=r"C:\Games\MyProject",
        backup_folder=r"D:\Backups",
        keep_last=5,
    )
    save_settings(settings, path)
    loaded = load_settings(path)
    assert loaded.project_folder == r"C:\Games\MyProject"
    assert loaded.backup_folder == r"D:\Backups"
    assert loaded.keep_last == 5


def test_invalid_keep_last_clamped(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_text('{"keep_last": 0, "project_folder": "", "backup_folder": ""}', encoding="utf-8")
    loaded = load_settings(path)
    assert loaded.keep_last == 1

    path.write_text('{"keep_last": "nope"}', encoding="utf-8")
    loaded = load_settings(path)
    assert loaded.keep_last >= 1


def test_missing_file_returns_defaults(tmp_path: Path):
    loaded = load_settings(tmp_path / "missing.json")
    assert loaded.project_folder == ""
    assert loaded.backup_folder == ""
    assert loaded.keep_last == 10
