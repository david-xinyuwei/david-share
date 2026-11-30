#Requires -Version 7.3
<#
.SYNOPSIS
  Check a deployment of infra/up.ps1 from the caller's side and write a receipt.

.DESCRIPTION
  A2A endpoint of the LangGraph agent:
    1. the agent card answers without a key (HTTP 200, A2A 1.0 over JSON-RPC);
    2. a message without the key gets HTTP 401;
    3. a message with the key gets HTTP 200 and an answer with a rate date.
  Harness agent (tools/harness.py ask, then tools/harness.py check):
    4. one question through the Foundry agent endpoint; the harness calls FX Desk through the A2A tool, writes the file
       and prints it; every rate, amount and date in the file appears in FX Desk's answer; the container log of the
       LangGraph agent holds the same call.
  The receipt goes to <StateDir>/verify-<time>.json; the exit code is 0 only when every check passes.

.EXAMPLE
  ./infra/verify.ps1 -ResourceGroup rg-harness-a2a
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ResourceGroup,
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version 3.0

$root = Split-Path -Parent $PSScriptRoot
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.foundry-harness-a2a') $ResourceGroup }
$outputsFile = Join-Path $StateDir 'outputs.json'
if (-not (Test-Path -LiteralPath $outputsFile)) { throw "$outputsFile not found: run ./infra/up.ps1 -ResourceGroup $ResourceGroup first." }
$o = Get-Content -Raw -LiteralPath $outputsFile | ConvertFrom-Json
$key = (Get-Content -Raw -LiteralPath $o.keyFile).Trim()
$started = Get-Date
$stamp = '{0:yyyyMMdd-HHmmss}' -f $started
$checks = [Collections.Generic.List[object]]::new()

function Add-Check([string]$Name, [bool]$Ok, [string]$Detail) {
  $checks.Add([ordered]@{ name = $Name; status = $(if ($Ok) { 'PASS' } else { 'FAIL' }); detail = $Detail })
  Write-Host ("{0}  {1}: {2}" -f $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Name, $Detail) -ForegroundColor $(if ($Ok) { 'Green' } else { 'Red' })
}

function Send-A2A([string]$Text, [hashtable]$Headers) {
  $id = [guid]::NewGuid().ToString()
  $body = @{ jsonrpc = '2.0'; id = $id; method = 'SendMessage'
             params = @{ message = @{ messageId = $id; role = 'ROLE_USER'; parts = @(@{ text = $Text }) } } } | ConvertTo-Json -Depth 8
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $r = Invoke-WebRequest -Uri "$($o.appUrl)/" -Method Post -Body $body -ContentType 'application/json; charset=utf-8' `
         -Headers (@{ 'A2A-Version' = '1.0' } + $Headers) -SkipHttpErrorCheck -TimeoutSec 180
  [pscustomobject]@{ Status = [int]$r.StatusCode; Seconds = [Math]::Round($sw.Elapsed.TotalSeconds, 2); Body = $r.Content }
}

$status = 'FAIL'
try {
  Write-Host "A2A endpoint $($o.appUrl)" -ForegroundColor Cyan
  $card = Invoke-WebRequest -Uri "$($o.appUrl)/.well-known/agent-card.json" -SkipHttpErrorCheck -TimeoutSec 60
  $iface = $null
  if ($card.StatusCode -eq 200) { $iface = @(($card.Content | ConvertFrom-Json).supportedInterfaces)[0] }
  Add-Check 'agent card without a key' ($card.StatusCode -eq 200 -and $iface -and $iface.protocolVersion -eq '1.0' -and $iface.protocolBinding -eq 'JSONRPC') `
    "HTTP $($card.StatusCode), A2A $($iface.protocolVersion) $($iface.protocolBinding)"

  $noKey = Send-A2A 'ping' @{}
  Add-Check 'message without the key rejected' ($noKey.Status -eq 401) "HTTP $($noKey.Status)"

  $direct = Send-A2A 'Convert EUR 1,200,000 into USD and CNY at the latest ECB reference rate. Give the rate date.' @{ Authorization = "Bearer $key" }
  $answer = ''
  if ($direct.Status -eq 200) { $answer = (@(($direct.Body | ConvertFrom-Json).result.message.parts) | ForEach-Object { $_.text }) -join "`n" }
  Add-Check 'message with the key answered' ($direct.Status -eq 200 -and $answer -match '\d{4}-\d{2}-\d{2}') `
    "HTTP $($direct.Status) in $($direct.Seconds) s: $(($answer -replace '\s+', ' ').Trim())"

  Write-Host "Harness agent $($o.agentName) in project $($o.projectName)" -ForegroundColor Cyan
  $responseFile = Join-Path $StateDir "harness-$stamp.json"
  & $o.python (Join-Path $root 'tools/harness.py') ask --endpoint $o.projectEndpoint --agent $o.agentName --out $responseFile | Tee-Object -Variable askOut | Out-Host
  $askResult = ($askOut | Select-Object -Last 1) | ConvertFrom-Json
  Add-Check 'harness agent answered through the Foundry agent endpoint' ($LASTEXITCODE -eq 0) `
    "status $($askResult.status) in $($askResult.total_s) s, $($askResult.a2aCalls) A2A call(s), $($askResult.usage.input_tokens) input and $($askResult.usage.output_tokens) output tokens"

  $checkOut = & $o.python (Join-Path $root 'tools/harness.py') check --response $responseFile --app $o.appName `
                --resource-group $ResourceGroup --subscription $o.subscriptionId --out (Join-Path $StateDir "checks-$stamp.json")
  foreach ($c in (($checkOut | Select-Object -Last 1) | ConvertFrom-Json).checks) { Add-Check $c.name ($c.status -eq 'PASS') $c.detail }

  if (@($checks | Where-Object { $_.status -ne 'PASS' }).Count -eq 0) { $status = 'PASS' }
} catch {
  Add-Check 'verify.ps1 ran to the end' $false "$($_.Exception.Message)"
} finally {
  $receipt = [ordered]@{ script = 'infra/verify.ps1'; resourceGroup = $ResourceGroup; appUrl = $o.appUrl; agent = $o.agentName
                         startedAt = $started.ToString('o'); finishedAt = (Get-Date).ToString('o'); status = $status; checks = $checks }
  $file = Join-Path $StateDir "verify-$stamp.json"
  [IO.File]::WriteAllText($file, ($receipt | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
  Write-Host "receipt: $file ($status)"
}
if ($status -ne 'PASS') { exit 1 }
