#Requires -Version 7.3
<#
.SYNOPSIS
  Run tools/foundry.py against a deployment of infra/foundry/up.ps1, with that deployment's Python environment and state folder.

.EXAMPLE
  ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask --new "Start over: what can you do?"
  ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry egress
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ResourceGroup,
  [Parameter(Mandatory, Position = 0)][ValidateSet('ask', 'egress', 'hello', 'verify', 'create')][string]$Command,
  [Parameter(ValueFromRemainingArguments)][string[]]$Rest = @(),
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-foundry') $ResourceGroup }
$outputsFile = Join-Path $StateDir 'outputs.json'
if (-not (Test-Path -LiteralPath $outputsFile)) { throw "$outputsFile not found: run ./infra/foundry/up.ps1 -ResourceGroup $ResourceGroup first." }
$python = (Get-Content -Raw -LiteralPath $outputsFile | ConvertFrom-Json).python
$consoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }  # tools/foundry.py prints UTF-8
try {
  & $python (Join-Path $PSScriptRoot 'foundry.py') $Command --state $StateDir @Rest
  $code = $LASTEXITCODE
} finally {
  try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
exit $code
