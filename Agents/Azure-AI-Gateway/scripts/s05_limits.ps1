# Stage 5 = official labs 06 (token limits) and 07 (cost budgets with per-caller overrides), PowerShell track,
# with the labs' own trigger scripts. Policies go on the backend model gpt-5.4-mini and are removed after each test.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s05_limits_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 5: lab 06 token limit, lab 07 cost budget'
  GatewayContext
  $MODEL = $MINI
  foreach ($k in 'app-dev', 'support-bot') {
    $have = az aigateway api-key list -g $RG --gateway-name $GATEWAY --query "[?name=='$k'].name" -o tsv
    if (-not $have) {
      Show "az aigateway api-key create -g $RG --gateway-name $GATEWAY -n $k"
      az aigateway api-key create -g $RG --gateway-name $GATEWAY -n $k --query "{name:name, state:properties.state}" -o table
    }
  }

  # ---- lab 06: 1,000 tokens per minute, one counter per caller identity
  Show "az aigateway model policy set-token-limit -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --token-limit 1000 --token-period minute --token-counter-key Identity"
  az aigateway model policy set-token-limit -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL `
    --token-limit 1000 --token-period minute --token-counter-key Identity -o none
  if (-not $?) { throw 'set-token-limit failed' }
  Show "az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json"
  $pol = az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json
  $pol
  SaveRaw 's05_token_policy.json' ($pol | ConvertFrom-Json)
  Write-Host 'Waiting 60 s for the policy to reach the gateway'
  Start-Sleep -Seconds 60
  UseKey 'app-dev'
  Show "./infra/trigger-token-limit.ps1 -Model $MODEL -Requests 8      # official helper of lab 06, unchanged, key app-dev"
  & "$LABS\06-token-limits\infra\trigger-token-limit.ps1" -Model $MODEL -Requests 8 | Out-String -Width 200 | Write-Host
  Show "One more request with the app-dev key: show the 429 body and its Retry-After"
  $t = Chat $MODEL 'Write a 150-word product update about an AI gateway that governs models and tools.' 250 @{ reasoning_effort = 'none' }
  Write-Host "HTTP $($t.status)  Retry-After: $($t.headers['Retry-After'] ?? $t.headers['retry-after'])"
  Write-Host ($t.body | ConvertTo-Json -Depth 6 -Compress)
  SaveRaw 's05_token_429.json' $t
  UseKey 'app-first-call'
  Show "Same request with another caller's key (app-first-call): it has its own counter"
  $o = Chat $MODEL 'Write a 150-word product update about an AI gateway that governs models and tools.' 250 @{ reasoning_effort = 'none' }
  Write-Host "HTTP $($o.status)  tokens: $($o.body.usage.total_tokens)"
  SaveRaw 's05_token_other_caller.json' $o
  Show "az aigateway model policy remove -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --remove-token-limit true"
  az aigateway model policy remove -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --remove-token-limit true -o none

  # ---- lab 07: cost limit per caller, a bigger budget for support-bot; lowered to $0.001 for the test
  Show "az aigateway model policy set-cost-limit -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --amount 0.001 --period day --counter-key identity"
  az aigateway model policy set-cost-limit -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL `
    --amount 0.001 --period day --counter-key identity --output none
  if (-not $?) { throw 'set-cost-limit failed' }
  Show "az aigateway model policy set-cost-limit ... --overrides ""[{apiKeyResourceId:`$GATEWAY_ID/apiKeys/support-bot,amount:50}]"""
  az aigateway model policy set-cost-limit -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL `
    --overrides "[{apiKeyResourceId:$GATEWAY_ID/apiKeys/support-bot,amount:50}]" --output none
  if (-not $?) { throw 'cost override failed' }
  $pol = az aigateway model policy list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL -o json
  $pol
  SaveRaw 's05_cost_policy.json' ($pol | ConvertFrom-Json)
  Write-Host 'Waiting 60 s for the budget to reach the gateway'
  Start-Sleep -Seconds 60
  UseKey 'app-dev'
  Show "./infra/trigger-cost-limit.ps1 -Model $MODEL -Requests 10      # official helper of lab 07, unchanged, key app-dev (budget `$0.001 per day)"
  & "$LABS\07-cost-budgets\infra\trigger-cost-limit.ps1" -Model $MODEL -Requests 10 | Out-String -Width 220 | Write-Host
  $b = Chat $MODEL 'Write a 150-word note to a finance team explaining why per-app AI budgets help.' 250 @{ reasoning_effort = 'none' }
  Write-Host "One more with app-dev: HTTP $($b.status)  $($b.body | ConvertTo-Json -Depth 6 -Compress)"
  SaveRaw 's05_cost_403.json' $b
  $env:AI_GATEWAY_API_KEY = az aigateway api-key list-secrets --ids "$GATEWAY_ID/apiKeys/support-bot" --query primaryKey --output tsv
  Write-Host "🔑 support-bot key: in AI_GATEWAY_API_KEY ($($env:AI_GATEWAY_API_KEY.Length) characters, not shown)"
  Show "./infra/trigger-cost-limit.ps1 -Model $MODEL -Requests 10      # key support-bot, override `$50 per day"
  & "$LABS\07-cost-budgets\infra\trigger-cost-limit.ps1" -Model $MODEL -Requests 10 | Out-String -Width 220 | Write-Host
  Show "az aigateway model policy remove -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --remove-cost-limit true"
  az aigateway model policy remove -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $MODEL --remove-cost-limit true --output none
  Stamp 'STAGE5=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
