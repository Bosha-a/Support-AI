# Checks local development prerequisites on Windows (PowerShell 5.1+).
$ErrorActionPreference = "Continue"

$failures = @()

# 1. Git
$gitCmd = Get-Command git -ErrorAction SilentlyContinue
if (-not $gitCmd) {
    $failures += "Missing: Git -> winget install Git.Git"
}

# 2. Docker Desktop (running)
$dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCmd) {
    $failures += "Missing: Docker Desktop -> winget install Docker.DockerDesktop"
} else {
    $null = cmd /c "docker info >nul 2>&1"
    if ($LASTEXITCODE -ne 0) {
        $failures += "Not running: Docker Desktop daemon is not reachable -> start Docker Desktop (or install: winget install Docker.DockerDesktop)"
    }
}

# 3. Node.js 24.x
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) {
    $failures += "Missing: Node.js 24 LTS -> winget install OpenJS.NodeJS.LTS"
} else {
    $nodeVersion = (& node -v 2>$null | Select-Object -First 1).ToString().Trim()
    if ($nodeVersion -notmatch "^v24\.") {
        $failures += "Wrong version: Node.js $nodeVersion found (need v24.x) -> winget install OpenJS.NodeJS.LTS"
    }
}

# 4. Corepack & pnpm 9.x
$corepackCmd = Get-Command corepack -ErrorAction SilentlyContinue
$pnpmCmd = Get-Command pnpm -ErrorAction SilentlyContinue
if (-not $corepackCmd) {
    $failures += "Missing: Corepack -> install Node.js 24 LTS and run: corepack enable"
} elseif (-not $pnpmCmd) {
    $failures += "Missing: pnpm 9 -> run: corepack enable; corepack prepare pnpm@9.15.9 --activate"
} else {
    $pnpmVersion = (& pnpm -v 2>$null | Select-Object -First 1).ToString().Trim()
    if ($pnpmVersion -notmatch "^9\.") {
        $failures += "Wrong version: pnpm $pnpmVersion found (need 9.x) -> run: corepack enable; corepack prepare pnpm@9.15.9 --activate"
    }
}

# 5. uv & Python 3.12
$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uvCmd) {
    $failures += "Missing: uv -> winget install astral-sh.uv"
} else {
    $null = cmd /c "uv python find 3.12 >nul 2>&1"
    if ($LASTEXITCODE -ne 0) {
        $failures += "Missing: Python 3.12 (via uv) -> run: uv python install 3.12"
    }
}

if ($failures.Count -gt 0) {
    foreach ($line in $failures) {
        Write-Host $line -ForegroundColor Red
    }
    exit 1
}

Write-Host "All prerequisites OK" -ForegroundColor Green
exit 0
