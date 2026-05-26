$ErrorActionPreference = "Stop"

$pgBin = "C:\Program Files\PostgreSQL\16\bin"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$infraDir = Split-Path -Parent $scriptDir
$dataDir = Join-Path $infraDir "pgdata"
$logFile = Join-Path $dataDir "server.log"

if (-not (Test-Path $dataDir)) {
    throw "PostgreSQL data directory not found: $dataDir"
}

& "$pgBin\pg_ctl.exe" -D $dataDir status *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Host "PostgreSQL already running for $dataDir"
    exit 0
}

& "$pgBin\pg_ctl.exe" -D $dataDir -l $logFile start
& "$pgBin\pg_isready.exe" -h localhost -p 5434
