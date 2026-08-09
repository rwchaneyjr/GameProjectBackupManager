#!/usr/bin/env bash
# Cross-platform PyInstaller helper (on Linux/macOS produces a native binary,
# not a Windows .exe — use scripts/build_exe.ps1 or build_exe.bat on Windows).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

python3 -m pip install --upgrade pip
python3 -m pip install -e ".[dev]"

mkdir -p dist build/pyinstaller
python3 -m PyInstaller \
  --noconfirm \
  --clean \
  --windowed \
  --onefile \
  --name "GameProjectBackupManager" \
  --paths "src" \
  --distpath "dist" \
  --workpath "build/pyinstaller" \
  --specpath "build/pyinstaller" \
  "src/game_backup_manager/__main__.py"

echo "Build OK: $ROOT/dist/GameProjectBackupManager*"
