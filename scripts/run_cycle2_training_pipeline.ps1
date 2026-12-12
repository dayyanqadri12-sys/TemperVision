param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\cycle2_training_status.json"
$logDirectory = Join-Path $project "outputs\logs\cycle2_model_pipeline"
$splitRoot = "dataset\splits\imd2020_cycle2_diverse"
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null

$executionStateSource = @"
using System;
using System.Runtime.InteropServices;
public static class CycleTwoExecutionState {
    [DllImport("kernel32.dll")]
    public static extern uint SetThreadExecutionState(uint esFlags);
}
"@
Add-Type -TypeDefinition $executionStateSource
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
    $payload | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $temporary -Encoding UTF8
    Move-Item -LiteralPath $temporary -Destination $statusPath -Force
}

function Invoke-PythonStage {
    param([string]$Stage, [string[]]$Arguments)
    Write-Status -State "Running" -Stage $Stage -Message "Running $Stage."
    $logPath = Join-Path $logDirectory "$Stage.log"
    "`n[$((Get-Date).ToString('o'))] $python -B $($Arguments -join ' ')" |
        Tee-Object -FilePath $logPath -Append
    & $python -B @Arguments 2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "$Stage failed with exit code $LASTEXITCODE. See $logPath"
    }
}

function Read-ValidationResult {
    param([string]$Name, [string]$Directory, [string]$Kind)
    $reportPath = Join-Path $Directory "threshold_analysis.json"
    $report = Get-Content -LiteralPath $reportPath -Raw | ConvertFrom-Json
    $selected = $report.best_macro_f1_threshold
    return [pscustomobject]@{
        Name = $Name
        Kind = $Kind
        Directory = $Directory
        ReportPath = $reportPath
        MacroF1 = [double]$selected.macro_f1
        BalancedAccuracy = [double]$selected.balanced_accuracy
        ManipulatedRecall = [double]$selected.recall
        AuthenticRecall = [double]$selected.specificity
    }
}

function Test-DevelopmentGate {
    param($Metrics)
    return (
        $Metrics.MacroF1 -ge 0.78 -and
        $Metrics.BalancedAccuracy -ge 0.78 -and
        $Metrics.ManipulatedRecall -ge 0.75 -and
        $Metrics.AuthenticRecall -ge 0.75
    )
}

