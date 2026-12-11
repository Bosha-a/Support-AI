# Resets the local Supabase database and runs migrations + seed.sql (PowerShell 5.1+).
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Push-Location $repoRoot

try {
    & pnpm exec supabase db reset
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "Database reset" -ForegroundColor Green
    exit 0
} finally {
    Pop-Location
}
