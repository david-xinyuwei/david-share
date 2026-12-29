<#
.SYNOPSIS
Checks the setup: the offline tests first, then real questions through the selector, Foundry Local and the cloud model.

.DESCRIPTION
Writes verify.json next to the settings and exits with 1 when a check fails. The live part asks the cloud model one question.
#>
[CmdletBinding()]
param([switch] $OfflineOnly)
$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $PSScriptRoot
$home_ = if ($env:LOCAL_FIRST_HOME) { $env:LOCAL_FIRST_HOME } else { Join-Path $HOME '.foundry-local-first-router' }
$python = Join-Path $home_ 'venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { Write-Host 'Run ./infra/up.ps1 first.'; exit 1 }
$env:LOCAL_FIRST_HOME = $home_
Push-Location -LiteralPath $repo
try {
    & $python -m unittest discover -s tests
    if ($LASTEXITCODE -ne 0) { exit 1 }
    if ($OfflineOnly) { exit 0 }
    & $python tools/verify.py
    exit $LASTEXITCODE
} finally { Pop-Location }
