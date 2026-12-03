# Stage 11 = official lab 32 (connect a Foundry project to AI Gateway), Azure CLI track. Lab values changed: the app
# team's Foundry resource and project go into the test resource group instead of rg-aigw-app-team, so that one
# group holds everything. The project's managed identity calls the gateway alias gpt-5.4-mini through a connection;
# then a 300-token-per-minute limit on the model shows up as 429 to the project. The limit is removed at the end;
# the project and its connection stay for the portal screenshots.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s11_foundry_connection_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 11: lab 32 Foundry project connection'
  GatewayContext
  $AI_GATEWAY_MODEL = $MINI
  $AI_GATEWAY_URL = $env:AI_GATEWAY_URL
  $LOCATION = az aigateway show -g $RG -n $GATEWAY --query location -o tsv
  $MODEL_ID = az aigateway model-alias show -g $RG --gateway-name $GATEWAY -n $AI_GATEWAY_MODEL --query "properties.backendModels[0].resourceId" -o tsv
  Write-Host "🤖 $AI_GATEWAY_MODEL routes to $($MODEL_ID -replace '.*/modelProviders/','')"
  $APP_RG = $RG; $APP_FOUNDRY = "$GATEWAY-apps"; $PROJECT = 'app-team'
  $CONNECTION = "$GATEWAY-model-gateway"
  $env:FOUNDRY_PROJECT_ENDPOINT = "https://$APP_FOUNDRY.services.ai.azure.com/api/projects/$PROJECT"
  $env:FOUNDRY_MODEL = "$CONNECTION/$AI_GATEWAY_MODEL"
  Write-Host "🌐 Project endpoint: $env:FOUNDRY_PROJECT_ENDPOINT"
  Write-Host "🤖 Model in Foundry: $env:FOUNDRY_MODEL"

  $have = az cognitiveservices account list -g $APP_RG --query "[?name=='$APP_FOUNDRY'].name" -o tsv
  if (-not $have) {
    Show "az cognitiveservices account create -g $APP_RG -n $APP_FOUNDRY -l $LOCATION --kind AIServices --sku S0 --custom-domain $APP_FOUNDRY --allow-project-management --assign-identity --yes"
    az cognitiveservices account create -g $APP_RG -n $APP_FOUNDRY -l $LOCATION --kind AIServices --sku S0 `
      --custom-domain $APP_FOUNDRY --allow-project-management --assign-identity --yes -o none
    if (-not $?) { throw 'Foundry resource create failed' }
  }
  $have = az cognitiveservices account project list -g $APP_RG -n $APP_FOUNDRY --query "[].name" -o tsv 2>$null
  if (-not ($have -match $PROJECT)) {
    Show "az cognitiveservices account project create -g $APP_RG -n $APP_FOUNDRY --project-name $PROJECT -l $LOCATION"
    az cognitiveservices account project create -g $APP_RG -n $APP_FOUNDRY --project-name $PROJECT -l $LOCATION -o none
    if (-not $?) { throw 'project create failed' }
  }
  $APP_FOUNDRY_ID = az cognitiveservices account show -g $APP_RG -n $APP_FOUNDRY --query id -o tsv
  $PROJECT_PRINCIPAL_ID = az cognitiveservices account project show -g $APP_RG -n $APP_FOUNDRY --project-name $PROJECT --query identity.principalId -o tsv
  Write-Host "🆔 Project identity: $PROJECT_PRINCIPAL_ID"
  Show 'az role assignment create (me) --role Foundry User --scope <app Foundry resource>'
  az role assignment create --assignee-object-id (az ad signed-in-user show --query id -o tsv) --assignee-principal-type User `
    --role '53ca6127-db72-4b80-b1b0-d745d6d5456d' --scope $APP_FOUNDRY_ID -o none
  Show 'az role assignment create (project identity) --role "AI Gateway Models User" --scope <gateway>/workspaces/default'
  az role assignment create --assignee-object-id $PROJECT_PRINCIPAL_ID --assignee-principal-type ServicePrincipal `
    --role 'a6b68e3d-a1f0-4c60-8678-237c050cf4ea' --scope "$GATEWAY_ID/workspaces/default" -o none

  $MODEL_NAME = az aigateway model show --ids $MODEL_ID --query properties.deployment.modelName -o tsv
  $MODEL_VERSION = az aigateway model show --ids $MODEL_ID --query properties.deployment.modelVersion -o tsv
  Write-Host "🤖 $AI_GATEWAY_MODEL runs $MODEL_NAME version $MODEL_VERSION"
  $GATEWAY_JSON = @{ id = $GATEWAY_ID; name = $GATEWAY; gatewayUrl = $AI_GATEWAY_URL; location = $LOCATION
    subscriptionId = (az account show --query id -o tsv); resourceGroup = $RG } | ConvertTo-Json -Compress
  $MODELS_JSON = ConvertTo-Json -Compress -Depth 5 -InputObject @(
    @{ name = $AI_GATEWAY_MODEL; properties = @{ model = @{ name = $MODEL_NAME; version = $MODEL_VERSION; format = 'OpenAI' } } })
  $conn = Join-Path $TMP 'connection.json'
  @{ properties = @{ category = 'ApiManagement'; target = "$AI_GATEWAY_URL/default/models/openai/v1"; authType = 'ProjectManagedIdentity'
      audience = 'https://azure-api.net/aigateway'; isSharedToAll = $false
      metadata = @{ apimResourceKind = 'AiGateway'; apimResource = $GATEWAY_JSON; deploymentInPath = 'false'; inferenceAPIVersion = ''
        upstreamSurface = 'responses'; models = $MODELS_JSON } } } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $conn -Encoding utf8NoBOM
  Show "az rest -m put --body '@connection.json' -u https://management.azure.com<app Foundry>/projects/$PROJECT/connections/${CONNECTION}?api-version=2025-06-01   # category ApiManagement, authType ProjectManagedIdentity, audience https://azure-api.net/aigateway"
  az rest -m put -o none --body "@$conn" -u "https://management.azure.com$APP_FOUNDRY_ID/projects/$PROJECT/connections/${CONNECTION}?api-version=2025-06-01"
  if (-not $?) { throw 'connection create failed' }
  Remove-Item -LiteralPath $conn
  $c = az cognitiveservices account project connection show -g $APP_RG -n $APP_FOUNDRY --project-name $PROJECT `
    --connection-name $CONNECTION --query "{name: name, category: properties.category, authType: properties.authType, target: properties.target}" -o json
  $c
  Write-Host 'Waiting 90 s for the project role on the gateway to apply'
  Start-Sleep -Seconds 90
  $res = [ordered]@{ connection = ($c | ConvertFrom-Json) }
  function Project-Call([string]$path, $body) {
    $tok = az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv
    $r = Invoke-WebRequest -Method Post -Uri "$env:FOUNDRY_PROJECT_ENDPOINT$path" -Headers @{ Authorization = "Bearer $tok" } `
      -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 6) -SkipHttpErrorCheck
    $j = try { $r.Content | ConvertFrom-Json -Depth 30 } catch { $r.Content }
    [pscustomobject]@{ status = [int]$r.StatusCode; retry_after = ($r.Headers['Retry-After'] | Select-Object -First 1); body = $j; time = (Get-Date).ToUniversalTime().ToString('o') }
  }
  Show "POST $env:FOUNDRY_PROJECT_ENDPOINT/openai/v1/responses   model=$env:FOUNDRY_MODEL"
  $t0 = Get-Date
  while ($true) {
    $r = Project-Call '/openai/v1/responses' @{ model = $env:FOUNDRY_MODEL; input = 'In one sentence, what does an AI gateway do?' }
    $s = [int]((Get-Date) - $t0).TotalSeconds
    if ($r.status -eq 200) { Write-Host "HTTP 200 (+$s s): $((($r.body.output | Where-Object type -eq 'message').content[0].text))"; break }
    Write-Host "HTTP $($r.status) (+$s s): $(($r.body | ConvertTo-Json -Depth 6 -Compress) -replace '(?<=.{300}).+', '…')"
    if ($s -gt 600) { break }
    Start-Sleep -Seconds 30
  }
  $res.responses = $r
  Show "POST $env:FOUNDRY_PROJECT_ENDPOINT/openai/v1/chat/completions   model=$env:FOUNDRY_MODEL"
  $r = Project-Call '/openai/v1/chat/completions' @{ model = $env:FOUNDRY_MODEL; messages = @(@{ role = 'user'; content = 'Hi' }) }
  Write-Host "HTTP $($r.status)  $(($r.body | ConvertTo-Json -Depth 6 -Compress) -replace '(?<=.{400}).+', '…')"
  $res.chat = $r

  Show "az aigateway model policy set-token-limit --ids <model gpt-5.4-mini> --token-limit 300 --token-period minute --token-counter-key Identity"
  az aigateway model policy set-token-limit --ids $MODEL_ID --token-limit 300 --token-period minute --token-counter-key Identity -o none
  Write-Host '⏳ Waiting 60 seconds for a fresh token window'; Start-Sleep -Seconds 60
  Show 'four Responses calls through the project, "Write a short paragraph about token limits."'
  $res.limit = @()
  foreach ($i in 1..4) {
    $r = Project-Call '/openai/v1/responses' @{ model = $env:FOUNDRY_MODEL; input = 'Write a short paragraph about token limits.' }
    if ($r.status -eq 429) { Write-Host "🚦 #${i}: 429, retry after $($r.retry_after) s   $($r.body.error.code): $((($r.body.error.message) -split ' Request ID')[0])" }
    else { Write-Host "✅ #${i}: $($r.status)  tokens $($r.body.usage.total_tokens)" }
    $res.limit += $r
  }
  Show "az aigateway model policy remove --ids <model gpt-5.4-mini> --remove-token-limit true"
  az aigateway model policy remove --ids $MODEL_ID --remove-token-limit true -o none
  SaveRaw 's11_foundry_connection.json' $res
  Stamp 'STAGE11=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
