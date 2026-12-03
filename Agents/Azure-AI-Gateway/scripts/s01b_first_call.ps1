# Stage 1b = the rest of official lab 02: aliases, runtime key, first calls (Chat Completions, Responses), 401 without a key.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s01b_first_call_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 1b: lab 02 aliases, key, first call'
  GatewayContext
  Write-Host "🆔 Gateway: $GATEWAY_ID"
  Write-Host "🌐 Runtime URL: $env:AI_GATEWAY_URL"
  foreach ($m in @($MINI, $SOL)) {
    Show "az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $m --backend-model resource-id=""`$MODELS/$m"""
    az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $m --backend-model resource-id="$MODELS/$m" `
      --query "{alias:properties.aliasName, target:properties.backendModels[0].resourceId}" -o table
    if (-not $?) { throw "alias $m failed" }
  }
  $have = az aigateway api-key list -g $RG --gateway-name $GATEWAY --query "[?name=='app-first-call'].name" -o tsv
  if (-not $have) {
    Show "az aigateway api-key create -g $RG --gateway-name $GATEWAY -n app-first-call --query ""{name:name, state:properties.state}"""
    az aigateway api-key create -g $RG --gateway-name $GATEWAY -n app-first-call --query "{name:name, state:properties.state}" -o table
    if (-not $?) { throw 'api key create failed' }
  }
  UseKey 'app-first-call'
  Show "az aigateway model list -g $RG --gateway-name $GATEWAY --query ""[].{name:name, provider:properties.providerKind}"" -o table"
  az aigateway model list -g $RG --gateway-name $GATEWAY --query "[].{name:name, provider:properties.providerKind}" -o table
  Show "az aigateway model-alias list -g $RG --gateway-name $GATEWAY --query ""[].{alias:properties.aliasName}"" -o table"
  az aigateway model-alias list -g $RG --gateway-name $GATEWAY --query "[].{alias:properties.aliasName}" -o table

  Show "Invoke-WebRequest POST `$AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=$MINI  'Write a one-sentence status update.'  (Authorization: Bearer <key>)"
  $r = Chat $MINI 'Write a one-sentence status update.'
  for ($i = 0; $i -lt 8 -and $r.status -ne 200; $i++) { Write-Host "  HTTP $($r.status) $($r.body.error.code) - retrying in 15 s"; Start-Sleep -Seconds 15; $r = Chat $MINI 'Write a one-sentence status update.' }
  Write-Host "HTTP $($r.status)  $($r.seconds) s  model: $($r.body.model)  x-ms-served-model: $($r.headers['x-ms-served-model'])"
  Write-Host ("🤖 " + $r.body.choices[0].message.content)
  SaveRaw 's01b_first_call_chat.json' $r

  Show "Invoke-RestMethod POST `$AI_GATEWAY_URL/default/models/openai/v1/responses  model=$MINI  input='Summarize what an AI gateway does in one sentence.'"
  $resp = Invoke-RestMethod -Method Post -Uri "$($env:AI_GATEWAY_URL.TrimEnd('/'))/default/models/openai/v1/responses" `
    -Headers @{ Authorization = "Bearer $env:AI_GATEWAY_API_KEY" } -ContentType 'application/json' `
    -Body (@{ model = $MINI; input = 'Summarize what an AI gateway does in one sentence.' } | ConvertTo-Json)
  Write-Host "model: $($resp.model)"
  Write-Host ("🤖 " + ((($resp.output | Where-Object type -eq 'message').content.text) -join ''))
  SaveRaw 's01b_first_call_responses.json' $resp

  Show "Invoke-WebRequest POST `$AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=$MINI  'ping'  (no Authorization header)"
  $n = Chat $MINI 'ping' -key ''
  Write-Host "🚦 Without a key: HTTP $($n.status)"
  SaveRaw 's01b_no_key.json' $n
  Show "Invoke-WebRequest POST ... model=$SOL  'Say hi in five words.'"
  $s = Chat $SOL 'Say hi in five words.'
  Write-Host "HTTP $($s.status)  $($s.seconds) s  model: $($s.body.model)"
  SaveRaw 's01b_sol_call.json' $s
  Stamp 'STAGE1B=PASS'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
