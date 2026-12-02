#Requires -Version 7.3
<#
.SYNOPSIS
  Run the capability tests of the Copilot harness (tools/caps.py) and the evaluators (tools/evals.py) against a
  deployment of infra/up.ps1, then print the summary.

.DESCRIPTION
  Installs tools/requirements-caps.txt into the deployment's Python environment (mcp for the test MCP server,
  azure-ai-evaluation for the evaluators, aiohttp for the fault proxy), then runs the tests in this order: models,
  subagents, tools, compaction, resume, steering, toolfail (file moved, file renamed), stopped, faults (2 x HTTP 429,
  40 x HTTP 500, 8 x HTTP 500 with the error hook answering retry), otel; then the evaluators and the summary.
  Each test writes its record to <StateDir>/caps, and this script writes a receipt there. The stopped test stops the
  sandbox and resumes it. The exit code is 0 only when every test that ran and the evaluator run pass.

.EXAMPLE
  ./tools/caps.ps1 -ResourceGroup rg-harness-sandbox
  ./tools/caps.ps1 -ResourceGroup rg-harness-sandbox -Test models, tools
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ResourceGroup,
  [ValidateSet('models', 'subagents', 'tools', 'compaction', 'resume', 'steering', 'toolfail', 'stopped', 'faults', 'otel', 'evals')]
  [string[]]$Test = @('models', 'subagents', 'tools', 'compaction', 'resume', 'steering', 'toolfail', 'stopped', 'faults', 'otel', 'evals'),
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-sandbox') $ResourceGroup }
$outputsFile = Join-Path $StateDir 'outputs.json'
if (-not (Test-Path -LiteralPath $outputsFile)) { throw "$outputsFile not found: run ./infra/up.ps1 -ResourceGroup $ResourceGroup first." }
$python = (Get-Content -Raw -LiteralPath $outputsFile | ConvertFrom-Json).python
$root = Split-Path -Parent $PSScriptRoot
$caps = Join-Path $root 'tools/caps.py'
$runs = [ordered]@{
  models     = @(, [string[]]@('models'))
  subagents  = @(, [string[]]@('subagents'))
  tools      = @(, [string[]]@('tools'))
  compaction = @(, [string[]]@('compaction'))
  resume     = @(, [string[]]@('resume'))
  steering   = @(, [string[]]@('steering'))
  toolfail   = @([string[]]@('toolfail', '--variant', 'moved'), [string[]]@('toolfail', '--variant', 'renamed'))
  stopped    = @(, [string[]]@('stopped'))
  faults     = @([string[]]@('faults', '--status', '429', '--fail', '2'), [string[]]@('faults', '--status', '500', '--fail', '40'),
                 [string[]]@('faults', '--status', '500', '--fail', '8', '--hook-retry', '5'))
  otel       = @(, [string[]]@('otel'))
}
$started = Get-Date
$results = [Collections.Generic.List[object]]::new()
$consoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }  # the tests print UTF-8
try {
  Write-Host 'installing tools/requirements-caps.txt into the deployment''s Python environment' -ForegroundColor Cyan
  & $python -m pip install --quiet --disable-pip-version-check -r (Join-Path $root 'tools/requirements.txt') -r (Join-Path $root 'tools/requirements-caps.txt') |
    ForEach-Object { Write-Host $_ }
  if ($LASTEXITCODE -ne 0) { throw 'pip install -r tools/requirements-caps.txt failed' }
  foreach ($name in $runs.Keys) {
    if ($Test -notcontains $name) { continue }
    foreach ($arguments in $runs[$name]) {
      $t = Get-Date
      Write-Host ("[{0:HH:mm:ss}] caps.py {1}" -f $t, ($arguments -join ' ')) -ForegroundColor Cyan
      & $python $caps @arguments --state $StateDir | ForEach-Object { Write-Host $_ }
      $results.Add([ordered]@{ run = "caps.py $($arguments -join ' ')"; exit = $LASTEXITCODE; seconds = [Math]::Round(((Get-Date) - $t).TotalSeconds, 1) })
    }
  }
  if ($Test -contains 'evals') {
    $t = Get-Date
    Write-Host ("[{0:HH:mm:ss}] evals.py" -f $t) -ForegroundColor Cyan
    & $python (Join-Path $root 'tools/evals.py') --state $StateDir | ForEach-Object { Write-Host $_ }
    $results.Add([ordered]@{ run = 'evals.py'; exit = $LASTEXITCODE; seconds = [Math]::Round(((Get-Date) - $t).TotalSeconds, 1) })
  }
  Write-Host 'summary: the latest record of each test' -ForegroundColor Cyan
  & $python $caps summary --state $StateDir | ForEach-Object { Write-Host $_ }
} finally {
  $failed = @($results | Where-Object { $_.exit -ne 0 })
  $status = if ($results.Count -and -not $failed.Count) { 'PASS' } else { 'FAIL' }
  $receipt = [ordered]@{ script = 'tools/caps.ps1'; resourceGroup = $ResourceGroup; tests = $Test; startedAt = $started.ToString('o')
                         finishedAt = (Get-Date).ToString('o'); minutes = [Math]::Round(((Get-Date) - $started).TotalMinutes, 1); status = $status; runs = $results }
  $file = Join-Path (Join-Path $StateDir 'caps') ('caps-run-{0:yyyyMMdd-HHmmss}.json' -f $started)
  New-Item -ItemType Directory -Force -Path (Split-Path $file) | Out-Null
  [IO.File]::WriteAllText($file, ($receipt | ConvertTo-Json -Depth 5), [Text.UTF8Encoding]::new($false))
  Write-Host "receipt: $file ($status, $($results.Count) runs, $($failed.Count) not passed)" -ForegroundColor $(if ($status -eq 'PASS') { 'Green' } else { 'Red' })
  try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
if ($status -ne 'PASS') { exit 1 }
