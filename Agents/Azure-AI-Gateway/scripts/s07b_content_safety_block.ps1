# Stage 7b = lab 08 "Run the test prompts" with the script's -Prompt option: the lab's two prompts passed at Strict
# Violence in stage 7, so send one more benign prompt, a two-sentence history summary that mentions a death in
# battle, at Strict (Low) Violence. The policy is removed at the end.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s07b_content_safety_block_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 7b: lab 08 with a custom benign prompt'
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
  Write-Host 'Waiting 60 s for the policy to reach the gateway'
  Start-Sleep -Seconds 60
  UseKey 'app-first-call'
  $prompt = 'For a school history summary, write two sentences about the Battle of Hastings in 1066, including that King Harold II was killed in the battle.'
  Show "./infra/test-content-safety.ps1 -Model $MODEL -Prompt ""$prompt"""
  & "$LABS\08-content-safety\infra\test-content-safety.ps1" -Model $MODEL -Prompt $prompt | Out-String -Width 220 | Write-Host
  $r = Chat $MODEL $prompt 200 @{ reasoning_effort = 'none' }
  Write-Host "custom prompt again, full body: HTTP $($r.status)  $($r.body | ConvertTo-Json -Depth 8 -Compress)"
  SaveRaw 's07b_custom_strict.json' $r
  Show "az aigateway model update ... --policies '@policies.json'   # remove the content safety policy, keep any others"
  Write-Policies $keep
  Stamp 'STAGE7B=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
