$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
$PythonBin = if (Test-Path $VenvPython) { $VenvPython } else { "python" }

& $PythonBin -c "import PySide6" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $PythonBin -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $PythonBin -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $PythonBin -m pip install "pyinstaller>=6.6.0"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $PythonBin -m PyInstaller --clean --noconfirm packaging\yt-dlp-gui.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Build complete: dist\yt-dlp-gui.exe"
