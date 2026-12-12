param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\v4_patch_localizer_status.json"
$logPath = Join-Path $project "outputs\logs\v4_patch_localizer.log"
$checkpointDirectory = Join-Path $project "outputs\checkpoints\segmenter_v4_patch320"
$sourceCheckpoint = Join-Path $project "outputs\checkpoints\segmenter_multidataset_v3_highres320\best_segmenter.pt"
$lastCheckpoint = Join-Path $checkpointDirectory "last_segmenter.pt"
$thresholdReport = Join-Path $checkpointDirectory "threshold_analysis.json"
$classifierReport = Join-Path $project "outputs\checkpoints\classifier_multidataset_v3_forensic\ensemble_compatible_report.json"
$coverageReport = Join-Path $checkpointDirectory "coverage_development_evaluation.json"
$errorDirectory = Join-Path $project "outputs\error_analysis\v4_patch_localizer_validation"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class V4PatchLocalizerExecutionState {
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
    [V4PatchLocalizerExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project
    Write-Status -State "Running" -Stage "Training" -Message "Fine-tuning the localizer on high-resolution edited-region patches."
    $checkpointArguments = @("--initialize-from", $sourceCheckpoint)
    if (Test-Path -LiteralPath $lastCheckpoint) {
        $checkpointArguments = @("--resume", $lastCheckpoint)
        Write-Host "Resuming v4 patch localizer: $lastCheckpoint"
    }

    & $python -B scripts\train_segmenter.py `
        --model forensic-mobilenet-unet `
        --split-root dataset\splits\multidataset_v2 `
        --checkpoint-dir $checkpointDirectory `
        --epochs 5 `
        --batch-size 2 `
        --image-size 320 `
        --patch-canvas-size 640 `
        --positive-crop-probability 0.9 `
        --positive-pixel-weight 6 `
        --learning-rate 0.000005 `
        --unfreeze-last-blocks 4 `
        --balanced-samples-per-class 1500 `
        --source-balanced `
        --source-temperature 0.35 `
        --early-stopping-patience 3 `
        @checkpointArguments `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "V4 patch localizer training failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ThresholdTuning" -Message "Selecting the patch localizer threshold on validation data."
    & $python -B scripts\tune_segmenter_threshold.py `
        --checkpoint (Join-Path $checkpointDirectory "best_segmenter.pt") `
        --batch-size 2 `
        --max-authentic-fp 0.10 `
        --output $thresholdReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "V4 localizer threshold tuning failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ErrorAnalysis" -Message "Comparing per-dataset heatmap errors."
    & $python -B scripts\analyze_model_errors.py `
        --classifier-threshold-report $classifierReport `
        --localizer-threshold-report $thresholdReport `
        --output-dir $errorDirectory `
        --batch-size 4 `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "V4 localizer error analysis failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "DevelopmentEvaluation" -Message "Checking frozen v4 heatmaps on COVERAGE."
    & $python -B scripts\evaluate_coverage_external.py `
        --classifier-threshold-report $classifierReport `
        --localizer-threshold-report $thresholdReport `
        --output $coverageReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "V4 localizer COVERAGE evaluation failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Completed" -Stage "Complete" -Message "V4 patch localizer experiment completed."
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [V4PatchLocalizerExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
