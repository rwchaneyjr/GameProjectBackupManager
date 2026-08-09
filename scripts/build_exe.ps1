# Build GameProjectBackupManager.exe with PyInstaller (Windows).
# Usage (from repo root):
#   powershell -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "==> Installing package + PyInstaller"
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

$Dist = Join-Path $Root "dist"
$Build = Join-Path $Root "build"
$SpecWork = Join-Path $Root "build\pyinstaller"
New-Item -ItemType Directory -Force -Path $Dist, $Build, $SpecWork | Out-Null

Write-Host "==> Running PyInstaller"
python -m PyInstaller `
  --noconfirm `
  --clean `
  --windowed `
  --onefile `
  --name "GameProjectBackupManager" `
  --paths "src" `
  --distpath $Dist `
  --workpath $SpecWork `
  --specpath $SpecWork `
  "src\game_backup_manager\__main__.py"

$Exe = Join-Path $Dist "GameProjectBackupManager.exe"
if (-not (Test-Path $Exe)) {
    throw "Build failed: $Exe not found"
}

Write-Host ""
Write-Host "Build OK:"
Write-Host "  $Exe"
Write-Host ""
Write-Host "Copy that .exe anywhere and run it. Settings are stored under:"
Write-Host "  %USERPROFILE%\.game_project_backup_manager\settings.json"
