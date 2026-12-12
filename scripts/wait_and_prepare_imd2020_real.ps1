param(
    [Parameter(Mandatory = $true)]
    [string]$PythonExecutable,

    [Parameter(Mandatory = $true)]
    [string]$DownloadStatus,

    [Parameter(Mandatory = $true)]
    [string]$ArchivesDirectory,

    [Parameter(Mandatory = $true)]
    [string]$ExtractDirectory,

    [Parameter(Mandatory = $true)]
    [string]$PreparationScript
)

$ErrorActionPreference = 'Stop'
$preparationStatus = Join-Path $ExtractDirectory 'preparation_status.json'
$logPath = Join-Path $ArchivesDirectory 'preparation.log'

while ($true) {
    if (Test-Path -LiteralPath $DownloadStatus) {
        $status = Get-Content -LiteralPath $DownloadStatus -Raw | ConvertFrom-Json
        if ($status.state -eq 'Completed') {
            break
        }
        if ($status.state -in @('Failed', 'Cancelled')) {
            throw "Download did not complete: $($status.message)"
        }
    }
    Start-Sleep -Seconds 30
}

& $PythonExecutable -B $PreparationScript `
    --archives-dir $ArchivesDirectory `
    --extract-dir $ExtractDirectory `
    --status $preparationStatus *>> $logPath

if ($LASTEXITCODE -ne 0) {
    throw "Preparation script failed with exit code $LASTEXITCODE. See $logPath"
}
