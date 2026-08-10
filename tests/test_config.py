"""Tests for settings persistence."""

from pathlib import Path

from game_backup_manager.config import (
    AppSettings,
    default_backup_folder,
    ensure_backup_folder,
    load_settings,
    save_settings,
)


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


def test_default_backup_folder_uses_documents_or_home():
    path = default_backup_folder()
    assert path.name == "GameProjectBackups"
    assert path.parent in (Path.home() / "Documents", Path.home())


def test_ensure_backup_folder_creates_nested(tmp_path: Path):
    target = tmp_path / "nested" / "Backups"
    created = ensure_backup_folder(target)
    assert created.is_dir()
    assert created == target.resolve()


def test_ensure_backup_folder_uses_default_when_empty(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        "game_backup_manager.config.default_backup_folder",
        lambda: tmp_path / "GameProjectBackups",
    )
    created = ensure_backup_folder("")
    assert created.is_dir()
    assert created.name == "GameProjectBackups"
