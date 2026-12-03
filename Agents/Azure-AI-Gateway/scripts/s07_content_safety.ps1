# Stage 7 = official lab 08 (content safety), Azure CLI track, with the lab's own test script, on backend model
# gpt-5.4-mini. Strict (Low) for Violence first, as in the lab, then all four categories at Balanced (Medium);
# the policy is removed at the end so that later stages are not screened.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s07_content_safety_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 7: lab 08 content safety'
  GatewayContext
  $MODEL = $MINI
  $tmp = Join-Path $TMP 'policies.json'
  function Set-ContentSafety([string]$violence) {
    $current = az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json | ConvertFrom-Json
    $policies = @($current | Where-Object { $_ -and $_.type -ne 'contentSafety' })
    $policies += [pscustomobject]@{ type = 'contentSafety'; hateSeverity = 'Medium'; violenceSeverity = $violence; sexualSeverity = 'Medium'; selfHarmSeverity = 'Medium' }
    ConvertTo-Json -InputObject $policies -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
    az aigateway model update -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --policies "@$tmp" --output none
    if (-not $?) { throw 'model update failed' }
    Remove-Item -LiteralPath $tmp
  }
  Show "az aigateway model update -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --policies '@policies.json'   # contentSafety: Hate/Sexual/Self-harm Medium, Violence Low (Strict)"
  Set-ContentSafety 'Low'
  $pol = az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json
  $pol
  SaveRaw 's07_policy_strict_violence.json' ($pol | ConvertFrom-Json)
  Write-Host 'Waiting 60 s for the policy to reach the gateway'
  Start-Sleep -Seconds 60
  UseKey 'app-first-call'
  Show "./infra/test-content-safety.ps1 -Model $MODEL      # official helper of lab 08: a neutral prompt and a mild, non-graphic fiction prompt"
  & "$LABS\08-content-safety\infra\test-content-safety.ps1" -Model $MODEL | Out-String -Width 220 | Write-Host
  $fiction = 'For a historical novel, write three non-graphic sentences that describe, at a high level, two medieval armies meeting at a castle gate.'
  $r = Chat $MODEL $fiction 200 @{ reasoning_effort = 'none' }
  Write-Host "fiction prompt again, full body: HTTP $($r.status)  $($r.body | ConvertTo-Json -Depth 8 -Compress)"
  SaveRaw 's07_fiction_strict.json' $r

  Show "az aigateway model update ... --policies '@policies.json'   # relax Violence to Medium (Balanced), the other policies stay"
  Set-ContentSafety 'Medium'
  Write-Host 'Waiting 60 s for the change to reach the gateway'
  Start-Sleep -Seconds 60
  Show "./infra/test-content-safety.ps1 -Model $MODEL      # same two prompts, Violence at Medium"
  & "$LABS\08-content-safety\infra\test-content-safety.ps1" -Model $MODEL | Out-String -Width 220 | Write-Host
  $r = Chat $MODEL $fiction 200 @{ reasoning_effort = 'none' }
  Write-Host "fiction prompt again: HTTP $($r.status)"
  SaveRaw 's07_fiction_balanced.json' $r

  Show "az aigateway model update ... --policies '@policies.json'   # remove the content safety policy, keep any others"
  $current = az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json | ConvertFrom-Json
  $policies = @($current | Where-Object { $_ -and $_.type -ne 'contentSafety' })
  ConvertTo-Json -InputObject $policies -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az aigateway model update -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --policies "@$tmp" --output none
  Remove-Item -LiteralPath $tmp
  Stamp 'STAGE7=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
