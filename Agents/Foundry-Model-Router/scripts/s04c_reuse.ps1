# Stage 4c = "use your own deployments for routed requests" (Learn, preview): router-practice picked gpt-5.4-nano for every
# prompt in stage 4b, and this resource had no nano deployment, so router-managed capacity served them. Now deploy the
# exact model and version the router picks, send the same prompts again, and ask for Quality on two prompts (gpt-6-sol,
# which we deployed). Azure Monitor (s04d_metrics.py) then shows which deployment served each window.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s04c_reuse_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 4c: deploy gpt-5.4-nano, then route the same prompts again'
  $have = az cognitiveservices account deployment list -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --query "[?name=='gpt-5.4-nano'].name" -o tsv
  if (-not $have) {
    Show "az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name gpt-5.4-nano --model-name gpt-5.4-nano --model-version 2026-03-17 --model-format OpenAI --sku-name GlobalStandard --sku-capacity 50"
    az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name gpt-5.4-nano --model-name gpt-5.4-nano `
      --model-version 2026-03-17 --model-format OpenAI --sku-name GlobalStandard --sku-capacity 50 --query "{name:name, state:properties.provisioningState}" -o table
    if (-not $?) { throw 'nano deployment failed' }
  }
  Write-Host 'Waiting 120 s so that model router sees the new deployment'
  Start-Sleep -Seconds 120
  $window = @{ start = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') }
  $EP = "https://$FOUNDRY_ACCOUNT.services.ai.azure.com"
  $TOKEN = az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv
  $calls = [System.Collections.Generic.List[object]]::new()
  function Post([string]$path, $body, [string]$label) {
    $h = @{ Authorization = "Bearer $TOKEN"; 'Foundry-Features' = 'ModelRouterControls=V1Preview' }
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $r = Invoke-WebRequest -Method Post -Uri "$EP$path" -Headers $h -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 20 -Compress) -SkipHttpErrorCheck
    $sw.Stop()
    $obj = try { $r.Content | ConvertFrom-Json -Depth 30 } catch { $r.Content }
    $d = $obj.model_selection_details.model_router_details
    $rec = [pscustomobject]@{ label = $label; status = [int]$r.StatusCode; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 2); model = $obj.model
      mode = $d.mode; attempts = @($d.routing_trace | ForEach-Object { $_.attempts }); usage = $obj.usage; time = (Get-Date).ToString('o') }
    $calls.Add($rec)
    Write-Host ("HTTP {0}  {1:N2} s  model: {2}  mode: {3}" -f $rec.status, $rec.seconds, $rec.model, $rec.mode)
  }
  $prompts = Get-Content -Raw (Join-Path $LABS '28-auto-model-selection\infra\prompts.json') | ConvertFrom-Json
  Show "foreach prompt in labs/28-auto-model-selection/infra/prompts.json: POST $EP/openai/v1/chat/completions model=router-practice   (same 10 prompts as stage 4b)"
  foreach ($p in $prompts) { Post '/openai/v1/chat/completions' @{ model = 'router-practice'; max_completion_tokens = 1000; messages = @(@{ role = 'user'; content = $p.prompt }) } "set $($p.kind)" }
  Show "POST $EP/openai/v1/chat/completions model=router-practice routing_config={mode:quality}   (two hard prompts)"
  foreach ($p in $prompts | Where-Object kind -eq 'hard' | Select-Object -First 2) {
    Post '/openai/v1/chat/completions' @{ model = 'router-practice'; max_completion_tokens = 1000; routing_config = @{ mode = 'quality' }; messages = @(@{ role = 'user'; content = $p.prompt }) } 'quality hard'
  }
  $window.end = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
  SaveRaw 's04c_reuse_calls.json' @{ window = $window; calls = $calls }
  Write-Host "`nModels that answered:"
  $calls | Where-Object status -eq 200 | Group-Object model | Sort-Object Count -Descending | ForEach-Object { '{0,3}  {1}' -f $_.Count, $_.Name }
  Stamp "STAGE4C=DONE window $($window.start) .. $($window.end)"
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
