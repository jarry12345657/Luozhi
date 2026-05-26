param(
    [string]$Model = "base",
    [switch]$SkipModelDownload
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PYTHONIOENCODING = "utf-8"
$env:NO_PROXY = "*"
$env:no_proxy = "*"
$env:HF_ENDPOINT = if ($env:HF_ENDPOINT) { $env:HF_ENDPOINT } else { "https://hf-mirror.com" }
$env:HF_HUB_DISABLE_XET = if ($env:HF_HUB_DISABLE_XET) { $env:HF_HUB_DISABLE_XET } else { "1" }

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install requirements.txt failed" }
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "pip install requirements-build.txt failed" }

if (-not $SkipModelDownload) {
    .\.venv\Scripts\python.exe .\scripts\download_asr_model.py --model $Model
    if ($LASTEXITCODE -ne 0) { throw "ASR model download failed" }
}

$addData = @()
if (Test-Path "models") {
    $addData += "--add-data"
    $addData += "models;models"
}
$addData += "--add-data"
$addData += ".env.example;."

.\.venv\Scripts\python.exe -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --name typeless-lite `
    --hidden-import faster_whisper `
    --hidden-import ctranslate2 `
    --hidden-import sounddevice `
    --collect-all ctranslate2 `
    --collect-all onnxruntime `
    @addData `
    app.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

Copy-Item .env.example dist\typeless-lite\.env.example -Force
Copy-Item run_typeless_debug.bat dist\typeless-lite\run_typeless_debug.bat -Force

Write-Host ""
Write-Host "Built: $PSScriptRoot\dist\typeless-lite\typeless-lite.exe"
Write-Host "Copy .env.example to .env next to the EXE and fill in your own API key."
