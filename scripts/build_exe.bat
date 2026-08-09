@echo off
REM Build GameProjectBackupManager.exe with PyInstaller (Windows).
REM Double-click or run from a Developer Command Prompt / PowerShell.

setlocal
cd /d "%~dp0\.."

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_exe.ps1"
if errorlevel 1 (
  echo.
  echo Build failed.
  exit /b 1
)

echo.
echo Output: %CD%\dist\GameProjectBackupManager.exe
endlocal
