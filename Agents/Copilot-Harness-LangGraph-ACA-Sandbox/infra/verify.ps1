#Requires -Version 7.3
<#
.SYNOPSIS
  Check a deployment of infra/up.ps1 from the caller's side and write a receipt.

.DESCRIPTION
  With your Azure CLI sign-in (tools/sbx.py verify):
    1. the sandbox runs and none of its ports is open;
    2. the egress policy the platform holds is default Deny with only the -AllowHost hosts (none by default); from
       inside, another host, the rates API and the model endpoint get HTTP 403;
    3. one turn of the LangGraph agent with the harness in its process: the agent gets the rates with its own tool,
       the harness writes the file and prints it with bash, every command runs in the sandbox, and the agent reads
       the file back through the sandbox data plane; every rate, amount and date in the file appears in what the
       rate tool returned, and no command of the harness ran on this machine.
  With -Full, two longer checks:
    4. the harness is told to fetch another host. With its own permission rules it refuses the command and nothing
       is sent to the sandbox. With every command approved, the command runs in the sandbox, the sandbox answers
       HTTP 403 and the egress decision log lists the request as denied;
    5. one conversation of two turns: turn 1 in this process, then the sandbox is stopped and resumed and turn 2 runs
       in a new process. The file of turn 1 is still in the sandbox, the LangGraph agent's thread goes on, the new
       process resumes the harness's session, and the harness answers what it wrote in turn 1 without a tool. This
       check starts a new conversation.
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
