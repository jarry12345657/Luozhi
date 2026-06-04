param(
    [string]$Model = "base",
    [switch]$SkipModelDownload,
    [string]$PythonExe = "python",
    [string]$VenvDir = ".venv"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PYTHONIOENCODING = "utf-8"
$env:NO_PROXY = "*"
$env:no_proxy = "*"
$env:HF_ENDPOINT = if ($env:HF_ENDPOINT) { $env:HF_ENDPOINT } else { "https://hf-mirror.com" }
$env:HF_HUB_DISABLE_XET = if ($env:HF_HUB_DISABLE_XET) { $env:HF_HUB_DISABLE_XET } else { "1" }

$venvPython = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    & $PythonExe -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
}

& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install requirements.txt failed" }
& $venvPython -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "pip install requirements-build.txt failed" }

if (-not $SkipModelDownload) {
    & $venvPython .\scripts\download_asr_model.py --model $Model
    if ($LASTEXITCODE -ne 0) { throw "ASR model download failed" }
}

$addData = @()
if (Test-Path "models") {
    $addData += "--add-data"
    $addData += "models;models"
}
$addData += "--add-data"
$addData += ".env.example;."
$addData += "--add-data"
$addData += "env.online-asr.example;."
$addData += "--add-data"
$addData += "env.mimo-token-plan.example;."

& $venvPython -m PyInstaller `
    --noconfirm `
    --clean `
    --noupx `
    --onedir `
    --name kouscribe `
    --hidden-import faster_whisper `
    --hidden-import ctranslate2 `
    --hidden-import sounddevice `
    --collect-all ctranslate2 `
    @addData `
    app.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

Copy-Item .env.example dist\kouscribe\.env.example -Force
Copy-Item env.online-asr.example dist\kouscribe\env.online-asr.example -Force
Copy-Item env.mimo-token-plan.example dist\kouscribe\env.mimo-token-plan.example -Force
Copy-Item run_kouscribe_debug.bat dist\kouscribe\run_kouscribe_debug.bat -Force

Write-Host ""
Write-Host "Built: $PSScriptRoot\dist\kouscribe\kouscribe.exe"
Write-Host "Copy .env.example to .env next to the EXE and fill in your own API key."
