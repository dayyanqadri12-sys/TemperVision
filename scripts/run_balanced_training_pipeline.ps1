param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$preparationStatus = Join-Path $project "dataset\raw\imd2020\real_images_extracted\preparation_status.json"
$pipelineStatus = Join-Path $project "outputs\training_pipeline_status.json"
$logDirectory = Join-Path $project "outputs\logs\balanced_model_pipeline"

New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null

$executionStateSource = @"
using System;
using System.Runtime.InteropServices;
public static class TrainingExecutionState {
    [DllImport("kernel32.dll")]
    public static extern uint SetThreadExecutionState(uint esFlags);
}
"@
Add-Type -TypeDefinition $executionStateSource
$ES_CONTINUOUS = [uint32]2147483648
$ES_SYSTEM_REQUIRED = [uint32]0x00000001
$ES_DISPLAY_REQUIRED = [uint32]0x00000002

function Write-PipelineStatus {
    param(
        [string]$State,
        [string]$Message,
        [string]$Stage = ""
    )

    $payload = [ordered]@{
        state = $State
        stage = $Stage
        message = $Message
        updated_at = (Get-Date).ToString("o")
        process_id = $PID
    }
    $temporary = "$pipelineStatus.tmp"
    $payload | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $temporary -Encoding UTF8
    Move-Item -LiteralPath $temporary -Destination $pipelineStatus -Force
}

function Invoke-PythonStage {
    param(
        [string]$Stage,
        [string[]]$Arguments
    )

    Write-PipelineStatus -State "Running" -Stage $Stage -Message "Running $Stage."
    $logPath = Join-Path $logDirectory "$Stage.log"
    "`n[$((Get-Date).ToString('o'))] $python -B $($Arguments -join ' ')" |
        Tee-Object -FilePath $logPath -Append
    & $python -B @Arguments 2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "$Stage failed with exit code $LASTEXITCODE. See $logPath"
    }
}

function Read-ValidationResult {
    param(
        [string]$Name,
        [string]$CheckpointDirectory
    )

    $reportPath = Join-Path $CheckpointDirectory "threshold_analysis.json"
    $report = Get-Content -LiteralPath $reportPath -Raw | ConvertFrom-Json
    $selected = $report.best_macro_f1_threshold
    return [pscustomobject]@{
        Name = $Name
        Directory = $CheckpointDirectory
        MacroF1 = [double]$selected.macro_f1
        BalancedAccuracy = [double]$selected.balanced_accuracy
        ManipulatedRecall = [double]$selected.recall
        AuthenticRecall = [double]$selected.specificity
    }
}

function Test-Readiness {
    param($Metrics)

    return (
        $Metrics.MacroF1 -ge 0.75 -and
        $Metrics.BalancedAccuracy -ge 0.75 -and
        $Metrics.ManipulatedRecall -ge 0.70 -and
        $Metrics.AuthenticRecall -ge 0.70
    )
}

