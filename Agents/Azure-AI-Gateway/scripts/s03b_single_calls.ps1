# Stage 3b = lab 28, the two single calls again, with every response header saved. Stage 3 printed them through the
# pipeline, which Start-Transcript did not keep, so they had no record. Alias auto goes back to Balanced first.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s03b_single_calls_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 3b: alias auto, one simple and one hard prompt, Balanced'
  GatewayContext
  UseKey 'app-first-call'
  $WS = "https://management.azure.com$GATEWAY_ID/workspaces/default"
  $tmp = Join-Path $TMP 'auto_balanced.json'
  '{"properties":{"autoModelSelection":{"objective":"Balanced","allowedRequestOverrides":["model","objective"]}}}' | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  Show "az rest --method patch --url `$WS/aliases/auto?api-version=2026-11-01 --body '{""properties"":{""autoModelSelection"":{""objective"":""Balanced"",""allowedRequestOverrides"":[""model"",""objective""]}}}'"
  az rest --method patch --url "$WS/aliases/auto?api-version=2026-11-01" --body "@$tmp" --query "properties.autoModelSelection" -o json | Out-String | Write-Host
  Remove-Item -LiteralPath $tmp
  Start-Sleep -Seconds 30
  $out = [ordered]@{}
  foreach ($p in @(@('simple', 'Is 17 a prime number? Answer yes or no.'),
      @('hard', 'Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.'))) {
    Show "POST `$AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=auto  '$($p[1])'"
    $r = Chat 'auto' $p[1] 1000
    $h = $r.headers
    Write-Host ("HTTP {0}  {1:N2} s  model: {2}" -f $r.status, $r.seconds, $r.body.model)
    foreach ($n in 'x-ms-served-model', 'x-ms-model-router-model', 'x-ms-model-router-mode') { if ($h[$n]) { Write-Host "  ${n}: $(@($h[$n])[0])" } }
    $out[$p[0]] = $r
  }
  SaveRaw 's03b_single_calls.json' $out
  Stamp 'STAGE3B=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
