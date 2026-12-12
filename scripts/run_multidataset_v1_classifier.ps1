param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\multidataset_v1_classifier_status.json"
$logPath = Join-Path $project "outputs\logs\multidataset_v1_classifier.log"
$checkpointDirectory = Join-Path $project "outputs\checkpoints\classifier_multidataset_v1_efficientnet4"
$sourceCheckpoint = Join-Path $project "outputs\checkpoints\cycle2_efficientnet_finetune2\best_classifier.pt"
$lastCheckpoint = Join-Path $checkpointDirectory "last_classifier.pt"
$thresholdReport = Join-Path $checkpointDirectory "threshold_analysis.json"
$compatibleReport = Join-Path $checkpointDirectory "ensemble_compatible_report.json"
$localizerReport = Join-Path $project "outputs\checkpoints\segmenter_multidataset_v1\threshold_analysis.json"
$externalReport = Join-Path $checkpointDirectory "coverage_external_evaluation.json"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class MultiDatasetClassifierExecutionState {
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
    [MultiDatasetClassifierExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project
    Write-Status -State "Running" -Stage "Training" -Message "Fine-tuning EfficientNet on IMD2020 plus Columbia."
    $checkpointArguments = @("--initialize-from", $sourceCheckpoint)
    if (Test-Path -LiteralPath $lastCheckpoint) {
        $checkpointArguments = @("--resume", $lastCheckpoint)
        Write-Host "Resuming multi-dataset classifier checkpoint: $lastCheckpoint"
    }
    & $python -B scripts\train_classifier.py `
        --model efficientnet-b0 `
        --split-root dataset\splits\multidataset_v1 `
        --checkpoint-dir $checkpointDirectory `
        --epochs 10 `
        --batch-size 8 `
        --image-size 224 `
        --balancing-strategy balanced-epoch `
        --forensic-augment `
        --unfreeze-last-blocks 4 `
        --learning-rate 0.00001 `
        --early-stopping-patience 4 `
        --lr-reduction-patience 1 `
        @checkpointArguments `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Multi-dataset classifier training failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ThresholdTuning" -Message "Selecting the classifier threshold on combined validation only."
    & $python -B scripts\tune_classifier_threshold.py `
        --checkpoint (Join-Path $checkpointDirectory "best_classifier.pt") `
        --batch-size 8 `
        --output $thresholdReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Classifier threshold tuning failed with exit code $LASTEXITCODE."
    }

    & $python -B scripts\adapt_single_classifier_report.py `
        --threshold-report $thresholdReport `
        --output $compatibleReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Classifier report adaptation failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ExternalEvaluation" -Message "Evaluating frozen multi-dataset models on COVERAGE."
    & $python -B scripts\evaluate_coverage_external.py `
        --classifier-threshold-report $compatibleReport `
        --localizer-threshold-report $localizerReport `
        --output $externalReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "COVERAGE evaluation failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Completed" -Stage "Complete" -Message "Multi-dataset classifier training, validation, and external evaluation completed."
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [MultiDatasetClassifierExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
