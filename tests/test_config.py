"""Tests for settings persistence and backup path helpers."""

from pathlib import Path

from game_backup_manager.config import (
    AppSettings,
    compose_backup_folder,
    default_backup_folder,
    default_backup_location,
    ensure_backup_folder,
    load_settings,
    sanitize_folder_name,
    save_settings,
)


def test_save_and_load_roundtrip(tmp_path: Path):
    path = tmp_path / "settings.json"
    settings = AppSettings(
        project_folder=r"C:\Games\MyProject",
        backup_location="D:/Storage",
        backup_name="MyBackups",
        keep_last=5,
    )
    save_settings(settings, path)
    loaded = load_settings(path)
    assert loaded.project_folder == r"C:\Games\MyProject"
    assert Path(loaded.backup_location) == Path("D:/Storage")
    assert loaded.backup_name == "MyBackups"
    assert Path(loaded.backup_folder) == Path("D:/Storage/MyBackups")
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
    assert loaded.backup_name == "GameProjectBackups"
    assert loaded.backup_location
    assert loaded.keep_last == 10


def test_legacy_backup_folder_splits_into_name_and_location(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_text(
        '{"backup_folder": "D:/Storage/CannonBackups", "keep_last": 3}',
        encoding="utf-8",
    )
    loaded = load_settings(path)
    assert loaded.backup_name == "CannonBackups"
    assert loaded.backup_location.replace("\\", "/").rstrip("/") in (
        "D:/Storage",
        "D:\\Storage".replace("\\", "/"),
    )


def test_default_backup_folder_uses_documents_or_home():
    path = default_backup_folder()
    assert path.name == "GameProjectBackups"
    assert path.parent == default_backup_location()


def test_sanitize_and_compose(tmp_path: Path):
    assert sanitize_folder_name('bad<>:"name') == "bad____name"
    assert sanitize_folder_name("   ") == "GameProjectBackups"
    composed = compose_backup_folder(tmp_path, "My Backups")
    assert composed == tmp_path / "My Backups"


def test_ensure_backup_folder_creates_nested(tmp_path: Path):
    target = tmp_path / "D_drive" / "Backups"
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
