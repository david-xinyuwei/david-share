<#
.SYNOPSIS
Deletes the cloud resources that infra/up.ps1 created and, with -RemoveLocal, everything it put on this computer.

.DESCRIPTION
Only a resource group that carries the tag written by infra/main.bicep is deleted. PowerShell asks before each deletion;
-WhatIf shows what would go without deleting anything.
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param([string] $ResourceGroup, [switch] $RemoveLocal)
$ErrorActionPreference = 'Stop'
$home_ = if ($env:LOCAL_FIRST_HOME) { $env:LOCAL_FIRST_HOME } else { Join-Path $HOME '.foundry-local-first-router' }
$receipt = Join-Path $home_ 'up.json'
if (-not $ResourceGroup -and (Test-Path -LiteralPath $receipt)) { $ResourceGroup = (Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json).resourceGroup }

# Asks Azure CLI a question. Windows PowerShell takes any text on stderr for a failure, so only the exit code counts.
function Read-Az([string[]] $Arguments) {
    $ErrorActionPreference = 'Continue'
    $text = & az @Arguments -o json 2>$null
    if ($LASTEXITCODE -eq 0 -and $text) { return ($text | Out-String | ConvertFrom-Json) }
}

if ($ResourceGroup) {
    $group = Read-Az @('group', 'show', '--name', $ResourceGroup)
    if (-not $group) {
        Write-Host "$ResourceGroup does not exist; nothing to delete in Azure."
    } elseif ($group.tags.purpose -ne 'foundry-local-first-router') {
        throw "$ResourceGroup was not created by infra/up.ps1. Nothing was deleted."
    } elseif ($PSCmdlet.ShouldProcess($ResourceGroup, 'Delete the resource group and purge the Foundry resource in it')) {
        $accounts = @(Read-Az @('cognitiveservices', 'account', 'list', '--resource-group', $ResourceGroup))
        az group delete --name $ResourceGroup --yes
        if ($LASTEXITCODE -ne 0) { throw 'The resource group was not deleted; the message above gives the reason.' }
        foreach ($account in $accounts) { az cognitiveservices account purge --name $account.name --resource-group $ResourceGroup --location $account.location }
        if ((az group exists --name $ResourceGroup) -ne 'false') { throw "$ResourceGroup is still there." }
        Write-Host "$ResourceGroup is deleted."
    }
} else {
    Write-Host 'infra/up.ps1 created nothing in Azure here; nothing to delete there.'
}

if ($RemoveLocal -and (Test-Path -LiteralPath $home_) -and $PSCmdlet.ShouldProcess($home_, 'Delete the settings, the Python environment and both on-device models')) {
    Remove-Item -LiteralPath $home_ -Recurse -Force
    Write-Host "$home_ is deleted."
}
