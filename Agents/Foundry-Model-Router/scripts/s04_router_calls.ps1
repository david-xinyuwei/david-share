# Stage 4b = model router calls per Microsoft Learn "Call model router with Responses, Chat Completions, or Messages"
# and "Get per-request routing details": Responses API (GA) on the router deployment, multi-turn and a function tool,
# Auto (preview), and the Foundry-Features header for routing metadata. Reuse of our own deployments is checked
# afterwards from Azure Monitor (s04d_metrics.py); this stage records the window it sends traffic in.
param([switch]$Messages)
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s04_router_calls_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 4b: model router calls'
  $window = @{ start = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') }
  $EP = "https://$FOUNDRY_ACCOUNT.services.ai.azure.com"
  # The account has disableLocalAuth=true (no keys), so every call uses a Microsoft Entra token with scope https://ai.azure.com
  $script:TOKEN = az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv
  Write-Host "🔑 Entra token for https://ai.azure.com: in a variable ($($script:TOKEN.Length) characters, not shown)"
  Write-Host "🌐 Resource endpoint: $EP"
  $calls = [System.Collections.Generic.List[object]]::new()
  function Post([string]$path, $body, [hashtable]$extra = @{}, [string]$label = '') {
    $h = @{ Authorization = "Bearer $script:TOKEN" }
    foreach ($k in $extra.Keys) { $h[$k] = $extra[$k] }
    $json = $body | ConvertTo-Json -Depth 20 -Compress
    for ($try = 0; $try -lt 12; $try++) {
      $sw = [Diagnostics.Stopwatch]::StartNew()
      $r = Invoke-WebRequest -Method Post -Uri "$EP$path" -Headers $h -ContentType 'application/json' -Body $json -SkipHttpErrorCheck
      $sw.Stop()
      if ([int]$r.StatusCode -notin 401, 403 -or $try -eq 11) { break }
      Write-Host "  HTTP $([int]$r.StatusCode) while the Foundry User role propagates; retrying in 20 s"
      Start-Sleep -Seconds 20
    }
    $obj = try { $r.Content | ConvertFrom-Json -Depth 30 } catch { $r.Content }
    $rec = [pscustomobject]@{ label = $label; path = $path; status = [int]$r.StatusCode; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 2)
      model = $obj.model; request = $body; response = $obj; time = (Get-Date).ToString('o') }
    $calls.Add($rec)
    Write-Host ("HTTP {0}  {1:N2} s  model: {2}" -f $rec.status, $rec.seconds, $rec.model)
    if ($rec.status -ne 200) { Write-Host ($r.Content).Substring(0, [Math]::Min(500, $r.Content.Length)) }
    return $rec
  }
  $mr = @{ 'Foundry-Features' = 'ModelRouterControls=V1Preview' }

  # 1) Responses API on our router deployment (GA): a simple and a hard prompt
  foreach ($p in 'Is 17 a prime number? Answer yes or no.',
    'Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.') {
    Show "POST $EP/openai/v1/responses  model=router-practice  input='$p'  (Foundry-Features: ModelRouterControls=V1Preview)"
    $x = Post '/openai/v1/responses' @{ model = 'router-practice'; input = $p; max_output_tokens = 1200 } $mr "responses $($p.Substring(0,12))"
    $d = $x.response.model_selection_details.model_router_details
    if ($d) { "mode: $($d.mode)  attempts: $((@($d.routing_trace) | ForEach-Object { $_.attempts | ForEach-Object { '{0}={1}' -f $_.model, $_.result.status } }) -join ', ')  latency_ms: $((@($d.routing_trace) | ForEach-Object { $_.latency_ms }) -join ',')" }
  }

  # 2) Multi-turn with previous_response_id, as in Learn "Continue a conversation"
  Show "POST $EP/openai/v1/responses  model=router-practice  input='Suggest a name for a hiking app.'"
  $first = Post '/openai/v1/responses' @{ model = 'router-practice'; input = 'Suggest a name for a hiking app.' } $mr 'turn 1'
  Show "POST $EP/openai/v1/responses  model=router-practice  previous_response_id=<turn 1 id>  input='Now write a one-line tagline for it.'"
  $second = Post '/openai/v1/responses' @{ model = 'router-practice'; previous_response_id = $first.response.id; input = 'Now write a one-line tagline for it.' } $mr 'turn 2'
  Write-Host ("🤖 " + (($second.response.output | Where-Object type -eq 'message').content.text -join ''))

  # 3) A function tool: model router ranks only models that can call tools
  $tool = @{ type = 'function'; name = 'get_weather'; description = 'Get the current weather for a city.'
    parameters = @{ type = 'object'; properties = @{ city = @{ type = 'string' } }; required = @('city') } }
  Show "POST $EP/openai/v1/responses  model=router-practice  tools=[get_weather]  input='What is the weather in Stockholm right now?'"
  $t = Post '/openai/v1/responses' @{ model = 'router-practice'; input = 'What is the weather in Stockholm right now?'; tools = @($tool) } $mr 'tool call'
  $fc = $t.response.output | Where-Object type -eq 'function_call'
  if ($fc) { "function_call: $($fc.name)($($fc.arguments))" }

  # 4) Chat Completions on the router deployment, to compare
  Show "POST $EP/openai/v1/chat/completions  model=router-practice  'What is 12 times 12?'"
  $c = Post '/openai/v1/chat/completions' @{ model = 'router-practice'; messages = @(@{ role = 'user'; content = 'What is 12 times 12?' }) } $mr 'chat'

  # 5) Auto (preview): model=auto on the same resource, no deployment of model router needed
  foreach ($p in 'Is 17 a prime number? Answer yes or no.',
    'Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.') {
    Show "POST $EP/openai/v1/responses  model=auto  input='$p'"
    $x = Post '/openai/v1/responses' @{ model = 'auto'; input = $p; max_output_tokens = 1200 } $mr "auto $($p.Substring(0,12))"
    $d = $x.response.model_selection_details.model_router_details
    if ($d) { "mode: $($d.mode)  attempts: $((@($d.routing_trace) | ForEach-Object { $_.attempts | ForEach-Object { '{0}={1}' -f $_.model, $_.result.status } }) -join ', ')" }
  }

  # 6) Ten prompts of the official lab 28 set through the router deployment (used for the reuse check in Azure Monitor)
  $prompts = Get-Content -Raw (Join-Path $LABS '28-auto-model-selection\infra\prompts.json') | ConvertFrom-Json
  Show "foreach prompt in labs/28-auto-model-selection/infra/prompts.json: POST /openai/v1/chat/completions model=router-practice max_completion_tokens=1000"
  foreach ($p in $prompts) {
    $x = Post '/openai/v1/chat/completions' @{ model = 'router-practice'; max_completion_tokens = 1000; messages = @(@{ role = 'user'; content = $p.prompt }) } $mr "set $($p.kind)"
  }
  if ($Messages) {
    foreach ($m in 'router-practice', 'auto') {
      Show "POST $EP/anthropic/v1/messages  model=$m  max_tokens=512  (x-api-key, anthropic-version 2023-06-01)"
      $h = @{ Authorization = "Bearer $script:TOKEN"; 'anthropic-version' = '2023-06-01'; 'Foundry-Features' = 'ModelRouterControls=V1Preview' }
      $json = @{ model = $m; max_tokens = 512; messages = @(@{ role = 'user'; content = 'Explain retrieval-augmented generation in two sentences.' }) } | ConvertTo-Json -Depth 10 -Compress
      $sw = [Diagnostics.Stopwatch]::StartNew()
      $r = Invoke-WebRequest -Method Post -Uri "$EP/anthropic/v1/messages" -Headers $h -ContentType 'application/json' -Body $json -SkipHttpErrorCheck
      $sw.Stop()
      $obj = try { $r.Content | ConvertFrom-Json -Depth 30 } catch { $r.Content }
      $calls.Add([pscustomobject]@{ label = "messages $m"; path = '/anthropic/v1/messages'; status = [int]$r.StatusCode; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 2); model = $obj.model; response = $obj; time = (Get-Date).ToString('o') })
      "HTTP {0}  {1:N2} s  model: {2}" -f [int]$r.StatusCode, $sw.Elapsed.TotalSeconds, $obj.model
      if ([int]$r.StatusCode -ne 200) { $r.Content.Substring(0, [Math]::Min(500, $r.Content.Length)) }
    }
  }
  $window.end = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
  SaveRaw ("s04_router_calls{0}.json" -f $(if ($Messages) { '_messages' } else { '' })) @{ window = $window; calls = $calls }
  Write-Host "`nModels that answered:"
  $calls | Where-Object status -eq 200 | Group-Object model | Sort-Object Count -Descending | ForEach-Object { '{0,3}  {1}' -f $_.Count, $_.Name }
  Stamp "STAGE4B=DONE window $($window.start) .. $($window.end)"
}
finally { $script:TOKEN = $null; Stop-Transcript | Out-Null; Write-Host "console log: $log" }
