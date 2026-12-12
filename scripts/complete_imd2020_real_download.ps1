param(
    [Parameter(Mandatory = $true)]
    [string]$JobId,

    [Parameter(Mandatory = $true)]
    [string]$TargetDirectory
)

$ErrorActionPreference = 'Stop'
Import-Module BitsTransfer

$expectedFiles = [ordered]@{
    'IMD2020_real_01.zip' = 1960999112
    'IMD2020_real_02.zip' = 1826095143
    'IMD2020_real_03.zip' = 2012552984
    'IMD2020_real_04.zip' = 1446316505
}
$statusPath = Join-Path $TargetDirectory 'download_status.json'
$expectedTotal = ($expectedFiles.Values | Measure-Object -Sum).Sum

function Write-DownloadStatus {
    param(
        [string]$State,
        [string]$Message,
        [object]$BitsJob = $null,
        [object]$Archives = $null
    )

    $transferred = if ($null -ne $BitsJob) { $BitsJob.BytesTransferred } else { $expectedTotal }
    $status = [ordered]@{
        state = $State
        message = $Message
        updated_at = (Get-Date).ToString('o')
        job_id = $JobId
        bytes_transferred = $transferred
        bytes_total = $expectedTotal
        percent = [math]::Round(($transferred / $expectedTotal) * 100, 3)
        archives = $Archives
    }
    $temporaryStatusPath = "$statusPath.tmp"
    $status | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $temporaryStatusPath -Encoding UTF8
    Move-Item -LiteralPath $temporaryStatusPath -Destination $statusPath -Force
}

try {
    while ($true) {
        $job = Get-BitsTransfer | Where-Object { $_.JobId -eq [guid]$JobId }

        if ($null -eq $job) {
            break
        }

        switch ($job.JobState.ToString()) {
            'Transferred' {
                Complete-BitsTransfer -BitsJob $job
                break
            }
            'Error' {
                Write-DownloadStatus -State 'Failed' -Message $job.ErrorDescription -BitsJob $job
                exit 1
            }
            'Cancelled' {
                Write-DownloadStatus -State 'Cancelled' -Message 'The BITS job was cancelled.' -BitsJob $job
                exit 1
            }
            'Suspended' {
                Resume-BitsTransfer -BitsJob $job -Asynchronous
            }
            default {
                Write-DownloadStatus -State $job.JobState.ToString() -Message 'Download is in progress.' -BitsJob $job
            }
        }

        if ($job.JobState.ToString() -eq 'Transferred') {
            break
        }
        Start-Sleep -Seconds 30
    }

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archiveResults = @()
    foreach ($entry in $expectedFiles.GetEnumerator()) {
        $archivePath = Join-Path $TargetDirectory $entry.Key
        if (-not (Test-Path -LiteralPath $archivePath)) {
            throw "Downloaded archive is missing: $archivePath"
        }

        $actualLength = (Get-Item -LiteralPath $archivePath).Length
        if ($actualLength -ne $entry.Value) {
            throw "Size mismatch for $($entry.Key): expected $($entry.Value), got $actualLength"
        }

        $zip = [System.IO.Compression.ZipFile]::OpenRead($archivePath)
        try {
            $entryCount = $zip.Entries.Count
            if ($entryCount -eq 0) {
                throw "ZIP archive has no entries: $($entry.Key)"
            }
        }
        finally {
            $zip.Dispose()
        }

        $archiveResults += [ordered]@{
            file = $entry.Key
            bytes = $actualLength
            zip_entries = $entryCount
            structure_valid = $true
        }
    }

    Write-DownloadStatus -State 'Completed' -Message 'All archives downloaded and passed size and ZIP-structure checks.' -Archives $archiveResults
}
catch {
    Write-DownloadStatus -State 'Failed' -Message $_.Exception.Message
    exit 1
}
