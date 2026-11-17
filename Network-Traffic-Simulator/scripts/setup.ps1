$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Python launcher 'py' not found. Install Python 3.11+." }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Node.js not found. Install Node.js 20+." }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw "npm not found." }

if (-not (Test-Path "backend\.venv")) { py -3 -m venv backend\.venv }
& ".\backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\backend\.venv\Scripts\python.exe" -m pip install -r backend\requirements.txt

Set-Location frontend
npm install
Set-Location $Root
Write-Host "Setup complete. Run .\scripts\start-backend.ps1 and .\scripts\start-frontend.ps1 in separate terminals." -ForegroundColor Green
