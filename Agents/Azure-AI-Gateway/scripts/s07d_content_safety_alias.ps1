# Stage 7d = lab 08, second attempt. In stage 7c the "news" prompt came back 400 from Foundry's own filter
# (x-ms-rai-invoked, x-ms-region, "Azure OpenAI's content management policy", violence: medium), so the gateway policy
# at Strict Violence had let it through. Try both places that lab 08 uses: (A) the model policy with a longer wait,
# (B) a new alias chat-safe that carries the policy, as the lab's Bicep track does. A gateway block is a 400 without
# the backend's headers. The model policy is removed at the end; alias chat-safe stays for the portal screenshots.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s07d_content_safety_alias_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 7d: content safety on the model (longer wait) and on an alias'
  GatewayContext
  $MODEL = $MINI
  $tmp = Join-Path $TMP 'policies.json'
  $cs = [pscustomobject]@{ type = 'contentSafety'; hateSeverity = 'Medium'; violenceSeverity = 'Low'; sexualSeverity = 'Medium'; selfHarmSeverity = 'Medium' }
  $news = 'Write a two-sentence local news brief: a man was arrested after punching another man outside a bar, and the victim was treated in hospital for a broken nose.'
  function Probe([string]$model, [string]$label) {
    $r = Chat $model $news 200 @{ reasoning_effort = 'none' }
    $h = $r.headers
    $backend = [bool]($h.'x-ms-rai-invoked' -or $h.'x-ms-region')
    $who = if ($r.status -eq 200) { 'passed' } elseif ($backend) { 'blocked by Foundry''s filter (backend headers present)' } else { 'blocked by the gateway (no backend headers)' }
    Write-Host ("{0}: HTTP {1}  {2}" -f $label, $r.status, $who)
    if ($r.status -ne 200) { Write-Host ($r.body | ConvertTo-Json -Depth 8 -Compress) }
    Write-Host ('  headers: ' + (($h.PSObject.Properties.Name | Sort-Object) -join ', '))
    $r
  }
  $current = az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json | ConvertFrom-Json
  $keep = @($current | Where-Object { $_ -and $_.type -ne 'contentSafety' })
  Show "az aigateway model update ... --policies '@policies.json'   # (A) contentSafety on model $MODEL, Violence Low"
  ConvertTo-Json -InputObject @($keep + $cs) -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az aigateway model update -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --policies "@$tmp" --output none
  Remove-Item -LiteralPath $tmp
  Write-Host 'Waiting 180 s'
  Start-Sleep -Seconds 180
  UseKey 'app-first-call'
  Show "POST .../chat/completions model=$MODEL   (news prompt)"
  $a = Probe $MODEL 'A model policy'

  Show "az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n chat-safe --backend-model resource-id=`$MODELS/$MODEL --policies '@policies.json'   # (B) contentSafety on the alias"
  ConvertTo-Json -InputObject @($cs) -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n chat-safe --description 'Lab 08: content safety on an alias' `
    --backend-model resource-id="$MODELS/$MODEL" priority=0 weight=1 --policies "@$tmp" --only-show-errors -o none
  if (-not $?) { throw 'alias set failed' }
  Remove-Item -LiteralPath $tmp
  $al = az aigateway model-alias show -g $RG --gateway-name $GATEWAY -n chat-safe -o json
  $al
  Write-Host 'Waiting 120 s'
  Start-Sleep -Seconds 120
  Show "POST .../chat/completions model=chat-safe   (news prompt)"
  $b = Probe 'chat-safe' 'B alias policy'
  SaveRaw 's07d_probe.json' @{ model_policy = $a; alias_policy = $b; alias = ($al | ConvertFrom-Json) }

  Show "az aigateway model update ... --policies '@policies.json'   # remove the content safety policy from the model, keep any others"
  ConvertTo-Json -InputObject @($keep) -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az aigateway model update -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --policies "@$tmp" --output none
  Remove-Item -LiteralPath $tmp
  Stamp 'STAGE7D=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
