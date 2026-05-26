$ErrorActionPreference = "Stop"
$FrontendRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $FrontendRoot
Set-Content .env.local "NEXT_PUBLIC_API_URL=http://127.0.0.1:8010"
if (-not (Test-Path ".\node_modules\.bin\next.cmd")) {
    npm install --no-audit --no-fund --strict-ssl=false
}
npm run dev
