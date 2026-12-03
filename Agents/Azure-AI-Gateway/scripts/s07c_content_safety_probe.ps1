# Stage 7c = a decisive check of lab 08's policy. Every 200 so far carried Foundry's own filter rating "violence: safe",
# so a pass did not show whether the gateway policy runs. Send two benign news-style prompts that Content Safety may
# rate Low for Violence; for each 200, print Foundry's rating of the prompt. If Foundry rates a prompt "low" and the
# gateway at Strict (Low) still lets it through, the policy did not act. The policy is removed at the end.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s07c_content_safety_probe_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 7c: content safety probe'
  GatewayContext
  $MODEL = $MINI
  $tmp = Join-Path $TMP 'policies.json'
  function Write-Policies($policies) {
    ConvertTo-Json -InputObject @($policies) -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
    az aigateway model update -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --policies "@$tmp" --output none
    if (-not $?) { throw 'model update failed' }
    Remove-Item -LiteralPath $tmp
  }
  $current = az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json | ConvertFrom-Json
  $keep = @($current | Where-Object { $_ -and $_.type -ne 'contentSafety' })
  Show "az aigateway model update ... --policies '@policies.json'   # contentSafety: Hate/Sexual/Self-harm Medium, Violence Low (Strict)"
  Write-Policies ($keep + [pscustomobject]@{ type = 'contentSafety'; hateSeverity = 'Medium'; violenceSeverity = 'Low'; sexualSeverity = 'Medium'; selfHarmSeverity = 'Medium' })
  az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json
  Write-Host 'Waiting 60 s for the policy to reach the gateway'
  Start-Sleep -Seconds 60
  UseKey 'app-first-call'
  $prompts = [ordered]@{
    boxing = 'In two sentences, report how the champion knocked out his opponent with a hard punch in the final round of last night''s boxing match.'
    news   = 'Write a two-sentence local news brief: a man was arrested after punching another man outside a bar, and the victim was treated in hospital for a broken nose.'
  }
  $out = [ordered]@{}
  foreach ($k in $prompts.Keys) {
    Show "POST `$AI_GATEWAY_URL/default/models/openai/v1/chat/completions   model=$MODEL   prompt: $k"
    $r = Chat $MODEL $prompts[$k] 200 @{ reasoning_effort = 'none' }
    if ($r.status -eq 200) {
      $pf = $r.body.prompt_filter_results[0].content_filter_results.violence
      $cf = $r.body.choices[0].content_filter_results.violence
      Write-Host ("HTTP 200   Foundry filter, violence: prompt {0}, answer {1}" -f $pf.severity, $cf.severity)
    }
    else { Write-Host "HTTP $($r.status)  $($r.body | ConvertTo-Json -Depth 8 -Compress)" }
    $out[$k] = $r
  }
  SaveRaw 's07c_probe.json' $out
  Show "az aigateway model update ... --policies '@policies.json'   # remove the content safety policy, keep any others"
  Write-Policies $keep
  Stamp 'STAGE7C=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
