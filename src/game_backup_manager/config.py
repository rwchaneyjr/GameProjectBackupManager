"""Persist simple UI settings (last paths, keep-last count) as JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_KEEP_LAST = 10
CONFIG_FILENAME = "settings.json"
DEFAULT_BACKUP_DIRNAME = "GameProjectBackups"


def default_config_path() -> Path:
    """User config directory for Game Project Backup Manager."""
    base = Path.home() / ".game_project_backup_manager"
    base.mkdir(parents=True, exist_ok=True)
    return base / CONFIG_FILENAME


def default_backup_folder() -> Path:
    """Suggested backup location: Documents/GameProjectBackups (or home fallback)."""
    documents = Path.home() / "Documents"
    if documents.is_dir():
        return documents / DEFAULT_BACKUP_DIRNAME
    return Path.home() / DEFAULT_BACKUP_DIRNAME


def ensure_backup_folder(path: Path | str | None = None) -> Path:
    """
    Create *path* (or the default backup folder) and return the resolved Path.

    Parents are created as needed.
    """
    target = Path(path) if path and str(path).strip() else default_backup_folder()
    target.mkdir(parents=True, exist_ok=True)
    return target.resolve()


@dataclass
class AppSettings:
    project_folder: str = ""
    backup_folder: str = ""
    keep_last: int = DEFAULT_KEEP_LAST

    def validate(self) -> "AppSettings":
        try:
            keep = int(self.keep_last)
        except (TypeError, ValueError):
            keep = DEFAULT_KEEP_LAST
        if keep < 1:
            keep = 1
        if keep > 999:
            keep = 999
        self.keep_last = keep
        self.project_folder = str(self.project_folder or "")
        self.backup_folder = str(self.backup_folder or "")
        return self


def load_settings(path: Path | None = None) -> AppSettings:
    cfg_path = path or default_config_path()
    if not cfg_path.is_file():
        return AppSettings().validate()
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return AppSettings().validate()
    if not isinstance(data, dict):
        return AppSettings().validate()
    return AppSettings(
        project_folder=str(data.get("project_folder", "")),
        backup_folder=str(data.get("backup_folder", "")),
        keep_last=data.get("keep_last", DEFAULT_KEEP_LAST),
    ).validate()


def save_settings(settings: AppSettings, path: Path | None = None) -> Path:
    cfg_path = path or default_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(settings.validate())
    cfg_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return cfg_path
