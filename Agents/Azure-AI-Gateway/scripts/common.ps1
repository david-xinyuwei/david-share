# Shared settings of the test scripts. Dot-source it: . "$PSScriptRoot\common.ps1"
# Commands follow the official labs of Azure/aigateway at commit feac191 (PowerShell track).
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
function Need([string]$name) { $v = [Environment]::GetEnvironmentVariable($name); if (-not $v) { throw "Set the environment variable $name (README, step 2)" }; $v }
$RUN      = if ($env:AIGW_OUT) { $env:AIGW_OUT } else { Join-Path (Split-Path -Parent $PSScriptRoot) 'out' }
$LABS     = Need 'AIGW_LABS'
$RG       = Need 'AIGW_RESOURCE_GROUP'
$LOCATION = if ($env:AIGW_LOCATION) { $env:AIGW_LOCATION } else { 'swedencentral' }
$GATEWAY  = Need 'AIGW_GATEWAY'
$FOUNDRY_RG      = $RG
$FOUNDRY_ACCOUNT = Need 'AIGW_FOUNDRY_ACCOUNT'
$PROVIDER = 'foundry-models'
$MINI     = 'gpt-5.4-mini'
$MINI_VERSION = '2026-03-17'
$SOL      = 'gpt-6-sol'
$SOL_VERSION  = '2026-09-22'
[IO.Directory]::CreateDirectory((Join-Path $RUN 'console')) | Out-Null
[IO.Directory]::CreateDirectory((Join-Path $RUN 'raw')) | Out-Null
$TMP = Join-Path $RUN 'tmp'
[IO.Directory]::CreateDirectory($TMP) | Out-Null

# Print the command as typed, so the console log reads like the lab's own steps.
function Show([string]$cmd) { Write-Host ''; Write-Host ("PS> " + $cmd) -ForegroundColor Cyan }
function Stamp([string]$label) { Write-Host ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz'), $label) -ForegroundColor DarkGray }
function SaveRaw([string]$name, $obj) {
  $path = Join-Path $RUN "raw\$name"
  if ($obj -is [string]) { [IO.File]::WriteAllText($path, $obj, [Text.UTF8Encoding]::new($false)) }
  else { [IO.File]::WriteAllText($path, ($obj | ConvertTo-Json -Depth 30), [Text.UTF8Encoding]::new($false)) }
  Write-Host "  saved raw\$name" -ForegroundColor DarkGray
}
function GatewayContext {
  # An az show can return an empty id right after the deployments; retry before trusting it.
  for ($i = 0; $i -lt 3 -and -not $script:GATEWAY_ID; $i++) {
    $script:GATEWAY_ID = az aigateway show -g $RG -n $GATEWAY --query id -o tsv
    if (-not $script:GATEWAY_ID) { Start-Sleep -Seconds 5 }
  }
  if (-not $script:GATEWAY_ID) { throw 'gateway id is empty' }
  $env:AI_GATEWAY_URL = "https://$(az aigateway show -g $RG -n $GATEWAY --query properties.frontend.defaultHostname -o tsv)"
  $script:FOUNDRY_ID = az cognitiveservices account show -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --query id -o tsv
  if (-not $script:FOUNDRY_ID) { throw 'foundry id is empty' }
  $script:MODELS = "$script:GATEWAY_ID/workspaces/default/modelProviders/$PROVIDER/models"
}
function UseKey([string]$name) {
  $env:AI_GATEWAY_API_KEY = az aigateway api-key list-secrets -g $RG --gateway-name $GATEWAY -n $name --query primaryKey -o tsv
  Write-Host "🔑 Key ${name}: in AI_GATEWAY_API_KEY ($($env:AI_GATEWAY_API_KEY.Length) characters, not shown)"
}
# One chat completion through the gateway; returns status, served model, selected headers and the parsed body.
function Chat([string]$model, [string]$prompt, [int]$max = 0, [hashtable]$extra = @{}, [string]$key = $env:AI_GATEWAY_API_KEY, [hashtable]$headers = @{}) {
  $req = @{ model = $model; messages = @(@{ role = 'user'; content = $prompt }) }
  if ($max -gt 0) { $req.max_completion_tokens = $max }
  foreach ($k in $extra.Keys) { $req[$k] = $extra[$k] }
  $body = $req | ConvertTo-Json -Depth 10 -Compress
  $h = @{}
  if ($key) { $h.Authorization = "Bearer $key" }
  foreach ($k in $headers.Keys) { $h[$k] = $headers[$k] }
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $r = Invoke-WebRequest -Method Post -Uri "$($env:AI_GATEWAY_URL.TrimEnd('/'))/default/models/openai/v1/chat/completions" `
    -Headers $h -ContentType 'application/json' -Body $body -SkipHttpErrorCheck
  $sw.Stop()
  $keep = @{}
  foreach ($k in $r.Headers.Keys) { if ($k -match '^(x-ms-|x-ratelimit|retry-after|x-aigw|apim)' -or $k -eq 'Retry-After') { $keep[$k] = ($r.Headers[$k] -join ',') } }
  $parsed = $null
  try { $parsed = $r.Content | ConvertFrom-Json -Depth 30 } catch { $parsed = $r.Content }
  [pscustomobject]@{ status = [int]$r.StatusCode; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 2); headers = $keep; body = $parsed; request = $req }
}
