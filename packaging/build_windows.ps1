param(
    [switch]$SkipFetch
)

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

if (-not $SkipFetch) {
    & $PythonBin packaging\fetch_bundled_tools.py --target win64
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$OrigRequireBundled = $env:REQUIRE_BUNDLED_TOOLS
$OrigQtPlatform = $env:QT_QPA_PLATFORM
$OrigPath = $env:PATH
$ReportPath = Join-Path $RootDir "dist\self_test.json"
try {
    $env:REQUIRE_BUNDLED_TOOLS = "1"
    & $PythonBin -m PyInstaller --clean --noconfirm packaging\yt-dlp-gui.spec
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "Running isolated self-test against dist\yt-dlp-gui.exe ..."
    # Strip Python/yt-dlp/ffmpeg from PATH while keeping Windows system DLL dir
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    $env:QT_QPA_PLATFORM = "offscreen"
    $proc = Start-Process -FilePath (Join-Path $RootDir "dist\yt-dlp-gui.exe") `
        -ArgumentList @("--self-test", "--require-bundled", "--self-test-out", "`"$ReportPath`"") `
        -Wait -PassThru -NoNewWindow
    if ($proc.ExitCode -ne 0) {
        if (Test-Path $ReportPath) { Get-Content $ReportPath }
        throw "Self-test failed with exit code $($proc.ExitCode)"
    }
    Get-Content $ReportPath
} finally {
    $env:PATH = $OrigPath
    if ($null -eq $OrigQtPlatform) { Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue } else { $env:QT_QPA_PLATFORM = $OrigQtPlatform }
    if ($null -eq $OrigRequireBundled) { Remove-Item Env:REQUIRE_BUNDLED_TOOLS -ErrorAction SilentlyContinue } else { $env:REQUIRE_BUNDLED_TOOLS = $OrigRequireBundled }
    Remove-Item -ErrorAction SilentlyContinue $ReportPath
}

Write-Host "Self-contained Windows build complete: dist\yt-dlp-gui.exe"
