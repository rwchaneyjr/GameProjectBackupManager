# Game Project Backup Manager

A simple Windows desktop app that creates timestamped ZIP backups of game project folders — Unity, Unreal, Godot, Defold, Roblox, or any ordinary folder.

**Version:** 1.0.0

## What it does

1. Choose a **project folder**
2. Choose a **backup location**
3. Click **Create Backup** → makes `ProjectName_YYYY-MM-DD_NN.zip`
4. Browse **previous backups**, then **Restore** or **Delete**
5. Automatically keep only the last **X** backups

Optional: skip regenerable engine folders (`Library`, `Temp`, `.godot`, `Intermediate`, etc.) so backups stay small.

## Run from source

Requires Python 3.10+ with `tkinter` (included with python.org Windows installs; on Debian/Ubuntu install `python3-tk`).

```bash
# optional: create a venv
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
python main.py
```

Settings are saved under:

- Windows: `%APPDATA%\GameProjectBackupManager\settings.json`
- Linux/macOS: `~/.config/GameProjectBackupManager/settings.json`

## Tests

```bash
pip install -r requirements.txt
pytest -q
```

## Windows .exe

GitHub Actions builds a one-file Windows exe on every push:

1. Open the [Actions](https://github.com/rwchaneyjr/GameProjectBackupManager/actions) tab
2. Open the latest **Build Windows exe** run
3. Download the **GameProjectBackupManager-windows** artifact → `GameProjectBackupManager.exe`

Or build locally on a Windows machine:

```bat
scripts\build_windows.bat
```

Or with the included spec (one-file windowed exe):

```bat
pip install pyinstaller
pyinstaller --noconfirm GameProjectBackupManager.spec
```

Output: `dist\GameProjectBackupManager.exe`

## Project layout

```
GameProjectBackupManager/
  main.py                 # entry point
  backup_app/
    core.py               # ZIP create / list / restore / retention
    exclusions.py         # engine folder skip list
    config.py             # settings persistence
    gui.py                # tkinter UI
  tests/
  scripts/build_windows.bat
  GameProjectBackupManager.spec
  requirements.txt
```

## Safety notes

- Restore **replaces** the contents of the project folder after confirmation.
- Backup location cannot sit inside the project folder.
- Archives are written to a temp file then renamed, so a crash mid-zip won’t leave a corrupt final backup.
- Zip path traversal is blocked on extract.

## License

All rights reserved for now — intended as a small paid utility ($5.99–$9.99 range). Adjust before publishing.
