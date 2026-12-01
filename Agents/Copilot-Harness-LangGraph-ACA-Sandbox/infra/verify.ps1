#Requires -Version 7.3
<#
.SYNOPSIS
  Check a deployment of infra/up.ps1 from the caller's side and write a receipt.

.DESCRIPTION
  Through the sandbox data plane, with your Azure CLI sign-in (tools/sbx.py verify):
    1. the sandbox runs and none of its ports is open;
    2. the egress policy the platform holds is default Deny with only the model endpoint and the -AllowHost hosts;
       from inside, another host gets HTTP 403, the rates API HTTP 200, the model endpoint HTTP 401 without a token;
    3. one harness turn inside the sandbox: the harness calls the LangGraph agent in the same process, writes the
       file and prints it; every rate, amount and date in the file appears in the LangGraph agent's answer.
  With -Full, two longer checks:
    4. the harness is told to fetch another host. With its own permission rules it refuses the request and the
       command does not run. With every permission request approved, the command runs, the sandbox answers HTTP 403
       and the egress decision log lists the request as denied;
    5. one conversation of two turns with the sandbox stopped and resumed in between: the second turn is served by
       the same process and repeats the first turn's amount without calling a tool. This check ends the running
       conversation and starts a new one.
  The receipt goes to <StateDir>/verify-<time>.json; the exit code is 0 only when every check passes.

.EXAMPLE
  ./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
  ./infra/verify.ps1 -ResourceGroup rg-harness-sandbox -Full
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ResourceGroup,
  [string]$StateDir,
  [switch]$Full
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version 3.0

$root = Split-Path -Parent $PSScriptRoot
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-sandbox') $ResourceGroup }
$outputsFile = Join-Path $StateDir 'outputs.json'
if (-not (Test-Path -LiteralPath $outputsFile)) { throw "$outputsFile not found: run ./infra/up.ps1 -ResourceGroup $ResourceGroup first." }
$o = Get-Content -Raw -LiteralPath $outputsFile | ConvertFrom-Json
$started = Get-Date
$stamp = '{0:yyyyMMdd-HHmmss}' -f $started
$checksFile = Join-Path $StateDir "verify-checks-$stamp.json"
$checks = @()
$status = 'FAIL'
$consoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }  # tools/sbx.py prints UTF-8
try {
  Write-Host "sandbox group $($o.sandboxGroup) in $ResourceGroup ($($o.location))" -ForegroundColor Cyan
  $arguments = @('verify', '--state', $StateDir, '--out', $checksFile) + $(if ($Full) { @('--full') } else { @() })
  & $o.python (Join-Path $root 'tools/sbx.py') @arguments | ForEach-Object { Write-Host $_ }
  if (Test-Path -LiteralPath $checksFile) {
    $checks = @((Get-Content -Raw -LiteralPath $checksFile | ConvertFrom-Json).checks)
    if ($checks.Count -and @($checks | Where-Object { $_.status -ne 'PASS' }).Count -eq 0) { $status = 'PASS' }
  } else {
    $checks = @([ordered]@{ name = 'tools/sbx.py verify wrote its checks'; status = 'FAIL'; detail = "exit $LASTEXITCODE, $checksFile not written" })
  }
} catch {
  $checks += [ordered]@{ name = 'verify.ps1 ran to the end'; status = 'FAIL'; detail = "$($_.Exception.Message)" }
  $status = 'FAIL'
} finally {
  $receipt = [ordered]@{ script = 'infra/verify.ps1'; resourceGroup = $ResourceGroup; sandboxGroup = $o.sandboxGroup; full = [bool]$Full
                         startedAt = $started.ToString('o'); finishedAt = (Get-Date).ToString('o'); status = $status; checks = $checks }
  $file = Join-Path $StateDir "verify-$stamp.json"
  [IO.File]::WriteAllText($file, ($receipt | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
  Write-Host "receipt: $file ($status, $(@($checks).Count) checks)" -ForegroundColor $(if ($status -eq 'PASS') { 'Green' } else { 'Red' })
  try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
if ($status -ne 'PASS') { exit 1 }
