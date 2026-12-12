param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\multidataset_v1_localizer_status.json"
$logPath = Join-Path $project "outputs\logs\multidataset_v1_localizer.log"
$checkpointDirectory = Join-Path $project "outputs\checkpoints\segmenter_multidataset_v1"
$sourceCheckpoint = Join-Path $project "outputs\checkpoints\segmenter_forensic_highres256\best_segmenter.pt"
$lastCheckpoint = Join-Path $checkpointDirectory "last_segmenter.pt"
$thresholdReport = Join-Path $checkpointDirectory "threshold_analysis.json"
$externalReport = Join-Path $checkpointDirectory "coverage_external_evaluation.json"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class MultiDatasetExecutionState {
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
    [MultiDatasetExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project
    Write-Status -State "Running" -Stage "Training" -Message "Fine-tuning the localizer on IMD2020 plus Columbia."
    $checkpointArguments = @("--initialize-from", $sourceCheckpoint)
    if (Test-Path -LiteralPath $lastCheckpoint) {
        $checkpointArguments = @("--resume", $lastCheckpoint)
        Write-Host "Resuming multi-dataset checkpoint: $lastCheckpoint"
    }
    & $python -B scripts\train_segmenter.py `
        --model forensic-mobilenet-unet `
        --split-root dataset\splits\multidataset_v1 `
        --checkpoint-dir $checkpointDirectory `
        --epochs 10 `
        --batch-size 4 `
        --image-size 256 `
        --positive-pixel-weight 6 `
        --learning-rate 0.00005 `
        --unfreeze-last-blocks 4 `
        --early-stopping-patience 4 `
        @checkpointArguments `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Multi-dataset localization training failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ThresholdTuning" -Message "Selecting the mask threshold on combined validation only."
    & $python -B scripts\tune_segmenter_threshold.py `
        --checkpoint (Join-Path $checkpointDirectory "best_segmenter.pt") `
        --batch-size 4 `
        --max-authentic-fp 0.10 `
        --output $thresholdReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Multi-dataset threshold tuning failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ExternalEvaluation" -Message "Evaluating the frozen result on COVERAGE without tuning."
    & $python -B scripts\evaluate_coverage_external.py `
        --localizer-threshold-report $thresholdReport `
        --output $externalReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "COVERAGE evaluation failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Completed" -Stage "Complete" -Message "Multi-dataset localizer training, validation, and external evaluation completed."
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [MultiDatasetExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
