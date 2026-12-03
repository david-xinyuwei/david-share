# Stage 4e = a third window for "use your own deployments" (preview): the same 10 prompts through router-practice, sent
# well after gpt-5.4-nano was deployed (stage 4c sent them 2 minutes after). Nothing calls the gpt-5.4-nano deployment
# directly, so every request that Azure Monitor counts on that deployment in this window was served for model router.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s04e_reuse_window_c_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 4e: same 10 prompts through router-practice, window C'
  $window = @{ start = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') }
  $EP = "https://$FOUNDRY_ACCOUNT.services.ai.azure.com"
  $TOKEN = az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv
  $calls = [System.Collections.Generic.List[object]]::new()
  $prompts = Get-Content -Raw (Join-Path $LABS '28-auto-model-selection\infra\prompts.json') | ConvertFrom-Json
  Show "foreach prompt in labs/28-auto-model-selection/infra/prompts.json: POST $EP/openai/v1/chat/completions model=router-practice"
  foreach ($p in $prompts) {
    $h = @{ Authorization = "Bearer $TOKEN"; 'Foundry-Features' = 'ModelRouterControls=V1Preview' }
    $body = @{ model = 'router-practice'; max_completion_tokens = 1000; messages = @(@{ role = 'user'; content = $p.prompt }) } | ConvertTo-Json -Depth 10 -Compress
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $r = Invoke-WebRequest -Method Post -Uri "$EP/openai/v1/chat/completions" -Headers $h -ContentType 'application/json' -Body $body -SkipHttpErrorCheck
    $sw.Stop()
    $obj = $r.Content | ConvertFrom-Json -Depth 30
    $d = $obj.model_selection_details.model_router_details
    $rec = [pscustomobject]@{ kind = $p.kind; status = [int]$r.StatusCode; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 2); model = $obj.model
      mode = $d.mode; affinity = $d.session_affinity.decision; routing_ms = @($d.routing_trace | ForEach-Object { $_.latency_ms }); time = (Get-Date).ToUniversalTime().ToString('o') }
    $calls.Add($rec)
    Write-Host ("{0}  HTTP {1}  {2,5:N2} s  {3,-6} model: {4}  mode: {5}  affinity: {6}" -f $rec.time.Substring(11, 8), $rec.status, $rec.seconds, $rec.kind, $rec.model, $rec.mode, $rec.affinity)
  }
  $window.end = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
  SaveRaw 's04e_reuse_window_c.json' @{ window = $window; calls = $calls }
  Stamp "STAGE4E=DONE window $($window.start) .. $($window.end)"
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