try {
    [CycleTwoExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project

    Invoke-PythonStage -Stage "01_fresh_smoke_test" -Arguments @(
        "scripts\train_classifier.py",
        "--model", "mobilenet-v3-small",
        "--split-root", $splitRoot,
        "--epochs", "1",
        "--batch-size", "4",
        "--image-size", "128",
        "--balancing-strategy", "balanced-epoch",
        "--forensic-augment",
        "--max-train-batches", "2",
        "--max-validation-batches", "2",
        "--checkpoint-dir", "outputs\checkpoints\cycle2_smoke"
    )

    $frozenDirectory = Join-Path $project "outputs\checkpoints\cycle2_frozen"
    Invoke-PythonStage -Stage "02_train_fresh_frozen" -Arguments @(
        "scripts\train_classifier.py",
        "--model", "mobilenet-v3-small",
        "--split-root", $splitRoot,
        "--epochs", "12",
        "--batch-size", "16",
        "--image-size", "224",
        "--learning-rate", "0.001",
        "--balancing-strategy", "balanced-epoch",
        "--forensic-augment",
        "--early-stopping-patience", "4",
        "--lr-reduction-patience", "1",
        "--checkpoint-dir", $frozenDirectory
    )
    Invoke-PythonStage -Stage "03_tune_frozen" -Arguments @(
        "scripts\tune_classifier_threshold.py",
        "--checkpoint", (Join-Path $frozenDirectory "best_classifier.pt"),
        "--batch-size", "16"
    )

    $fineThreeDirectory = Join-Path $project "outputs\checkpoints\cycle2_finetune3"
    Invoke-PythonStage -Stage "04_finetune_three" -Arguments @(
        "scripts\train_classifier.py",
        "--model", "mobilenet-v3-small",
        "--initialize-from", (Join-Path $frozenDirectory "best_classifier.pt"),
        "--unfreeze-last-blocks", "3",
        "--split-root", $splitRoot,
        "--epochs", "10",
        "--batch-size", "8",
        "--image-size", "224",
        "--learning-rate", "0.00002",
        "--balancing-strategy", "balanced-epoch",
        "--forensic-augment",
        "--early-stopping-patience", "3",
        "--lr-reduction-patience", "1",
        "--checkpoint-dir", $fineThreeDirectory
    )
    Invoke-PythonStage -Stage "05_tune_finetune_three" -Arguments @(
        "scripts\tune_classifier_threshold.py",
        "--checkpoint", (Join-Path $fineThreeDirectory "best_classifier.pt"),
        "--batch-size", "16"
    )

    $results = @(
        (Read-ValidationResult -Name "cycle2_frozen" -Directory $frozenDirectory -Kind "single"),
        (Read-ValidationResult -Name "cycle2_finetune3" -Directory $fineThreeDirectory -Kind "single")
    )
    $best = $results | Sort-Object -Property MacroF1 -Descending | Select-Object -First 1
    $fineFiveDirectory = Join-Path $project "outputs\checkpoints\cycle2_finetune5"
    $fineFiveCreated = $false
    if (-not (Test-DevelopmentGate -Metrics $best)) {
        Invoke-PythonStage -Stage "06_finetune_five" -Arguments @(
            "scripts\train_classifier.py",
            "--model", "mobilenet-v3-small",
            "--initialize-from", (Join-Path $frozenDirectory "best_classifier.pt"),
            "--unfreeze-last-blocks", "5",
            "--split-root", $splitRoot,
            "--epochs", "10",
            "--batch-size", "8",
            "--image-size", "224",
            "--learning-rate", "0.000015",
            "--balancing-strategy", "balanced-epoch",
            "--forensic-augment",
            "--early-stopping-patience", "3",
            "--lr-reduction-patience", "1",
            "--checkpoint-dir", $fineFiveDirectory
        )
        Invoke-PythonStage -Stage "07_tune_finetune_five" -Arguments @(
            "scripts\tune_classifier_threshold.py",
            "--checkpoint", (Join-Path $fineFiveDirectory "best_classifier.pt"),
            "--batch-size", "16"
        )
        $fineFiveCreated = $true
        $results += Read-ValidationResult -Name "cycle2_finetune5" -Directory $fineFiveDirectory -Kind "single"
    }

    $ensembleDirectory = Join-Path $project "outputs\checkpoints\cycle2_ensemble"
    $ensembleCheckpoints = @(
        (Join-Path $frozenDirectory "best_classifier.pt"),
        (Join-Path $fineThreeDirectory "best_classifier.pt")
    )
    if ($fineFiveCreated) {
        $ensembleCheckpoints += Join-Path $fineFiveDirectory "best_classifier.pt"
    }
    $ensembleArguments = @(
        "scripts\tune_classifier_ensemble.py",
        "--checkpoints"
    ) + $ensembleCheckpoints + @(
        "--batch-size", "16",
        "--weight-step", "0.1",
        "--output", (Join-Path $ensembleDirectory "threshold_analysis.json")
    )
    Invoke-PythonStage -Stage "08_tune_weighted_ensemble" -Arguments $ensembleArguments
    $results += Read-ValidationResult -Name "cycle2_ensemble" -Directory $ensembleDirectory -Kind "ensemble"
    $best = $results | Sort-Object -Property MacroF1 -Descending | Select-Object -First 1

    $comparisonPath = Join-Path $project "outputs\checkpoints\cycle2_validation_comparison.json"
    $results | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $comparisonPath -Encoding UTF8

    if (Test-DevelopmentGate -Metrics $best) {
        if ($best.Kind -eq "ensemble") {
            Invoke-PythonStage -Stage "09_locked_cycle2_test" -Arguments @(
                "scripts\evaluate_classifier_ensemble.py",
                "--threshold-report", $best.ReportPath,
                "--batch-size", "16",
                "--confirm-final"
            )
        } else {
            Invoke-PythonStage -Stage "09_locked_cycle2_test" -Arguments @(
                "scripts\evaluate_classifier.py",
                "--checkpoint", (Join-Path $best.Directory "best_classifier.pt"),
                "--threshold-report", $best.ReportPath,
                "--batch-size", "16",
                "--confirm-final"
            )
        }
        $testReport = Get-Content -LiteralPath (Join-Path $best.Directory "test_evaluation.json") -Raw | ConvertFrom-Json
        $testMetrics = $testReport.metrics
        $testReady = (
            [double]$testMetrics.macro_f1 -ge 0.75 -and
            [double]$testMetrics.balanced_accuracy -ge 0.75 -and
            [double]$testMetrics.recall -ge 0.70 -and
            [double]$testMetrics.specificity -ge 0.70
        )
        if ($testReady) {
            Write-Status -State "Ready" -Stage "Complete" -Message "Cycle two passed the fresh validation and locked test criteria."
        } else {
            Write-Status -State "NeedsImprovement" -Stage "Complete" -Message "Cycle two passed development but failed its fresh locked test."
        }
    } else {
        Write-Status -State "NeedsImprovement" -Stage "Complete" -Message "Cycle two did not reach the stricter development gate; its test remained locked."
    }
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [CycleTwoExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
