# 시연 서버를 이 PC에서만 연다(127.0.0.1). 시연 스키마는 처음 한 번 자동으로 준비된다.
# 실행: powershell -ExecutionPolicy Bypass -File .\run-local.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    $python = "python"
}

$env:DEMO_MODE = "true"
$env:DEMO_AUTO_SEED = "true"
if (-not $env:DEMO_NOW) {
    $env:DEMO_NOW = "2026-12-21T09:30:00+09:00"
}

& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
