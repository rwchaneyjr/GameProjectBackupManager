"""Tests for settings persistence."""

from pathlib import Path

from backup_app.config import AppConfig, ConfigStore


def test_round_trip(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "settings.json")
    cfg = AppConfig(
        project_folder=r"C:\Games\MathGame",
        backup_folder=r"D:\Backups",
        max_backups=5,
        skip_regenerable=False,
        window_geometry="800x600",
    )
    store.save(cfg)
    loaded = store.load()
    assert loaded.project_folder == cfg.project_folder
    assert loaded.backup_folder == cfg.backup_folder
    assert loaded.max_backups == 5
    assert loaded.skip_regenerable is False
    assert loaded.window_geometry == "800x600"


def test_missing_file_returns_defaults(tmp_path: Path) -> None:
    store = ConfigStore(path=tmp_path / "missing.json")
    cfg = store.load()
    assert cfg.project_folder == ""
    assert cfg.max_backups == 10
    assert cfg.skip_regenerable is True


def test_corrupt_file_returns_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")
    cfg = ConfigStore(path=path).load()
    assert cfg.max_backups == 10


def test_validate_clamps_max_backups() -> None:
    cfg = AppConfig(max_backups=0)
    cfg.validate()
    assert cfg.max_backups == 1
    cfg = AppConfig(max_backups=5000)
    cfg.validate()
    assert cfg.max_backups == 999
