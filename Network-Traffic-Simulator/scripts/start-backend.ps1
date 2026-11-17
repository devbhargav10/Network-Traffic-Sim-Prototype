$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not (Test-Path "backend\.venv\Scripts\python.exe")) { throw "Run .\scripts\setup.ps1 first." }
& ".\backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --app-dir backend --host 127.0.0.1 --port 8010

