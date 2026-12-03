# Stage 4f = model router's Messages API (preview) with Claude, on a Foundry resource that already holds Claude
# deployments (ROUTER_CLAUDE_ACCOUNT in ROUTER_CLAUDE_RESOURCE_GROUP; sign in to its subscription first). Stage 4a could
# not deploy Claude in the test subscription (Marketplace refused it). No new resource: model=auto (Auto, preview)
# on the resource endpoint, Microsoft Entra token, two prompts; plus one direct call to ROUTER_CLAUDE_DIRECT_DEPLOYMENT.
$ErrorActionPreference = 'Stop'
$RUN = if ($env:ROUTER_OUT) { $env:ROUTER_OUT } else { Join-Path (Split-Path -Parent $PSScriptRoot) 'out' }
foreach ($n in 'ROUTER_CLAUDE_ACCOUNT', 'ROUTER_CLAUDE_RESOURCE_GROUP') { if (-not [Environment]::GetEnvironmentVariable($n)) { throw "Set the environment variable $n (README, step 2)" } }
$ACCOUNT = $env:ROUTER_CLAUDE_ACCOUNT; $DIRECT = if ($env:ROUTER_CLAUDE_DIRECT_DEPLOYMENT) { $env:ROUTER_CLAUDE_DIRECT_DEPLOYMENT } else { 'claude-opus-5-5-fast' }
foreach ($d in 'console', 'raw') { [IO.Directory]::CreateDirectory((Join-Path $RUN $d)) | Out-Null }
$log = Join-Path $RUN "console\s04f_messages_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')] Stage 4f: Messages API through model router Auto"
  Write-Host "`nPS> az account show --query ""{name:name, user:user.name}"" -o table"
  az account show --query "{name:name, user:user.name}" -o table
  $EP = "https://$ACCOUNT.services.ai.azure.com"
  Write-Host "`nPS> az cognitiveservices account deployment list (Anthropic deployments on $ACCOUNT)"
  $deps = az cognitiveservices account deployment list -g $env:ROUTER_CLAUDE_RESOURCE_GROUP -n $ACCOUNT -o json | ConvertFrom-Json
  $deps | Where-Object { $_.properties.model.format -eq 'Anthropic' } | ForEach-Object { '{0,-28} {1,-22} v{2}  {3} {4}' -f $_.name, $_.properties.model.name, $_.properties.model.version, $_.sku.name, $_.sku.capacity } | Write-Host
  $TOKEN = az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv
  Write-Host "🔑 Entra token for https://ai.azure.com: in a variable ($($TOKEN.Length) characters, not shown)"
  $calls = [System.Collections.Generic.List[object]]::new()
  function Msg([string]$model, [string]$prompt, [string]$label) {
    $h = @{ Authorization = "Bearer $TOKEN"; 'anthropic-version' = '2023-06-01'; 'Foundry-Features' = 'ModelRouterControls=V1Preview' }
    $json = @{ model = $model; max_tokens = 1024; messages = @(@{ role = 'user'; content = $prompt }) } | ConvertTo-Json -Depth 10 -Compress
    Write-Host "`nPS> POST $EP/anthropic/v1/messages  model=$model  max_tokens=1024  '$($prompt.Substring(0, [Math]::Min(60, $prompt.Length)))…'"
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $r = Invoke-WebRequest -Method Post -Uri "$EP/anthropic/v1/messages" -Headers $h -ContentType 'application/json' -Body $json -SkipHttpErrorCheck
    $sw.Stop()
    $obj = try { $r.Content | ConvertFrom-Json -Depth 30 } catch { [string]$r.Content }
    $text = if ([int]$r.StatusCode -eq 200) { (($obj.content | Where-Object type -eq 'text').text -join ' ') } else { [string]$r.Content }
    $d = $obj.model_selection_details.model_router_details
    Write-Host ("HTTP {0}  {1:N2} s  model: {2}  usage in/out: {3}/{4}" -f [int]$r.StatusCode, $sw.Elapsed.TotalSeconds, $obj.model, $obj.usage.input_tokens, $obj.usage.output_tokens)
    if ($d) { Write-Host ("routing: mode {0}  attempts {1}  latency_ms {2}" -f $d.mode, ((@($d.routing_trace) | ForEach-Object { $_.attempts | ForEach-Object { '{0}={1}' -f $_.model, $_.result.status } }) -join ', '), ((@($d.routing_trace) | ForEach-Object { $_.latency_ms }) -join ',')) }
    Write-Host ("🤖 " + ($text -replace '\s+', ' ').Substring(0, [Math]::Min(220, ($text -replace '\s+', ' ').Length)))
    $calls.Add([pscustomobject]@{ label = $label; model_requested = $model; status = [int]$r.StatusCode; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 2)
      model = $obj.model; usage = $obj.usage; routing = $d; headers = @{ 'x-ms-region' = ($r.Headers['x-ms-region'] | Select-Object -First 1) }; response = $obj; time = (Get-Date).ToUniversalTime().ToString('o') })
  }
  Msg 'auto' 'Is 17 a prime number? Answer yes or no.' 'auto simple'
  Msg 'auto' 'Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.' 'auto hard'
  Msg $DIRECT 'Is 17 a prime number? Answer yes or no.' "direct $DIRECT"
  $calls | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath (Join-Path $RUN 'raw\s04f_messages.json') -Encoding utf8
  Write-Host '  saved raw\s04f_messages.json'
  Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')] STAGE4F=DONE"
}
finally { $TOKEN = $null; Stop-Transcript | Out-Null; Write-Host "console log: $log" }
