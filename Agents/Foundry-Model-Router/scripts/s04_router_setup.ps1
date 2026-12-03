# Stage 4a = model router setup per Microsoft Learn "Deploy model router" and "Add Claude models":
# Claude models (version 1, Global Standard) and a model router deployment (2025-11-18) with a model subset, in the same Foundry resource.
# -Claude: deploy the two Claude models first (needs the real organization, industry and country for Anthropic's terms).
param([switch]$Claude, [string]$Org = '', [string]$Industry = '', [string]$Country = '')
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s04_router_setup_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 4a: Claude deployments and model router deployment'
  FoundryContext
  $models = @(
    @{ format = 'OpenAI'; name = $MINI; version = $MINI_VERSION },
    @{ format = 'OpenAI'; name = $SOL; version = $SOL_VERSION },
    @{ format = 'OpenAI'; name = 'gpt-5.4-nano'; version = '2026-03-17' })
  if ($Claude) {
    if (-not ($Org -and $Industry -and $Country)) { throw 'Claude deployments need -Org, -Industry and -Country of the real organization' }
    foreach ($c in 'claude-haiku-5-5', 'claude-sonnet-5-5') {
      $have = az cognitiveservices account deployment list -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --query "[?name=='$c'].name" -o tsv
      if (-not $have) {
        Show "az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name $c --model-name $c --model-version 1 --model-format Anthropic --sku-name GlobalStandard --sku-capacity 20 --organization-name <org> --industry <industry> --country <country>"
        $t0 = Get-Date
        az cognitiveservices account deployment create -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --deployment-name $c --model-name $c `
          --model-version 1 --model-format Anthropic --sku-name GlobalStandard --sku-capacity 20 `
          --organization-name $Org --industry $Industry --country $Country `
          --query "{name:name, model:properties.model.name, version:properties.model.version, state:properties.provisioningState}" -o table
        if (-not $?) { throw "$c deployment failed" }
        Write-Host ("  ({0:N1} s)" -f ((Get-Date) - $t0).TotalSeconds)
      }
      $models += @{ format = 'Anthropic'; name = $c; version = '1' }
    }
  }
  $body = @{
    sku        = @{ name = 'GlobalStandard'; capacity = 10 }
    properties = @{
      model   = @{ format = 'OpenAI'; name = 'model-router'; version = '2025-11-18' }
      routing = @{ mode = 'balanced'; models = $models }
    }
  }
  $tmp = Join-Path $TMP 'router.json'
  $body | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $tmp -Encoding utf8
  Get-Content -LiteralPath $tmp -Raw
  Show "az rest --method put --url ""https://management.azure.com`$FOUNDRY_ID/deployments/router-practice?api-version=2025-10-01-preview"" --body '@router.json'"
  $t0 = Get-Date
  $d = az rest --method put --url "https://management.azure.com$FOUNDRY_ID/deployments/router-practice?api-version=2025-10-01-preview" --body "@$tmp" | ConvertFrom-Json
  if (-not $d) { throw 'router deployment failed' }
  for ($i = 0; $i -lt 30 -and $d.properties.provisioningState -notin 'Succeeded', 'Failed'; $i++) {
    Start-Sleep -Seconds 10
    $d = az rest --method get --url "https://management.azure.com$FOUNDRY_ID/deployments/router-practice?api-version=2025-10-01-preview" | ConvertFrom-Json
  }
  Write-Host ("router-practice: {0}  ({1:N1} s)" -f $d.properties.provisioningState, ((Get-Date) - $t0).TotalSeconds)
  SaveRaw 's04_router_deployment.json' $d
  Show "az cognitiveservices account deployment list -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT -o table"
  az cognitiveservices account deployment list -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT `
    --query "[].{name:name, model:properties.model.name, version:properties.model.version, sku:sku.name, capacity:sku.capacity, state:properties.provisioningState}" -o table
  Remove-Item -LiteralPath $tmp -ErrorAction SilentlyContinue
  Stamp 'STAGE4A=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
