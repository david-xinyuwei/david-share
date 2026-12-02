#Requires -Version 7.3
<#
.SYNOPSIS
  Run tools/sbx.py against a deployment of infra/up.ps1, with that deployment's Python environment and state folder:
  ask runs one turn of the LangGraph agent with the Copilot harness in its process, and the harness's commands run in
  the sandbox.

.EXAMPLE
  ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Start over: what can you do?"
  ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
  ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress
  ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop
  ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox resume
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ResourceGroup,
  [Parameter(Mandatory, Position = 0)][ValidateSet('ask', 'status', 'egress', 'stop', 'resume', 'lock', 'hello', 'verify', 'create', 'delete')][string]$Command,
  [Parameter(ValueFromRemainingArguments)][string[]]$Rest = @(),
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-sandbox') $ResourceGroup }
$outputsFile = Join-Path $StateDir 'outputs.json'
if (-not (Test-Path -LiteralPath $outputsFile)) { throw "$outputsFile not found: run ./infra/up.ps1 -ResourceGroup $ResourceGroup first." }
$python = (Get-Content -Raw -LiteralPath $outputsFile | ConvertFrom-Json).python
$consoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }  # tools/sbx.py prints UTF-8; matters when the output is piped or saved
try {
  & $python (Join-Path $PSScriptRoot 'sbx.py') $Command --state $StateDir @Rest
  $code = $LASTEXITCODE
} finally {
  try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
exit $code
