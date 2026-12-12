param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\segmentation_partial_finetune_status.json"
$logPath = Join-Path $project "outputs\logs\segmentation_partial_finetune.log"
$checkpointDirectory = Join-Path $project "outputs\checkpoints\segmenter_mobilenet_partial4"
$sourceCheckpoint = Join-Path $project "outputs\checkpoints\segmenter_mobilenet_frozen\best_segmenter.pt"
$lastCheckpoint = Join-Path $checkpointDirectory "last_segmenter.pt"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class PartialFineTuneExecutionState {
    [DllImport("kernel32.dll")]
    public static extern uint SetThreadExecutionState(uint esFlags);
}
"@
$ES_CONTINUOUS = [uint32]2147483648
$ES_SYSTEM_REQUIRED = [uint32]1
$ES_DISPLAY_REQUIRED = [uint32]2

function Write-Status {
    param([string]$State, [string]$Stage, [string]$Message)
    $payload = [ordered]@{
        state = $State
        stage = $Stage
        message = $Message
        updated_at = (Get-Date).ToString("o")
        process_id = $PID
    }
    $temporary = "$statusPath.tmp"
    $payload | ConvertTo-Json | Set-Content -LiteralPath $temporary -Encoding UTF8
    Move-Item -LiteralPath $temporary -Destination $statusPath -Force
}

try {
    [PartialFineTuneExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project
    Write-Status -State "Running" -Stage "Training" -Message "Fine-tuning the last four MobileNet encoder blocks."
    $checkpointArguments = @("--initialize-from", $sourceCheckpoint)
    if (Test-Path -LiteralPath $lastCheckpoint) {
        $checkpointArguments = @("--resume", $lastCheckpoint)
        Write-Host "Resuming partial fine-tuning checkpoint: $lastCheckpoint"
    }
    & $python -B scripts\train_segmenter.py `
        --model mobilenet-unet `
        --unfreeze-last-blocks 4 `
        --epochs 8 `
        --batch-size 8 `
        --image-size 128 `
        --positive-pixel-weight 6 `
        --learning-rate 0.0001 `
        --early-stopping-patience 3 `
        --checkpoint-dir $checkpointDirectory `
        @checkpointArguments `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Partial MobileNet segmentation fine-tuning failed with exit code $LASTEXITCODE."
    }
    Write-Status -State "Running" -Stage "ThresholdTuning" -Message "Tuning the partial-fine-tune mask threshold."
    & $python -B scripts\tune_segmenter_threshold.py `
        --checkpoint (Join-Path $checkpointDirectory "best_segmenter.pt") `
        --max-authentic-fp 0.10 `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Partial-fine-tune threshold tuning failed with exit code $LASTEXITCODE."
    }
    Write-Status -State "Completed" -Stage "Complete" -Message "Partial fine-tuning and threshold tuning completed."
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [PartialFineTuneExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
