"""Persist simple UI settings (last paths, keep-last count) as JSON."""

from __future__ import annotations

import json
import re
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


def default_backup_location() -> Path:
    """Parent place on disk where the named backup folder is created."""
    documents = Path.home() / "Documents"
    if documents.is_dir():
        return documents
    return Path.home()


def default_backup_folder() -> Path:
    """Suggested backup location: Documents/GameProjectBackups (or home fallback)."""
    return default_backup_location() / DEFAULT_BACKUP_DIRNAME


def sanitize_folder_name(name: str) -> str:
    """Make a short folder name safe for Windows/macOS/Linux paths."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or DEFAULT_BACKUP_DIRNAME


def compose_backup_folder(location: Path | str, name: str) -> Path:
    """Join drive/location + folder name into the final backup directory."""
    parent = Path(location) if str(location).strip() else default_backup_location()
    return parent / sanitize_folder_name(name)


def ensure_backup_folder(path: Path | str | None = None) -> Path:
    """
    Create *path* (or the default backup folder) and return the resolved Path.

    Parents are created as needed.
    """
    target = Path(path) if path and str(path).strip() else default_backup_folder()
    target.mkdir(parents=True, exist_ok=True)
    return target.resolve()


def _split_legacy_backup_folder(backup_folder: str) -> tuple[str, str]:
    """Derive location + name from an older full backup_folder path."""
    if not backup_folder.strip():
        return str(default_backup_location()), DEFAULT_BACKUP_DIRNAME
    path = Path(backup_folder)
    if path.name:
        return str(path.parent), path.name
    return str(default_backup_location()), DEFAULT_BACKUP_DIRNAME


@dataclass
class AppSettings:
    project_folder: str = ""
    backup_folder: str = ""
    backup_location: str = ""
    backup_name: str = ""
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

        # Migrate older settings that only stored a full backup_folder path.
        if not self.backup_location or not self.backup_name:
            loc, name = _split_legacy_backup_folder(str(self.backup_folder or ""))
            if not self.backup_location:
                self.backup_location = loc
            if not self.backup_name:
                self.backup_name = name

        self.backup_location = str(self.backup_location or default_backup_location())
        self.backup_name = sanitize_folder_name(self.backup_name or DEFAULT_BACKUP_DIRNAME)
        composed = compose_backup_folder(self.backup_location, self.backup_name)
        self.backup_folder = str(composed)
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
        backup_location=str(data.get("backup_location", "")),
        backup_name=str(data.get("backup_name", "")),
        keep_last=data.get("keep_last", DEFAULT_KEEP_LAST),
    ).validate()


def save_settings(settings: AppSettings, path: Path | None = None) -> Path:
    cfg_path = path or default_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(settings.validate())
    cfg_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return cfg_path
