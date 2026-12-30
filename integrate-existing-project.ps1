$ErrorActionPreference = "Stop"
$PackageRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$TargetRoot = (Get-Location).Path

if (-not (Test-Path (Join-Path $TargetRoot ".git"))) {
    Write-Host "Warning: current folder is not a Git repository (.git not found)." -ForegroundColor Yellow
}
if (-not (Test-Path (Join-Path $TargetRoot ".venv\Scripts\python.exe"))) {
    Write-Host "Creating .venv in current project..."
    python -m venv (Join-Path $TargetRoot ".venv")
}
$Python = Join-Path $TargetRoot ".venv\Scripts\python.exe"

$TargetSrc = Join-Path $TargetRoot "src"
$TargetTests = Join-Path $TargetRoot "tests"
New-Item -ItemType Directory -Force -Path $TargetSrc | Out-Null
New-Item -ItemType Directory -Force -Path $TargetTests | Out-Null
Copy-Item (Join-Path $PackageRoot "src\*") $TargetSrc -Recurse -Force
Copy-Item (Join-Path $PackageRoot "tests\*") $TargetTests -Recurse -Force
Copy-Item (Join-Path $PackageRoot "README.md") (Join-Path $TargetRoot "README.md") -Force
Copy-Item (Join-Path $PackageRoot "requirements.txt") (Join-Path $TargetRoot "requirements.txt") -Force
Copy-Item (Join-Path $PackageRoot "install.ps1") (Join-Path $TargetRoot "install.ps1") -Force

New-Item -ItemType Directory -Force -Path (Join-Path $TargetRoot "data") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $TargetRoot "logs") | Out-Null

Write-Host "Integration complete. Running tests..."
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) {
    throw "Tests failed. See output above."
}
Write-Host "Starting app..."
& $Python -m src.main
