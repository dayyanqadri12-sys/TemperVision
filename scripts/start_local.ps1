param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$npm = (Get-Command npm.cmd -ErrorAction Stop).Source
$frontend = Join-Path $project "frontend"
$logs = Join-Path $project "outputs\logs"
$statePath = Join-Path $project "outputs\local_servers.json"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python environment missing. Create .venv and install requirements first."
}
if (-not (Test-Path -LiteralPath (Join-Path $frontend "node_modules"))) {
    throw "Frontend packages missing. Run npm install inside frontend first."
}
New-Item -ItemType Directory -Force -Path $logs | Out-Null
Set-Location -LiteralPath $project
& $python -m alembic -c alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }

$backend = Start-Process -FilePath $python `
    -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $project `
    -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logs "backend-local.out.log") `
    -RedirectStandardError (Join-Path $logs "backend-local.err.log") `
    -PassThru
$frontendProcess = Start-Process -FilePath $npm `
    -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--port", "5173") `
    -WorkingDirectory $frontend `
    -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logs "frontend-local.out.log") `
    -RedirectStandardError (Join-Path $logs "frontend-local.err.log") `
    -PassThru

[ordered]@{
    backend_pid = $backend.Id
    frontend_pid = $frontendProcess.Id
    started_at = (Get-Date).ToString("o")
    backend_url = "http://127.0.0.1:8000"
    frontend_url = "http://127.0.0.1:5173"
} | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding UTF8

Write-Host "TamperVision started."
Write-Host "Frontend: http://127.0.0.1:5173"
Write-Host "API docs: http://127.0.0.1:8000/docs"
Write-Host "Logs: $logs"
