param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\segmentation_training_status.json"
$logPath = Join-Path $project "outputs\logs\segmentation_baseline.log"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class SegmentationExecutionState {
    [DllImport("kernel32.dll")]
    public static extern uint SetThreadExecutionState(uint esFlags);
}
"@
$ES_CONTINUOUS = [uint32]2147483648
$ES_SYSTEM_REQUIRED = [uint32]1
$ES_DISPLAY_REQUIRED = [uint32]2

function Write-Status {
    param([string]$State, [string]$Message)
    $payload = [ordered]@{
        state = $State
        message = $Message
        updated_at = (Get-Date).ToString("o")
        process_id = $PID
    }
    $temporary = "$statusPath.tmp"
    $payload | ConvertTo-Json | Set-Content -LiteralPath $temporary -Encoding UTF8
    Move-Item -LiteralPath $temporary -Destination $statusPath -Force
}

try {
    [SegmentationExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project
    Write-Status -State "Running" -Message "Training the 128px compact U-Net baseline."
    & $python -B scripts\train_segmenter.py `
        --epochs 12 `
        --batch-size 8 `
        --image-size 128 `
        --base-channels 8 `
        --learning-rate 0.001 `
        --positive-pixel-weight 8 `
        --early-stopping-patience 4 `
        --checkpoint-dir outputs\checkpoints\segmenter_unet_baseline `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Segmentation training failed with exit code $LASTEXITCODE."
    }
    Write-Status -State "Completed" -Message "Baseline segmentation training completed."
}
catch {
    Write-Status -State "Failed" -Message $_.Exception.Message
    throw
}
finally {
    [SegmentationExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
