# Stage 1 = official labs 01 (provision the gateway) and 02 (publish a Foundry model, first call), PowerShell track.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s01_provision_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 1: lab 01 + lab 02'
  Show 'az account show --query "{name:name, id:id}" -o table'
  az account show --query "{name:name, id:id}" -o table

  Show "az group create -n $RG -l $LOCATION --tags purpose=aigateway-test"
  az group create -n $RG -l $LOCATION --tags purpose=aigateway-test --query "{name:name, location:location, state:properties.provisioningState}" -o table

  # lab 01: create the gateway in the default Standard SKU with a system-assigned managed identity
  $existing = az aigateway show -g $RG -n $GATEWAY --query properties.provisioningState -o tsv 2>$null
  if ($existing -eq 'Succeeded') {
    Write-Host "🚀 Gateway $GATEWAY already exists"
  } else {
    Show "az aigateway create -g $RG -n $GATEWAY --location $LOCATION --system-assigned true -o none"
    $t0 = Get-Date
    az aigateway create -g $RG -n $GATEWAY --location $LOCATION --system-assigned true -o none
    if (-not $?) { throw 'gateway create failed' }
    Write-Host ("🚀 Gateway $GATEWAY is ready in $LOCATION ({0:N1} s)" -f ((Get-Date) - $t0).TotalSeconds)
  }
  Show "az aigateway show -g $RG -n $GATEWAY --query ""{name:name, location:location, sku:sku.name, state:properties.provisioningState, host:properties.frontend.defaultHostname}"" -o table"
  az aigateway show -g $RG -n $GATEWAY --query "{name:name, location:location, sku:sku.name, state:properties.provisioningState, host:properties.frontend.defaultHostname}" -o table
  SaveRaw 's01_gateway.json' (az aigateway show -g $RG -n $GATEWAY -o json | ConvertFrom-Json)

  # Foundry account and two deployments for the labs (lab 02 publishes gpt-5-mini; we use gpt-5.4-mini and gpt-6-sol)
  Show "az cognitiveservices account create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT -l $LOCATION --kind AIServices --sku S0 --custom-domain $FOUNDRY_ACCOUNT --yes"
  $t0 = Get-Date
  az cognitiveservices account create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT -l $LOCATION --kind AIServices --sku S0 --custom-domain $FOUNDRY_ACCOUNT --yes -o none
  if (-not $?) { throw 'foundry account create failed' }
  Write-Host ("✨ Foundry account $FOUNDRY_ACCOUNT is ready ({0:N1} s)" -f ((Get-Date) - $t0).TotalSeconds)
  foreach ($d in @(@($MINI, $MINI_VERSION), @($SOL, $SOL_VERSION))) {
    Show "az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name $($d[0]) --model-name $($d[0]) --model-version $($d[1]) --model-format OpenAI --sku-name GlobalStandard --sku-capacity 50"
    $t0 = Get-Date
    az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name $d[0] --model-name $d[0] `
      --model-version $d[1] --model-format OpenAI --sku-name GlobalStandard --sku-capacity 50 --query "{name:name, state:properties.provisioningState}" -o table
    if (-not $?) { throw "deployment $($d[0]) failed" }
    Write-Host ("  ({0:N1} s)" -f ((Get-Date) - $t0).TotalSeconds)
  }

  GatewayContext
  $FOUNDRY_ENDPOINT = (az cognitiveservices account show -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --query properties.endpoint -o tsv).TrimEnd('/') + '/'
  Write-Host "🆔 Gateway: $GATEWAY_ID"
  Write-Host "🌐 Runtime URL: $env:AI_GATEWAY_URL"
  Write-Host "🌐 Foundry endpoint: $FOUNDRY_ENDPOINT"

  # lab 02: grant the gateway's identity the Foundry User role on the account
  $PRINCIPAL_ID = az aigateway show -g $RG -n $GATEWAY --query identity.principalId -o tsv
  Show 'az role assignment create --assignee-object-id $PRINCIPAL_ID --assignee-principal-type ServicePrincipal --role "53ca6127-db72-4b80-b1b0-d745d6d5456d" --scope $FOUNDRY_ID'
  az role assignment create --assignee-object-id $PRINCIPAL_ID --assignee-principal-type ServicePrincipal `
    --role "53ca6127-db72-4b80-b1b0-d745d6d5456d" --scope $FOUNDRY_ID --query "{role:roleDefinitionName, scope:scope}" -o table
  if (-not $?) { throw 'role assignment failed' }
  Write-Host "🔐 The gateway's identity has the Foundry User role on $FOUNDRY_ACCOUNT"

  # lab 02: create the Foundry provider (managed identity) and register both deployments
  Show "az aigateway model-provider create -g $RG --gateway-name $GATEWAY -n $PROVIDER --kind Foundry --display-name ""Foundry models"" --foundry ""{endpoint:'<foundry endpoint>',resourceIds:[<foundry id>],authentication:{kind:ManagedIdentity,...}}"""
  az aigateway model-provider create -g $RG --gateway-name $GATEWAY -n $PROVIDER `
    --kind Foundry --display-name "Foundry models" `
    --foundry "{endpoint:'$FOUNDRY_ENDPOINT',resourceIds:[$FOUNDRY_ID],authentication:{kind:ManagedIdentity,managedIdentity:{resource:'https://cognitiveservices.azure.com/'}}}" `
    --query "{name:name, kind:properties.modelProviderType}" -o table
  if (-not $?) { throw 'provider create failed' }
  foreach ($d in @(@($MINI, $MINI_VERSION), @($SOL, $SOL_VERSION))) {
    Show "az aigateway model create -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $($d[0]) --api-format OpenAIChatCompletions --supported-endpoints /openai/v1/chat/completions /openai/v1/responses --deployment-config ""{resourceId:<foundry id>/deployments/$($d[0]),modelName:$($d[0]),modelVersion:$($d[1])}"""
    az aigateway model create -g $RG --gateway-name $GATEWAY --provider-name $PROVIDER -n $d[0] `
      --display-name $d[0] --api-format OpenAIChatCompletions `
      --supported-endpoints /openai/v1/chat/completions /openai/v1/responses `
      --deployment-config "{resourceId:$FOUNDRY_ID/deployments/$($d[0]),modelName:$($d[0]),modelVersion:$($d[1])}" `
      --query "{name:name, deployment:properties.deployment.modelName, version:properties.deployment.modelVersion}" -o table
    if (-not $?) { throw "model create $($d[0]) failed" }
  }

  # lab 02: publish an alias named after the deployment, and create a runtime API key
  foreach ($m in @($MINI, $SOL)) {
    Show "az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $m --backend-model resource-id=""<models>/$m"""
    az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $m --backend-model resource-id="$MODELS/$m" `
      --query "{alias:properties.aliasName}" -o table
    if (-not $?) { throw "alias $m failed" }
  }
  Show "az aigateway api-key create -g $RG --gateway-name $GATEWAY -n app-first-call --query ""{name:name, state:properties.state}"""
  az aigateway api-key create -g $RG --gateway-name $GATEWAY -n app-first-call --query "{name:name, state:properties.state}" -o table
  if (-not $?) { throw 'api key create failed' }
  UseKey 'app-first-call'

  # lab 02 Verify: models, 200 with the key, 401 without it; Chat Completions and the Responses API
  Show "az aigateway model list -g $RG --gateway-name $GATEWAY --query ""[].{name:name, provider:properties.providerKind}"" -o table"
  az aigateway model list -g $RG --gateway-name $GATEWAY --query "[].{name:name, provider:properties.providerKind}" -o table
  Start-Sleep -Seconds 20
  Show "Invoke-WebRequest POST /default/models/openai/v1/chat/completions  model=$MINI  'Write a one-sentence status update.'  (Bearer key)"
  $r = Chat $MINI 'Write a one-sentence status update.'
  for ($i = 0; $i -lt 6 -and $r.status -ne 200; $i++) { Write-Host "  HTTP $($r.status), retrying in 20 s"; Start-Sleep -Seconds 20; $r = Chat $MINI 'Write a one-sentence status update.' }
  Write-Host "HTTP $($r.status)  $($r.seconds) s  served: $($r.headers['x-ms-served-model'])"
  Write-Host ("🤖 " + $r.body.choices[0].message.content)
  SaveRaw 's01_first_call_chat.json' $r
  Show "Invoke-RestMethod POST /default/models/openai/v1/responses  model=$MINI  input='Summarize what an AI gateway does in one sentence.'"
  $resp = Invoke-RestMethod -Method Post -Uri "$($env:AI_GATEWAY_URL.TrimEnd('/'))/default/models/openai/v1/responses" `
    -Headers @{ Authorization = "Bearer $env:AI_GATEWAY_API_KEY" } -ContentType 'application/json' `
    -Body (@{ model = $MINI; input = 'Summarize what an AI gateway does in one sentence.' } | ConvertTo-Json)
  Write-Host ("🤖 " + ((($resp.output | Where-Object type -eq 'message').content.text) -join ''))
  SaveRaw 's01_first_call_responses.json' $resp
  Show "Invoke-WebRequest POST /default/models/openai/v1/chat/completions  model=$MINI  'ping'  (no Authorization header)"
  $n = Chat $MINI 'ping' -key ''
  Write-Host "🚦 Without a key: HTTP $($n.status)"
  SaveRaw 's01_no_key.json' $n
  Stamp 'STAGE1=PASS'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
