# Stage 6 = official lab 29 (model failover), PowerShell track, with the lab's own burst script. Lab values changed:
# primary gpt-5-mini 2025-08-07 -> gpt-5.4-mini 2026-03-17 (capacity 1, as in the lab); backup gpt-6.1-sol -> the
# gpt-6-sol deployment that stage 1 created (capacity 50), which is already a backend model on the gateway.
# Nothing is deleted at the end: the alias and the tiny deployment stay until scripts/remove.ps1.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s06_failover_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 6: lab 29 model failover'
  GatewayContext
  $PRIMARY = 'gpt-5.4-mini-tiny'; $PRIMARY_MODEL = 'gpt-5.4-mini'; $PRIMARY_VERSION = '2026-03-17'
  $BACKUP = $SOL
  $ALIAS = 'chat-failover'
  $WS = "https://management.azure.com$GATEWAY_ID/workspaces/default"
  $API = 'api-version=2026-11-01'
  function Show-Routes($alias) {
    $p = $alias.properties
    $p.backendModels | ForEach-Object { '{0}  priority {1}  weight {2}' -f ($_.resourceId -split '/')[-1], $_.priority, $_.weight }
    "Maximum retries per request: $([int]$p.maxRetryAttempts)"
    if (-not $p.failures) { 'Failure rules: none' }
    $n = 0
    foreach ($f in $p.failures) {
      $n++
      $exclude = if ($f.excludeFor) { $f.excludeFor } else { 'this request only' }
      'Rule {0}: when {1}  retries {2}  exclude for {3}' -f $n, $f.when, [int]$f.retryAttempts, $exclude
    }
  }
  $have = az cognitiveservices account deployment list -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --query "[?name=='$PRIMARY'].name" -o tsv
  if (-not $have) {
    Show "az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name $PRIMARY --model-name $PRIMARY_MODEL --model-version $PRIMARY_VERSION --model-format OpenAI --sku-name GlobalStandard --sku-capacity 1"
    az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name $PRIMARY --model-name $PRIMARY_MODEL `
      --model-version $PRIMARY_VERSION --model-format OpenAI --sku-name GlobalStandard --sku-capacity 1 `
      --query "{name:name, capacity:sku.capacity, state:properties.provisioningState, rateLimits:properties.rateLimits}" -o json
    if (-not $?) { throw 'tiny deployment failed' }
  }
  $have = az aigateway model list -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER --query "[?name=='$PRIMARY'].name" -o tsv
  if (-not $have) {
    Show "az aigateway model create -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $PRIMARY --display-name $PRIMARY --api-format OpenAIChatCompletions --supported-endpoints /openai/v1/chat/completions /openai/v1/responses --deployment-config ""{resourceId:`$FOUNDRY_ID/deployments/$PRIMARY,modelName:$PRIMARY,modelVersion:$PRIMARY_VERSION}"""
    az aigateway model create -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $PRIMARY `
      --display-name $PRIMARY --api-format OpenAIChatCompletions `
      --supported-endpoints /openai/v1/chat/completions /openai/v1/responses `
      --deployment-config "{resourceId:$FOUNDRY_ID/deployments/$PRIMARY,modelName:$PRIMARY,modelVersion:$PRIMARY_VERSION}" `
      --query "{name:name, deployment:properties.deployment.modelName}" -o table
    if (-not $?) { throw 'model create failed' }
  }
  Show "az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $ALIAS --backend-model resource-id=`$MODELS/$PRIMARY priority=0 weight=1 --backend-model resource-id=`$MODELS/$BACKUP priority=1 weight=1"
  az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $ALIAS --description 'Prefers the tiny deployment' `
    --backend-model resource-id="$MODELS/$PRIMARY" priority=0 weight=1 `
    --backend-model resource-id="$MODELS/$BACKUP" priority=1 weight=1 --only-show-errors -o none
  if (-not $?) { throw 'alias set failed' }
  $a = az aigateway model-alias show -g $RG --gateway-name $GATEWAY -n $ALIAS | ConvertFrom-Json
  Show-Routes $a
  SaveRaw 's06_alias_no_failover.json' $a
  Write-Host 'Waiting 30 s for the alias to reach the gateway'
  Start-Sleep -Seconds 30
  UseKey 'app-first-call'
  Show "./infra/burst.ps1 -Alias $ALIAS -Count 20 -PauseSeconds 1      # official helper of lab 29, without failure rules"
  & "$LABS\29-model-failover\infra\burst.ps1" -Alias $ALIAS -Count 20 -PauseSeconds 1 | Out-String -Width 160 | Write-Host

  Show "az rest --method patch --url `$WS/aliases/${ALIAS}?$API --body '@failover.json'   # maxRetryAttempts 3, failures: when response.status_code == 429, excludeFor PT30S"
  $tmp = Join-Path $TMP 'failover.json'
  @{ properties = @{ maxRetryAttempts = 3
      failures = @(@{ when = '@cel(response != null && response.status_code == 429)'; excludeFor = 'PT30S' }) } } |
    ConvertTo-Json -Depth 10 -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  $a = az rest --method patch --url "$WS/aliases/${ALIAS}?$API" --body "@$tmp" | ConvertFrom-Json
  Remove-Item -LiteralPath $tmp
  Show-Routes $a
  SaveRaw 's06_alias_failover.json' $a
  Write-Host 'Waiting 30 s for the rule to reach the gateway'
  Start-Sleep -Seconds 30
  Show "./infra/burst.ps1 -Alias $ALIAS -Count 20 -PauseSeconds 1      # same burst, with the failure rule"
  & "$LABS\29-model-failover\infra\burst.ps1" -Alias $ALIAS -Count 20 -PauseSeconds 1 | Out-String -Width 160 | Write-Host

  Write-Host 'Waiting 90 s: the primary is excluded for 30 s after each 429, and its 1-minute window resets'
  Start-Sleep -Seconds 90
  Show "./infra/burst.ps1 -Alias $ALIAS -Count 6 -PauseSeconds 1      # check that the primary comes back"
  & "$LABS\29-model-failover\infra\burst.ps1" -Alias $ALIAS -Count 6 -PauseSeconds 1 | Out-String -Width 160 | Write-Host

  Show "az monitor metrics list --resource `$FOUNDRY_ID --metric AzureOpenAIRequests --filter ""ModelDeploymentName eq '$PRIMARY' and StatusCode eq '*'"" --interval PT1M --aggregation Total --offset 15m"
  Write-Host 'Waiting 120 s for the metrics to arrive'
  Start-Sleep -Seconds 120
  $metrics = az monitor metrics list --resource $FOUNDRY_ID --metric AzureOpenAIRequests `
    --filter "ModelDeploymentName eq '$PRIMARY' and StatusCode eq '*'" --interval PT1M --aggregation Total --offset 15m -o json | ConvertFrom-Json
  $rows = $metrics.value[0].timeseries | ForEach-Object {
    $code = ($_.metadatavalues | Where-Object { $_.name.value -eq 'statuscode' }).value
    $_.data | Where-Object { $_.total -gt 0 } | ForEach-Object { '{0:HH:mm}  status {1}  {2}' -f ([datetime]$_.timeStamp).ToUniversalTime(), $code, [int]$_.total }
  } | Sort-Object
  Write-Host "Requests to $PRIMARY per minute (UTC), by status code:"
  $rows | ForEach-Object { Write-Host $_ }
  SaveRaw 's06_primary_metrics.json' $metrics
  Stamp 'STAGE6=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
