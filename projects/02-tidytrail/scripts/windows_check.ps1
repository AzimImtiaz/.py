# Runs TidyTrail on a new practice folder and checks that no file is lost or changed.
# It only touches the folder "windows-check" next to this project's README.

$ErrorActionPreference = "Stop"
$project = Split-Path $PSScriptRoot
$folder = Join-Path $project "windows-check"
$python = Join-Path $project ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

if (Test-Path $folder) {
    Write-Host "The folder $folder already exists. Delete it or rename it, then try again."
    exit 1
}

function Invoke-TidyTrail {
    & $python -m tidytrail @args
    if ($LASTEXITCODE -ne 0) { throw "This command failed: tidytrail $args" }
}

# A fingerprint and a path for every file, without TidyTrail's own history.
function Get-Snapshot {
    Get-ChildItem $folder -Recurse -File -Force |
        Where-Object { $_.FullName -notlike "*\.tidytrail\*" } |
        Get-FileHash |
        Select-Object Hash, Path
}

function Assert-Same($before, $after, $properties, $step) {
    if (@($before).Count -eq 0) { throw "The practice folder is empty." }
    $difference = Compare-Object $before $after -Property $properties
    if ($difference) {
        $difference | Format-Table | Out-Host
        throw "FAILED: $step"
    }
    Write-Host "OK: $step" -ForegroundColor Green
}

Push-Location $project
try {
    Invoke-TidyTrail demo $folder
    $start = Get-Snapshot

    Invoke-TidyTrail preview $folder
    Assert-Same $start (Get-Snapshot) @("Hash", "Path") "the preview changed nothing"

    Invoke-TidyTrail duplicates $folder --set-aside --yes
    Invoke-TidyTrail tidy $folder --yes
    $tidied = Get-Snapshot
    Assert-Same $start $tidied @("Hash") "every file still exists with the same content"
    if (-not (Compare-Object $start $tidied -Property Path)) { throw "FAILED: nothing was moved" }

    Invoke-TidyTrail undo $folder --yes
    Invoke-TidyTrail undo $folder --yes
    Assert-Same $start (Get-Snapshot) @("Hash", "Path") "undo put every file back"
}
finally {
    Pop-Location
}
Write-Host "All checks passed. You can delete $folder" -ForegroundColor Green
