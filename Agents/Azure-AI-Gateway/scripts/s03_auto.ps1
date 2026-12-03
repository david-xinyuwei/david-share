# Stage 3 = official lab 28 (let the gateway choose the model for each request = AI Gateway + model router), PowerShell track.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s03_auto_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 3: lab 28 auto model selection'
  GatewayContext
  UseKey 'app-first-call'
  $ALIAS = 'auto'
  $WS  = "https://management.azure.com$GATEWAY_ID/workspaces/default"
  $API = 'api-version=2026-11-01'
  function Show-Auto($a) {
    $p = $a.properties
    $p.backendModels | ForEach-Object { '{0}  selector {1}  priority {2}  weight {3}' -f ($_.resourceId -split '/')[-1], $_.selectorModelName, $_.priority, $_.weight }
    "Routing order: $((($p.selectionOrder) | ForEach-Object { $_ }) -join ', ')"
    "Objective: $($p.autoModelSelection.objective)"
    "Caller overrides: $(if ($p.autoModelSelection.allowedRequestOverrides) { $p.autoModelSelection.allowedRequestOverrides -join ', ' } else { 'none' })"
  }
  function Hdrs($r) { foreach ($h in 'x-ms-served-model', 'x-ms-model-router-model', 'x-ms-model-router-mode') { if ($r.Headers[$h]) { "${h}: $($r.Headers[$h])" } } }
  $tmp = Join-Path $TMP 'alias.json'

  Show "az rest --method put --url ""`$WS/aliases/${ALIAS}?$API"" --body '@alias.json'   # both models at priority 0 with selectorModelName, selectionOrder [priority, autoModelSelection], objective Balanced"
  @{ properties = @{
      description        = "Model Router picks $MINI or $SOL for each prompt"
      backendModels      = @(
        @{ resourceId = "$MODELS/$MINI"; priority = 0; weight = 1; selectorModelName = $MINI },
        @{ resourceId = "$MODELS/$SOL"; priority = 0; weight = 1; selectorModelName = $SOL })
      selectionOrder     = @('priority', 'autoModelSelection')
      autoModelSelection = @{ objective = 'Balanced'; allowedRequestOverrides = @() } } } |
    ConvertTo-Json -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8
  $a = az rest --method put --url "$WS/aliases/${ALIAS}?$API" --body "@$tmp" | ConvertFrom-Json
  Show-Auto $a
  SaveRaw 's03_alias_balanced.json' $a
  Start-Sleep -Seconds 20

  foreach ($prompt in 'Is 17 a prime number? Answer yes or no.',
    'Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.') {
    Show "POST /default/models/openai/v1/chat/completions  model=$ALIAS  '$prompt'"
    $body = @{ model = $ALIAS; max_completion_tokens = 1000; messages = @(@{ role = 'user'; content = $prompt }) } | ConvertTo-Json -Depth 5 -Compress
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $r = Invoke-WebRequest -Method Post -Uri "$env:AI_GATEWAY_URL/default/models/openai/v1/chat/completions" `
      -Headers @{ Authorization = "Bearer $env:AI_GATEWAY_API_KEY" } -ContentType 'application/json' -Body $body -SkipHttpErrorCheck
    $sw.Stop()
    "HTTP $($r.StatusCode)  {0:N2} s" -f $sw.Elapsed.TotalSeconds
    Hdrs $r
  }

  Show "./infra/route-prompts.ps1 -Alias $ALIAS      # official helper of lab 28, unchanged: 10 prompts, objective Balanced"
  $bal = & "$LABS\28-auto-model-selection\infra\route-prompts.ps1" -Alias $ALIAS
  SaveRaw 's03_route_balanced.json' @($bal)

  Show "az rest --method patch --url ""`$WS/aliases/${ALIAS}?$API"" --body '{""properties"":{""autoModelSelection"":{""objective"":""Cost"",""allowedRequestOverrides"":[]}}}'"
  @{ properties = @{ autoModelSelection = @{ objective = 'Cost'; allowedRequestOverrides = @() } } } |
    ConvertTo-Json -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8
  Show-Auto (az rest --method patch --url "$WS/aliases/${ALIAS}?$API" --body "@$tmp" | ConvertFrom-Json)
  Start-Sleep -Seconds 20
  Show "./infra/route-prompts.ps1 -Alias $ALIAS      # same 10 prompts, objective Cost"
  $cost = & "$LABS\28-auto-model-selection\infra\route-prompts.ps1" -Alias $ALIAS
  SaveRaw 's03_route_cost.json' @($cost)

  Show "POST ... model=$ALIAS  auto_model_selection={objective:quality}  (overrides not allowed yet)"
  $body = @{ model = $ALIAS; max_completion_tokens = 1000; auto_model_selection = @{ objective = 'quality' }
    messages = @(@{ role = 'user'; content = 'Prove that the square root of 2 is irrational.' }) } | ConvertTo-Json -Depth 5 -Compress
  $r = Invoke-WebRequest -Method Post -Uri "$env:AI_GATEWAY_URL/default/models/openai/v1/chat/completions" -SkipHttpErrorCheck `
    -Headers @{ Authorization = "Bearer $env:AI_GATEWAY_API_KEY" } -ContentType 'application/json' -Body $body
  "HTTP $($r.StatusCode)"
  $r.Content.Substring(0, [Math]::Min(400, $r.Content.Length))
  SaveRaw 's03_override_refused.json' @{ status = [int]$r.StatusCode; content = $r.Content }

  Show "az rest --method patch ... autoModelSelection={objective:Cost, allowedRequestOverrides:[model, objective]}"
  @{ properties = @{ autoModelSelection = @{ objective = 'Cost'; allowedRequestOverrides = @('model', 'objective') } } } |
    ConvertTo-Json -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8
  Show-Auto (az rest --method patch --url "$WS/aliases/${ALIAS}?$API" --body "@$tmp" | ConvertFrom-Json)
  Start-Sleep -Seconds 20
  Show "./infra/route-prompts.ps1 -Alias $ALIAS -Objective Quality      # caller asks for Quality, alias keeps Cost"
  $q = & "$LABS\28-auto-model-selection\infra\route-prompts.ps1" -Alias $ALIAS -Objective Quality
  SaveRaw 's03_route_quality_override.json' @($q)
  Show "POST ... model=$ALIAS  auto_model_selection={objective:quality, models:[$MINI]}  'Prove that the square root of 2 is irrational.'"
  $body = @{ model = $ALIAS; max_completion_tokens = 1000; auto_model_selection = @{ objective = 'quality'; models = @($MINI) }
    messages = @(@{ role = 'user'; content = 'Prove that the square root of 2 is irrational.' }) } | ConvertTo-Json -Depth 5 -Compress
  $r = Invoke-WebRequest -Method Post -Uri "$env:AI_GATEWAY_URL/default/models/openai/v1/chat/completions" -SkipHttpErrorCheck `
    -Headers @{ Authorization = "Bearer $env:AI_GATEWAY_API_KEY" } -ContentType 'application/json' -Body $body
  "HTTP $($r.StatusCode)"
  Hdrs $r
  Remove-Item -LiteralPath $tmp -ErrorAction SilentlyContinue
  Stamp 'STAGE3=PASS'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
