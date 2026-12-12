# Idempotent local environment setup for Marketly El Posts (PowerShell 5.1+).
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

function Set-EnvKeysIfNeeded {
    param(
        [string]$FilePath,
        [hashtable]$Updates
    )

    $lines = Get-Content -LiteralPath $FilePath -Encoding UTF8
    $changed = $false
    $result = @()

    foreach ($line in $lines) {
        $updatedLine = $line
        if ($line -match "^([A-Z0-9_]+)=(.*)$") {
            $key = $matches[1]
            $currentVal = $matches[2]
            if ($Updates.ContainsKey($key)) {
                $targetVal = [string]$Updates[$key]
                if ([string]::IsNullOrEmpty($currentVal) -and -not [string]::IsNullOrEmpty($targetVal)) {
                    $updatedLine = "$key=$targetVal"
                    $changed = $true
                }
            }
        }
        $result += $updatedLine
    }

    if ($changed) {
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllLines($FilePath, $result, $utf8NoBom)
    }
}

try {
    & pnpm install --frozen-lockfile
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & uv sync --frozen --directory "apps/api"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & uv sync --frozen --project "scripts/ci"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    $apiEnv = Join-Path $repoRoot "apps\api\.env"
    $apiExample = Join-Path $repoRoot "apps\api\.env.example"
    if (-not (Test-Path -LiteralPath $apiEnv)) {
        Copy-Item -LiteralPath $apiExample -Destination $apiEnv
    }

    $webEnv = Join-Path $repoRoot "apps\web\.env.local"
    $webExample = Join-Path $repoRoot "apps\web\.env.example"
    if (-not (Test-Path -LiteralPath $webEnv)) {
        Copy-Item -LiteralPath $webExample -Destination $webEnv
    }

    $status = Invoke-NativeQuiet { pnpm exec supabase status -o env }
    $supaEnvLines = $status.Output
    if ($status.ExitCode -ne 0) {
        & pnpm exec supabase start
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        $supaEnvLines = & pnpm exec supabase status -o env
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    $supaMap = @{}
    foreach ($entry in $supaEnvLines) {
        if ($entry -match '^([A-Z0-9_]+)="?(.*?)"?$') {
            $supaMap[$matches[1]] = $matches[2]
        }
    }

    $apiUrl = if ($supaMap.ContainsKey("API_URL")) { $supaMap["API_URL"] } else { "" }
    $anonKey = if ($supaMap.ContainsKey("ANON_KEY")) { $supaMap["ANON_KEY"] } else { "" }
    $serviceKey = if ($supaMap.ContainsKey("SERVICE_ROLE_KEY")) { $supaMap["SERVICE_ROLE_KEY"] } else { "" }
    $dbUrl = if ($supaMap.ContainsKey("DB_URL")) { $supaMap["DB_URL"] } else { "" }

    Set-EnvKeysIfNeeded -FilePath $apiEnv -Updates @{
        "SUPABASE_URL"              = $apiUrl
        "SUPABASE_ANON_KEY"         = $anonKey
        "SUPABASE_SERVICE_ROLE_KEY" = $serviceKey
        "DATABASE_URL"              = $dbUrl
    }

    Set-EnvKeysIfNeeded -FilePath $webEnv -Updates @{
        "NEXT_PUBLIC_SUPABASE_URL"      = $apiUrl
        "NEXT_PUBLIC_SUPABASE_ANON_KEY" = $anonKey
    }

    Write-Host "Setup complete" -ForegroundColor Green
    exit 0
} finally {
    Pop-Location
}
