# Stage 0 = the Foundry resource and the two model deployments that the model router stages use. In our run the same
# az commands created them in the first stage of the AI Gateway test (official lab 02); this script keeps only that part
# and gives you, the signed-in user, the Foundry User role on the resource, because the stages call it with your
# Microsoft Entra token.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s00_foundry_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 0: Foundry resource, two deployments, Foundry User role for you'
  Show 'az account show --query "{name:name, id:id}" -o table'
  az account show --query "{name:name, id:id}" -o table

  Show "az group create -n $RG -l $LOCATION --tags purpose=model-router-test"
  az group create -n $RG -l $LOCATION --tags purpose=model-router-test --query "{name:name, location:location, state:properties.provisioningState}" -o table
  if (-not $?) { throw 'resource group create failed' }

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
  FoundryContext
  Show 'az cognitiveservices account show --query "{endpoint:properties.endpoint, localAuthDisabled:properties.disableLocalAuth}" -o table'
  az cognitiveservices account show -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --query "{endpoint:properties.endpoint, localAuthDisabled:properties.disableLocalAuth}" -o table

  # The data plane accepts your Entra token only with a role that has data actions on the resource.
  $me = az ad signed-in-user show --query id -o tsv
  if (-not $me) { throw 'could not read your object ID (az ad signed-in-user show)' }
  Show 'az role assignment create --assignee-object-id <you> --assignee-principal-type User --role "53ca6127-db72-4b80-b1b0-d745d6d5456d" --scope $FOUNDRY_ID'
  az role assignment create --assignee-object-id $me --assignee-principal-type User `
    --role "53ca6127-db72-4b80-b1b0-d745d6d5456d" --scope $FOUNDRY_ID --query "{role:roleDefinitionName}" -o table
  if (-not $?) { throw 'role assignment failed' }
  Write-Host "🔐 You have the Foundry User role on $FOUNDRY_ACCOUNT; it can take a few minutes to apply"
  Stamp 'STAGE0=PASS'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
