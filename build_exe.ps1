param(
    [string]$Model = "small",
    [switch]$SkipModelDownload
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PYTHONIOENCODING = "utf-8"
$env:HF_ENDPOINT = if ($env:HF_ENDPOINT) { $env:HF_ENDPOINT } else { "https://hf-mirror.com" }
$env:HF_HUB_DISABLE_XET = if ($env:HF_HUB_DISABLE_XET) { $env:HF_HUB_DISABLE_XET } else { "1" }

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt

if (-not $SkipModelDownload) {
    .\.venv\Scripts\python.exe .\scripts\download_asr_model.py --model $Model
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

Copy-Item .env.example dist\typeless-lite\.env.example -Force

Write-Host ""
Write-Host "Built: $PSScriptRoot\dist\typeless-lite\typeless-lite.exe"
Write-Host "Copy .env.example to .env next to the EXE and fill in your own API key."
