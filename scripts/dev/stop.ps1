# Stops local API, Web, and Supabase processes started by start.ps1 (PowerShell 5.1+).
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
    $pidFile = Join-Path $repoRoot ".cache\dev-pids.json"
    if (Test-Path -LiteralPath $pidFile) {
        $raw = Get-Content -LiteralPath $pidFile -Raw -Encoding UTF8
        $pids = $raw | ConvertFrom-Json
        foreach ($procId in @($pids.api_pid, $pids.web_pid)) {
            if ($procId) {
                # The window may already be closed; a failed taskkill is not an error here.
                $null = Invoke-NativeQuiet { taskkill /PID $procId /T /F }
            }
        }
        Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
    }

    & pnpm exec supabase stop
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    exit 0
} finally {
    Pop-Location
}
