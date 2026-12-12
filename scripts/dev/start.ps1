# Starts local Supabase, FastAPI (:8000), and Next.js (:3000) in separate windows (PowerShell 5.1+).
$ErrorActionPreference = "Stop"

# Windows PowerShell 5.1 turns redirected native stderr into a terminating error when
# $ErrorActionPreference is "Stop". Run probe commands with "Continue" and check the exit code.
function Invoke-NativeQuiet {
    param([scriptblock]$Command)
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = & $Command 2>$null
        return [pscustomobject]@{ Output = $output; ExitCode = $LASTEXITCODE }
    } finally {
        $ErrorActionPreference = $previous
    }
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Push-Location $repoRoot

try {
    $status = Invoke-NativeQuiet { pnpm exec supabase status }
    if ($status.ExitCode -ne 0) {
        & pnpm exec supabase start
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    $cacheDir = Join-Path $repoRoot ".cache"
    if (-not (Test-Path -LiteralPath $cacheDir)) {
        New-Item -ItemType Directory -Path $cacheDir -Force | Out-Null
    }

    $apiDir = Join-Path $repoRoot "apps\api"
    $webDir = Join-Path $repoRoot "apps\web"

    $apiProc = Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-NoExit", "-NoProfile", "-Command", "Set-Location '$apiDir'; uv run python -m app") `
        -PassThru

    $webProc = Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-NoExit", "-NoProfile", "-Command", "Set-Location '$webDir'; pnpm dev") `
        -PassThru

    $pidData = @{
        api_pid = $apiProc.Id
        web_pid = $webProc.Id
    } | ConvertTo-Json
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText((Join-Path $cacheDir "dev-pids.json"), $pidData, $utf8NoBom)

    Write-Host "Marketly El Posts local stack started:" -ForegroundColor Green
    Write-Host "  Web app:          http://localhost:3000"
    Write-Host "  API docs:         http://localhost:8000/api/v1/docs"
    Write-Host "  Supabase Studio:  http://127.0.0.1:54323"
    Write-Host "  Mail viewer:      http://127.0.0.1:54324"
    exit 0
} finally {
    Pop-Location
}
