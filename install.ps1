$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "== Roblox Account Manager setup ==" -ForegroundColor Cyan

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
}

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Không tìm thấy Python trong .venv. Hãy kiểm tra Python đã được cài."
}

Write-Host "Checking Python..."
& $Python --version

Write-Host "No third-party dependencies are required."

New-Item -ItemType Directory -Force -Path "data" | Out-Null
New-Item -ItemType Directory -Force -Path "logs" | Out-Null

Write-Host "Running database tests..."
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Tests failed. See output above." }

Write-Host "Launching application..." -ForegroundColor Green
& $Python -m src.main