try {
    [TrainingExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Write-PipelineStatus -State "WaitingForDataset" -Message "Waiting for the verified 35,000-image audit."

    while ($true) {
        if (Test-Path -LiteralPath $preparationStatus) {
            $preparation = Get-Content -LiteralPath $preparationStatus -Raw | ConvertFrom-Json
            if ($preparation.state -eq "Completed") {
                break
            }
            if ($preparation.state -eq "Failed") {
                throw "Dataset preparation failed: $($preparation.message)"
            }
        }
        Start-Sleep -Seconds 20
    }

    Set-Location -LiteralPath $project
    Invoke-PythonStage -Stage "01_create_balanced_splits" -Arguments @(
        "scripts\create_imd2020_balanced_splits.py"
    )
    Invoke-PythonStage -Stage "02_balanced_smoke_test" -Arguments @(
        "scripts\train_classifier.py",
        "--model", "mobilenet-v3-small",
        "--split-root", "dataset\splits\imd2020_balanced",
        "--epochs", "1",
        "--batch-size", "4",
        "--image-size", "128",
        "--balancing-strategy", "none",
        "--augment",
        "--max-train-batches", "2",
        "--max-validation-batches", "2",
        "--checkpoint-dir", "outputs\checkpoints\classifier_mobilenet_balanced_smoke"
    )

    $frozenDirectory = Join-Path $project "outputs\checkpoints\classifier_mobilenet_balanced_frozen"
    Invoke-PythonStage -Stage "03_train_frozen_backbone" -Arguments @(
        "scripts\train_classifier.py",
        "--model", "mobilenet-v3-small",
        "--split-root", "dataset\splits\imd2020_balanced",
        "--epochs", "10",
        "--batch-size", "16",
        "--image-size", "224",
        "--learning-rate", "0.001",
        "--balancing-strategy", "none",
        "--augment",
        "--early-stopping-patience", "3",
        "--lr-reduction-patience", "1",
        "--checkpoint-dir", $frozenDirectory
    )
    Invoke-PythonStage -Stage "04_tune_frozen_threshold" -Arguments @(
        "scripts\tune_classifier_threshold.py",
        "--checkpoint", (Join-Path $frozenDirectory "best_classifier.pt"),
        "--batch-size", "16"
    )

    $fineThreeDirectory = Join-Path $project "outputs\checkpoints\classifier_mobilenet_balanced_finetune3"
    Invoke-PythonStage -Stage "05_finetune_last_three_blocks" -Arguments @(
        "scripts\train_classifier.py",
        "--model", "mobilenet-v3-small",
        "--initialize-from", (Join-Path $frozenDirectory "best_classifier.pt"),
        "--unfreeze-last-blocks", "3",
        "--split-root", "dataset\splits\imd2020_balanced",
        "--epochs", "10",
        "--batch-size", "8",
        "--image-size", "224",
        "--learning-rate", "0.00003",
        "--balancing-strategy", "none",
        "--augment",
        "--early-stopping-patience", "3",
        "--lr-reduction-patience", "1",
        "--checkpoint-dir", $fineThreeDirectory
    )
    Invoke-PythonStage -Stage "06_tune_finetune3_threshold" -Arguments @(
        "scripts\tune_classifier_threshold.py",
        "--checkpoint", (Join-Path $fineThreeDirectory "best_classifier.pt"),
        "--batch-size", "16"
    )

    $results = @(
        (Read-ValidationResult -Name "frozen" -CheckpointDirectory $frozenDirectory),
        (Read-ValidationResult -Name "finetune3" -CheckpointDirectory $fineThreeDirectory)
    )
    $best = $results | Sort-Object -Property MacroF1 -Descending | Select-Object -First 1

    if (-not (Test-Readiness -Metrics $best)) {
        $fineFiveDirectory = Join-Path $project "outputs\checkpoints\classifier_mobilenet_balanced_finetune5"
        Invoke-PythonStage -Stage "07_finetune_last_five_blocks" -Arguments @(
            "scripts\train_classifier.py",
            "--model", "mobilenet-v3-small",
            "--initialize-from", (Join-Path $frozenDirectory "best_classifier.pt"),
            "--unfreeze-last-blocks", "5",
            "--split-root", "dataset\splits\imd2020_balanced",
            "--epochs", "10",
            "--batch-size", "8",
            "--image-size", "224",
            "--learning-rate", "0.00002",
            "--balancing-strategy", "none",
            "--augment",
            "--early-stopping-patience", "3",
            "--lr-reduction-patience", "1",
            "--checkpoint-dir", $fineFiveDirectory
        )
        Invoke-PythonStage -Stage "08_tune_finetune5_threshold" -Arguments @(
            "scripts\tune_classifier_threshold.py",
            "--checkpoint", (Join-Path $fineFiveDirectory "best_classifier.pt"),
            "--batch-size", "16"
        )
        $results += Read-ValidationResult -Name "finetune5" -CheckpointDirectory $fineFiveDirectory
        $best = $results | Sort-Object -Property MacroF1 -Descending | Select-Object -First 1
    }

    $comparisonPath = Join-Path $project "outputs\checkpoints\balanced_validation_comparison.json"
    $results | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $comparisonPath -Encoding UTF8

    if (Test-Readiness -Metrics $best) {
        Invoke-PythonStage -Stage "09_locked_test_evaluation" -Arguments @(
            "scripts\evaluate_classifier.py",
            "--checkpoint", (Join-Path $best.Directory "best_classifier.pt"),
            "--threshold-report", (Join-Path $best.Directory "threshold_analysis.json"),
            "--batch-size", "16",
            "--confirm-final"
        )
        $testReport = Get-Content -LiteralPath (Join-Path $best.Directory "test_evaluation.json") -Raw | ConvertFrom-Json
        $testMetrics = $testReport.metrics
        $testReady = (
            [double]$testMetrics.macro_f1 -ge 0.75 -and
            [double]$testMetrics.balanced_accuracy -ge 0.75 -and
            [double]$testMetrics.recall -ge 0.70 -and
            [double]$testMetrics.specificity -ge 0.70
        )
        if ($testReady) {
            Write-PipelineStatus -State "Ready" -Stage "Complete" -Message "The best model passed validation and the locked test readiness criteria."
        } else {
            Write-PipelineStatus -State "NeedsImprovement" -Stage "Complete" -Message "Validation passed, but the locked test criteria did not."
        }
    } else {
        Write-PipelineStatus -State "NeedsImprovement" -Stage "Complete" -Message "Three controlled experiments finished without meeting the readiness criteria."
    }
}
catch {
    Write-PipelineStatus -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [TrainingExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
