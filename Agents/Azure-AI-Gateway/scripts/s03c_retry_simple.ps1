# Stage 3c = the simple prompt of stage 3b again: its first try returned HTTP 503 {"error":"App port is not ready"}
# after 31 s with no gateway headers (13:38, right after the alias patch). Three tries, 10 s apart, all headers kept.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s03c_retry_simple_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 3c: simple prompt through alias auto, three tries'
  GatewayContext
  UseKey 'app-first-call'
  $out = @()
  foreach ($i in 1..3) {
    Show "POST `$AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=auto  'Is 17 a prime number? Answer yes or no.'   (try $i)"
    $r = Chat 'auto' 'Is 17 a prime number? Answer yes or no.' 1000
    Write-Host ("HTTP {0}  {1:N2} s  model: {2}" -f $r.status, $r.seconds, $r.body.model)
    foreach ($n in 'x-ms-served-model', 'x-ms-model-router-model', 'x-ms-model-router-mode') { if ($r.headers[$n]) { Write-Host "  ${n}: $($r.headers[$n])" } }
    if ($r.status -ne 200) { Write-Host "  body: $($r.body | ConvertTo-Json -Depth 6 -Compress)" }
    $out += $r
    Start-Sleep -Seconds 10
  }
  SaveRaw 's03c_retry_simple.json' $out
  Stamp 'STAGE3C=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
