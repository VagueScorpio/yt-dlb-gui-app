$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

python -m pip install --upgrade pyinstaller
python -m PyInstaller --clean --noconfirm packaging\yt-dlp-gui.spec

Write-Host "Build complete: dist\yt-dlp-gui.exe"
