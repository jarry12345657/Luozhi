param(
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')]
    [string]$Model = "base",
    [switch]$SkipModelDownload,
    [string]$PythonExe = "python",
    [string]$VenvDir = ".venv-build"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PYTHONIOENCODING = "utf-8"

$venvPython = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    & $PythonExe -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed" }
}

& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install requirements.txt failed" }
& $venvPython -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "pip install requirements-build.txt failed" }

if (-not $SkipModelDownload) {
    & $venvPython .\scripts\download_asr_model.py --model $Model
    if ($LASTEXITCODE -ne 0) { throw "ASR model download failed" }
}

$release = Join-Path $PSScriptRoot ("artifacts\release-" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
$env:KOUSCRIBE_BUILD_DIR = Join-Path $release "kouscribe"
$env:KOUSCRIBE_BUILD_MODEL = $Model

& $venvPython .\setup_cxfreeze.py build_exe --silent
if ($LASTEXITCODE -ne 0) { throw "cx_Freeze build failed" }

Write-Host ""
Write-Host "Built: $env:KOUSCRIBE_BUILD_DIR\kouscribe.exe"
Write-Host "Copy .env.example to .env next to the EXE and fill in your own API key."
