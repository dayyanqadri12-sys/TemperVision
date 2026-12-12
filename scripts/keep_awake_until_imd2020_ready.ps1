param(
    [Parameter(Mandatory = $true)]
    [string]$DownloadStatus,

    [Parameter(Mandatory = $true)]
    [string]$PreparationStatus,

    [Parameter(Mandatory = $true)]
    [string]$KeepAwakeStatus
)

$ErrorActionPreference = 'Stop'

Add-Type @'
using System;
using System.Runtime.InteropServices;

public static class TamperVisionPowerRequest
{
    [Flags]
    public enum ExecutionState : uint
    {
        Continuous = 0x80000000,
        SystemRequired = 0x00000001,
        DisplayRequired = 0x00000002
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern ExecutionState SetThreadExecutionState(ExecutionState state);
}
'@

function Write-KeepAwakeStatus {
    param(
        [string]$State,
        [string]$Message
    )

    [ordered]@{
        state = $State
        message = $Message
        process_id = $PID
        updated_at = (Get-Date).ToString('o')
    } | ConvertTo-Json | Set-Content -LiteralPath $KeepAwakeStatus -Encoding UTF8
}

$activeFlags = [TamperVisionPowerRequest+ExecutionState]::Continuous `
    -bor [TamperVisionPowerRequest+ExecutionState]::SystemRequired `
    -bor [TamperVisionPowerRequest+ExecutionState]::DisplayRequired
$continuousOnly = [TamperVisionPowerRequest+ExecutionState]::Continuous

$result = [TamperVisionPowerRequest]::SetThreadExecutionState($activeFlags)
if ([uint32]$result -eq 0) {
    throw 'Windows rejected the temporary keep-awake request.'
}

Write-KeepAwakeStatus -State 'Active' -Message 'System and display sleep are temporarily disabled for IMD2020 preparation.'

try {
    while ($true) {
        if (Test-Path -LiteralPath $PreparationStatus) {
            $preparation = Get-Content -LiteralPath $PreparationStatus -Raw | ConvertFrom-Json
            if ($preparation.state -in @('Completed', 'Failed', 'Cancelled')) {
                break
            }
        }

        if (Test-Path -LiteralPath $DownloadStatus) {
            $download = Get-Content -LiteralPath $DownloadStatus -Raw | ConvertFrom-Json
            if ($download.state -in @('Failed', 'Cancelled')) {
                break
            }
        }

        Start-Sleep -Seconds 30
    }
}
finally {
    [void][TamperVisionPowerRequest]::SetThreadExecutionState($continuousOnly)
    Write-KeepAwakeStatus -State 'Released' -Message 'The temporary keep-awake request has been released.'
}
