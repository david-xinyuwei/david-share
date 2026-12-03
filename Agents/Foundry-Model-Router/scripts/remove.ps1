# Removes what the stage scripts created: the resource group ROUTER_RESOURCE_GROUP with the Foundry resource and its
# deployments, then purges the soft-deleted Foundry resource so that its name can be used again. Without -Delete it only
# lists what it would remove. It deletes the whole resource group: use a group that holds nothing but this test.
param([switch]$Delete)
. "$PSScriptRoot\common.ps1"
if ((az group exists -n $RG) -ne 'true') { Write-Host "Resource group $RG does not exist"; return }
Show "az resource list -g $RG -o table"
az resource list -g $RG --query "[].{name:name, type:type}" -o table
Show "az cognitiveservices account deployment list -g $RG -n $FOUNDRY_ACCOUNT -o table"
az cognitiveservices account deployment list -g $RG -n $FOUNDRY_ACCOUNT --query "[].{name:name, model:properties.model.name, sku:sku.name, capacity:sku.capacity}" -o table
if (-not $Delete) { Write-Host "`nList only. Run with -Delete to delete $RG and purge the Foundry resource $FOUNDRY_ACCOUNT."; return }

Show "az group delete -n $RG --yes"
az group delete -n $RG --yes
if (-not $?) { throw 'resource group delete failed' }
if (az cognitiveservices account list-deleted --query "[?name=='$FOUNDRY_ACCOUNT'].name" -o tsv) {
  Show "az cognitiveservices account purge -l $LOCATION -g $RG -n $FOUNDRY_ACCOUNT"
  az cognitiveservices account purge -l $LOCATION -g $RG -n $FOUNDRY_ACCOUNT
  if (-not $?) { throw "purge of $FOUNDRY_ACCOUNT failed" }
}
$left = az group exists -n $RG
$deleted = az cognitiveservices account list-deleted --query "[?name=='$FOUNDRY_ACCOUNT'].name" -o tsv
Write-Host "resource group exists: $left"
Write-Host ('soft-deleted Foundry resource left: ' + $(if ($deleted) { $deleted } else { 'none' }))
if ($left -eq 'true' -or $deleted) { Write-Host 'REMOVE=INCOMPLETE'; exit 1 }
Write-Host 'REMOVE=PASS'
