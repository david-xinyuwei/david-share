#Requires -Version 7.3
<#
.SYNOPSIS
  Delete everything infra/foundry/up.ps1 created: runs infra/down.ps1 with the state folder of this way.

.DESCRIPTION
  infra/down.ps1 deletes the resource group, which holds the Foundry resource with its project, the harness agent and
  the model deployments, purges the soft-deleted Foundry resource so that its name and quota are free again, and checks
  that nothing is left. With -Preview it lists what it would delete and deletes nothing.

.EXAMPLE
  ./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry -Preview
  ./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ResourceGroup,
  [string]$Subscription,
  [string]$StateDir,
  [switch]$Yes,
  [switch]$Preview
)
$ErrorActionPreference = 'Stop'
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-foundry') $ResourceGroup }
$p = @{ ResourceGroup = $ResourceGroup; StateDir = $StateDir; Yes = $Yes; Preview = $Preview }
if ($Subscription) { $p.Subscription = $Subscription }
& (Join-Path (Split-Path -Parent $PSScriptRoot) 'down.ps1') @p
