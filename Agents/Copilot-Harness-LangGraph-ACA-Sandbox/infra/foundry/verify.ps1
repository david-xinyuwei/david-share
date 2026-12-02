#Requires -Version 7.3
<#
.SYNOPSIS
  Check a deployment of infra/foundry/up.ps1 from the caller's side and write a receipt.

.DESCRIPTION
  With your Azure CLI sign-in (tools/foundry.py verify):
    1. the harness agent as Foundry holds it: the Microsoft Copilot harness with the harness's model, no tool of its
       own, built-in web and subagents off;
    2. one turn of the LangGraph agent on this machine in a new conversation: it gets the rates with its own tool, has
       the harness hosted by Foundry write the file and print it, and reads the file back through the harness's shell;
       every rate, amount and date in the file appears in what the LangGraph agent's rate tool returned;
    3. a second turn of the same conversation: the LangGraph thread goes on, and the harness answers from the same
       Foundry conversation what it wrote, without a tool.
  The receipt goes to <StateDir>/verify-<time>.json; the exit code is 0 only when every check passes. The conversation
  of the checks becomes the current one of tools/foundry.ps1 ask.

.EXAMPLE
  ./infra/foundry/verify.ps1 -ResourceGroup rg-harness-foundry
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ResourceGroup,
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version 3.0

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-foundry') $ResourceGroup }
$outputsFile = Join-Path $StateDir 'outputs.json'
if (-not (Test-Path -LiteralPath $outputsFile)) { throw "$outputsFile not found: run ./infra/foundry/up.ps1 -ResourceGroup $ResourceGroup first." }
$o = Get-Content -Raw -LiteralPath $outputsFile | ConvertFrom-Json
$started = Get-Date
$stamp = '{0:yyyyMMdd-HHmmss}' -f $started
$checksFile = Join-Path $StateDir "verify-checks-$stamp.json"
$checks = @()
$status = 'FAIL'
$consoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }  # tools/foundry.py prints UTF-8
try {
  Write-Host "harness agent $($o.harnessAgent) in project $($o.projectName) of $($o.aiName), $ResourceGroup ($($o.location))" -ForegroundColor Cyan
  & $o.python (Join-Path $root 'tools/foundry.py') verify --state $StateDir --out $checksFile | ForEach-Object { Write-Host $_ }
  if (Test-Path -LiteralPath $checksFile) {
    $checks = @((Get-Content -Raw -LiteralPath $checksFile | ConvertFrom-Json).checks)
    if ($checks.Count -and @($checks | Where-Object { $_.status -ne 'PASS' }).Count -eq 0) { $status = 'PASS' }
  } else {
    $checks = @([ordered]@{ name = 'tools/foundry.py verify wrote its checks'; status = 'FAIL'; detail = "exit $LASTEXITCODE, $checksFile not written" })
  }
} catch {
  $checks += [ordered]@{ name = 'verify.ps1 ran to the end'; status = 'FAIL'; detail = "$($_.Exception.Message)" }
  $status = 'FAIL'
} finally {
  $receipt = [ordered]@{ script = 'infra/foundry/verify.ps1'; resourceGroup = $ResourceGroup; harnessAgent = $o.harnessAgent
                         startedAt = $started.ToString('o'); finishedAt = (Get-Date).ToString('o'); status = $status; checks = $checks }
  $file = Join-Path $StateDir "verify-$stamp.json"
  [IO.File]::WriteAllText($file, ($receipt | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
  Write-Host "receipt: $file ($status, $(@($checks).Count) checks)" -ForegroundColor $(if ($status -eq 'PASS') { 'Green' } else { 'Red' })
  try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
if ($status -ne 'PASS') { exit 1 }
