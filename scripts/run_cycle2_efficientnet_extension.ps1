param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\cycle2_extension_status.json"
$logDirectory = Join-Path $project "outputs\logs\cycle2_efficientnet_extension"
$splitRoot = "dataset\splits\imd2020_cycle2_diverse"
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class CycleTwoExtensionExecutionState {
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

function Read-Result {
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

function Test-Gate {
    param($Metrics)
    return (
        $Metrics.MacroF1 -ge 0.78 -and
        $Metrics.BalancedAccuracy -ge 0.78 -and
        $Metrics.ManipulatedRecall -ge 0.75 -and
        $Metrics.AuthenticRecall -ge 0.75
    )
}

try {
    [CycleTwoExtensionExecutionState]::SetThreadExecutionState(
        $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED
    ) | Out-Null
    Set-Location -LiteralPath $project

    $efficientFrozen = Join-Path $project "outputs\checkpoints\cycle2_efficientnet_frozen"
    Invoke-PythonStage -Stage "01_train_efficientnet_frozen" -Arguments @(
        "scripts\train_classifier.py",
        "--model", "efficientnet-b0",
        "--split-root", $splitRoot,
        "--epochs", "12",
        "--batch-size", "16",
        "--image-size", "224",
        "--learning-rate", "0.001",
        "--balancing-strategy", "balanced-epoch",
        "--forensic-augment",
        "--early-stopping-patience", "4",
        "--lr-reduction-patience", "1",
        "--checkpoint-dir", $efficientFrozen
    )
    Invoke-PythonStage -Stage "02_tune_efficientnet_frozen" -Arguments @(
        "scripts\tune_classifier_threshold.py",
        "--checkpoint", (Join-Path $efficientFrozen "best_classifier.pt"),
        "--batch-size", "16"
    )

    $mobileFrozen = Join-Path $project "outputs\checkpoints\cycle2_frozen\best_classifier.pt"
    $mobileFineFive = Join-Path $project "outputs\checkpoints\cycle2_finetune5\best_classifier.pt"
    $ensembleDirectory = Join-Path $project "outputs\checkpoints\cycle2_cross_arch_ensemble"
    Invoke-PythonStage -Stage "03_cross_arch_ensemble" -Arguments @(
        "scripts\tune_classifier_ensemble.py",
        "--checkpoints", $mobileFrozen, $mobileFineFive,
        (Join-Path $efficientFrozen "best_classifier.pt"),
        "--batch-size", "16",
        "--weight-step", "0.1",
        "--output", (Join-Path $ensembleDirectory "threshold_analysis.json")
    )

    $results = @(
        (Read-Result -Name "mobile_ensemble" -Directory (Join-Path $project "outputs\checkpoints\cycle2_ensemble") -Kind "ensemble"),
        (Read-Result -Name "efficientnet_frozen" -Directory $efficientFrozen -Kind "single"),
        (Read-Result -Name "cross_arch_ensemble" -Directory $ensembleDirectory -Kind "ensemble")
    )
    $best = $results | Sort-Object -Property MacroF1 -Descending | Select-Object -First 1

    if (-not (Test-Gate -Metrics $best)) {
        $efficientFine = Join-Path $project "outputs\checkpoints\cycle2_efficientnet_finetune2"
        Invoke-PythonStage -Stage "04_finetune_efficientnet_two" -Arguments @(
            "scripts\train_classifier.py",
            "--model", "efficientnet-b0",
            "--initialize-from", (Join-Path $efficientFrozen "best_classifier.pt"),
            "--unfreeze-last-blocks", "2",
            "--split-root", $splitRoot,
            "--epochs", "10",
            "--batch-size", "8",
            "--image-size", "224",
            "--learning-rate", "0.00001",
            "--balancing-strategy", "balanced-epoch",
            "--forensic-augment",
            "--early-stopping-patience", "3",
            "--lr-reduction-patience", "1",
            "--checkpoint-dir", $efficientFine
        )
        Invoke-PythonStage -Stage "05_tune_efficientnet_two" -Arguments @(
            "scripts\tune_classifier_threshold.py",
            "--checkpoint", (Join-Path $efficientFine "best_classifier.pt"),
            "--batch-size", "16"
        )

        $finalEnsemble = Join-Path $project "outputs\checkpoints\cycle2_cross_arch_ensemble_final"
        Invoke-PythonStage -Stage "06_final_cross_arch_ensemble" -Arguments @(
            "scripts\tune_classifier_ensemble.py",
            "--checkpoints", $mobileFrozen, $mobileFineFive,
            (Join-Path $efficientFrozen "best_classifier.pt"),
            (Join-Path $efficientFine "best_classifier.pt"),
            "--batch-size", "16",
            "--weight-step", "0.1",
            "--output", (Join-Path $finalEnsemble "threshold_analysis.json")
        )
        $results += Read-Result -Name "efficientnet_finetune2" -Directory $efficientFine -Kind "single"
        $results += Read-Result -Name "final_cross_arch_ensemble" -Directory $finalEnsemble -Kind "ensemble"
        $best = $results | Sort-Object -Property MacroF1 -Descending | Select-Object -First 1
    }

    $results | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (
        Join-Path $project "outputs\checkpoints\cycle2_extension_comparison.json"
    ) -Encoding UTF8

    if (Test-Gate -Metrics $best) {
        if ($best.Kind -eq "ensemble") {
            Invoke-PythonStage -Stage "07_locked_cycle2_test" -Arguments @(
                "scripts\evaluate_classifier_ensemble.py",
                "--threshold-report", $best.ReportPath,
                "--batch-size", "16",
                "--confirm-final"
            )
        } else {
            Invoke-PythonStage -Stage "07_locked_cycle2_test" -Arguments @(
                "scripts\evaluate_classifier.py",
                "--checkpoint", (Join-Path $best.Directory "best_classifier.pt"),
                "--threshold-report", $best.ReportPath,
                "--batch-size", "16",
                "--confirm-final"
            )
        }
        $testReport = Get-Content -LiteralPath (Join-Path $best.Directory "test_evaluation.json") -Raw | ConvertFrom-Json
        $test = $testReport.metrics
        $ready = (
            [double]$test.macro_f1 -ge 0.75 -and
            [double]$test.balanced_accuracy -ge 0.75 -and
            [double]$test.recall -ge 0.70 -and
            [double]$test.specificity -ge 0.70
        )
        if ($ready) {
            Write-Status -State "Ready" -Stage "Complete" -Message "Cross-architecture model passed fresh validation and locked test criteria."
        } else {
            Write-Status -State "NeedsImprovement" -Stage "Complete" -Message "Development passed, but the fresh locked test did not."
        }
    } else {
        Write-Status -State "NeedsImprovement" -Stage "Complete" -Message "Cross-architecture experiments did not reach the development gate; test stayed locked."
    }
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
finally {
    [CycleTwoExtensionExecutionState]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
}
