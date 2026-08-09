@echo off
REM Build a standalone Windows .exe with PyInstaller.
REM Run from the repo root on a Windows machine with Python installed:
REM   scripts\build_windows.bat

setlocal
cd /d "%~dp0\.."

python -m pip install -r requirements.txt
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --name "GameProjectBackupManager" ^
  --paths . ^
  main.py

echo.
echo Built: dist\GameProjectBackupManager\GameProjectBackupManager.exe
echo Or one-folder build under dist\GameProjectBackupManager\
endlocal
