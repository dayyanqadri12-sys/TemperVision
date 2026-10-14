param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $SupabaseArguments
)

$ErrorActionPreference = "Stop"

$TamperVisionRoot = Split-Path -Parent $PSScriptRoot
$TamperVisionEnvFile = Join-Path $TamperVisionRoot ".env"
$TamperVisionCli = Join-Path $TamperVisionRoot "node_modules\.bin\supabase.cmd"

if (-not (Test-Path $TamperVisionEnvFile)) {
    throw "Missing $TamperVisionEnvFile. Copy .env.example to .env and set DATABASE_URL."
}

$TamperVisionDatabaseLine = Get-Content $TamperVisionEnvFile |
    Where-Object { $_ -match '^DATABASE_URL=' } |
    Select-Object -First 1

if (-not $TamperVisionDatabaseLine) {
    throw "DATABASE_URL is missing from $TamperVisionEnvFile."
}

$TamperVisionDatabaseUrl = $TamperVisionDatabaseLine.Substring("DATABASE_URL=".Length).Trim().Trim('"')
$TamperVisionDatabaseUrl = $TamperVisionDatabaseUrl -replace '^postgresql\+psycopg://', 'postgresql://'

if (-not (Test-Path $TamperVisionCli)) {
    throw "Supabase CLI is not installed. Run npm install from $TamperVisionRoot."
}

$env:SUPABASE_HOME = Join-Path $TamperVisionRoot ".supabase-home"

& $TamperVisionCli @SupabaseArguments --db-url $TamperVisionDatabaseUrl
exit $LASTEXITCODE
