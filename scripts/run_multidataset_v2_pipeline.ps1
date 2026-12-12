param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$python = Join-Path $project ".venv\Scripts\python.exe"
$statusPath = Join-Path $project "outputs\multidataset_v2_pipeline_status.json"
$logPath = Join-Path $project "outputs\logs\multidataset_v2_pipeline.log"
$classifierReport = Join-Path $project "outputs\checkpoints\classifier_multidataset_v2_efficientnet4\ensemble_compatible_report.json"
$localizerReport = Join-Path $project "outputs\checkpoints\segmenter_multidataset_v2\threshold_analysis.json"
$externalReport = Join-Path $project "outputs\checkpoints\multidataset_v2_coverage_evaluation.json"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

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
    Set-Location -LiteralPath $project
    Write-Status -State "Running" -Stage "Classifier" -Message "Training the v2 image classifier."
    & (Join-Path $PSScriptRoot "run_multidataset_v2_classifier.ps1") -ProjectRoot $project `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "The v2 classifier stage failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "Localizer" -Message "Training the v2 heatmap model."
    & (Join-Path $PSScriptRoot "run_multidataset_v2_localizer.ps1") -ProjectRoot $project `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "The v2 heatmap stage failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Running" -Stage "ExternalEvaluation" -Message "Evaluating both frozen v2 models once on COVERAGE."
    & $python -B scripts\evaluate_coverage_external.py `
        --classifier-threshold-report $classifierReport `
        --localizer-threshold-report $localizerReport `
        --output $externalReport `
        2>&1 | Tee-Object -FilePath $logPath -Append
    if ($LASTEXITCODE -ne 0) {
        throw "The final COVERAGE evaluation failed with exit code $LASTEXITCODE."
    }

    Write-Status -State "Completed" -Stage "Complete" -Message "V2 training and external evaluation completed."
}
catch {
    Write-Status -State "Failed" -Stage "Error" -Message $_.Exception.Message
    throw
}
