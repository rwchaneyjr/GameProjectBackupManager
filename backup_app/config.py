"""Persist user settings between sessions."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


def default_config_path() -> Path:
    """Return the platform config file path."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "GameProjectBackupManager" / "settings.json"


@dataclass
class AppConfig:
    project_folder: str = ""
    backup_folder: str = ""
    max_backups: int = 10
    skip_regenerable: bool = True
    window_geometry: str = ""

    def validate(self) -> None:
        if self.max_backups < 1:
            self.max_backups = 1
        if self.max_backups > 999:
            self.max_backups = 999


@dataclass
class ConfigStore:
    path: Path = field(default_factory=default_config_path)

    def load(self) -> AppConfig:
        if not self.path.is_file():
            return AppConfig()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return AppConfig()
        cfg = AppConfig(
            project_folder=str(data.get("project_folder", "") or ""),
            backup_folder=str(data.get("backup_folder", "") or ""),
            max_backups=int(data.get("max_backups", 10) or 10),
            skip_regenerable=bool(data.get("skip_regenerable", True)),
            window_geometry=str(data.get("window_geometry", "") or ""),
        )
        cfg.validate()
        return cfg

    def save(self, config: AppConfig) -> None:
        config.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(config), indent=2) + "\n",
            encoding="utf-8",
        )
