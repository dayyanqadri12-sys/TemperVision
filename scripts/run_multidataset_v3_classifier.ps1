param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\multidataset_v3_classifier_status.json"
$logPath = Join-Path $project "outputs\logs\multidataset_v3_classifier.log"
$checkpointDirectory = Join-Path $project "outputs\checkpoints\classifier_multidataset_v3_forensic"
$sourceCheckpoint = Join-Path $project "outputs\checkpoints\classifier_multidataset_v2_efficientnet4\best_classifier.pt"
$lastCheckpoint = Join-Path $checkpointDirectory "last_classifier.pt"
$thresholdReport = Join-Path $checkpointDirectory "threshold_analysis.json"
$compatibleReport = Join-Path $checkpointDirectory "ensemble_compatible_report.json"
$localizerReport = Join-Path $project "outputs\checkpoints\segmenter_multidataset_v2\threshold_analysis.json"
$developmentReport = Join-Path $checkpointDirectory "coverage_development_evaluation.json"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class MultiDatasetV3ClassifierExecutionState {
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
    [MultiDatasetV3ClassifierExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project
    Write-Status -State "Running" -Stage "Training" -Message "Training the source-balanced dual-stream forensic classifier."
    $checkpointArguments = @("--initialize-matching-from", $sourceCheckpoint)
    if (Test-Path -LiteralPath $lastCheckpoint) {
        $checkpointArguments = @("--resume", $lastCheckpoint)
        Write-Host "Resuming v3 forensic classifier checkpoint: $lastCheckpoint"
    }

    & $python -B scripts\train_classifier.py `
        --model forensic-efficientnet-b0 `
        --split-root dataset\splits\multidataset_v2 `
        --checkpoint-dir $checkpointDirectory `
        --epochs 10 `
        --batch-size 8 `
        --image-size 224 `
        --balancing-strategy source-balanced-epoch `
        --balanced-samples-per-class 1800 `
        --source-temperature 0.5 `
        --forensic-augment `
        --unfreeze-last-blocks 4 `
        --learning-rate 0.000005 `
        --head-learning-rate 0.0001 `
        --early-stopping-patience 4 `
        --lr-reduction-patience 1 `
        @checkpointArguments `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "Multi-dataset v3 classifier training failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ThresholdTuning" -Message "Selecting the v3 threshold on validation data only."
    & $python -B scripts\tune_classifier_threshold.py `
        --checkpoint (Join-Path $checkpointDirectory "best_classifier.pt") `
        --batch-size 8 `
        --output $thresholdReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "V3 threshold tuning failed with exit code $LASTEXITCODE."
    }

    & $python -B scripts\adapt_single_classifier_report.py `
        --threshold-report $thresholdReport `
        --output $compatibleReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "V3 report adaptation failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "DevelopmentEvaluation" -Message "Comparing the frozen v3 classifier on the COVERAGE development benchmark."
    & $python -B scripts\evaluate_coverage_external.py `
        --classifier-threshold-report $compatibleReport `
        --localizer-threshold-report $localizerReport `
        --output $developmentReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "V3 COVERAGE development evaluation failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Completed" -Stage "Complete" -Message "V3 classifier training, validation, and development evaluation completed."
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [MultiDatasetV3ClassifierExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
