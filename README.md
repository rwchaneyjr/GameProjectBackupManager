# Game Project Backup Manager v1

A small **Python + Tkinter** Windows desktop app for backing up game projects to timestamped ZIP archives, then listing, restoring, deleting, and pruning them.

## Features

- Choose a **project folder** and a **backup folder**
- Create a ZIP named `ProjectName_YYYY-MM-DD_NN.zip` (sequence resets per day)
- **List** backups (optionally filtered to the selected project)
- **Restore** a selected backup into a folder (optional clear-before-restore)
- **Delete** individual backups
- **Keep last X** backups per project (auto-prune after create, or run Prune manually)
- **Skip regenerable engine folders** such as Unity `Library` / `Temp` / `Obj`, Unreal `Intermediate` / `Binaries` / `DerivedDataCache` / `Saved`, Godot `.godot`, plus VCS/IDE junk (`.git`, `.vs`, `__pycache__`, …)

Settings (last folders + keep-last count) are saved to:

`%USERPROFILE%\.game_project_backup_manager\settings.json`

## Requirements

- Python **3.10+** (3.12 recommended)
- Tkinter (included with the official Windows Python installer)
- Optional for packaging: PyInstaller

## Run from source

```bat
git clone <this-repo>
cd GameProjectBackupManager

python -m pip install -e .

python -m game_backup_manager
```

Or after install:

```bat
game-backup-manager
```

## Tests

```bat
python -m pip install -e ".[dev]"
python -m pytest -q
```

## Build a Windows `.exe` (PyInstaller)

On a Windows machine with Python installed:

```bat
scripts\build_exe.bat
```

Or PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1
```

Output:

```text
dist\GameProjectBackupManager.exe
```

The one-file GUI build uses `--windowed` (no console). Copy the `.exe` anywhere; it does not need the Python source tree.

> Note: `scripts/build_exe.sh` exists for non-Windows CI smoke builds. It produces a native binary for the host OS, not a Windows PE `.exe`. Build the Windows executable on Windows with the `.bat` / `.ps1` scripts.

## Backup naming

| Part | Meaning |
|------|---------|
| `ProjectName` | Sanitized name of the project folder |
| `YYYY-MM-DD` | Local date when the backup was created |
| `NN` | Two-digit sequence for that project on that day (`01`…`99`) |

Example: `SpaceShooter_2026-08-09_03.zip`

## Typical workflow

1. Browse to your Unity / Unreal / Godot (or other) project root
2. Type a **Backup name** (folder name), e.g. `CannonBackups`
3. Click **Browse…** next to **Save on drive** and pick Documents, `D:\`, USB, etc.
4. The **Full path** line shows where it will go
5. Click **Create Backup** — the app creates that folder automatically
6. Later: select a row → **Restore Selected** or **Delete Selected**

## Project layout

```text
src/game_backup_manager/   # App package (backup engine + Tk UI)
tests/                     # Pytest suite
scripts/build_exe.*        # PyInstaller helpers
pyproject.toml             # Package metadata
requirements.txt           # Dev/packaging pins
```

## License

MIT
