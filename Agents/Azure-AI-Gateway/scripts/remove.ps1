# Removes what the stage scripts created: the resource group AIGW_RESOURCE_GROUP with the gateway, both Foundry
# resources, their deployments, Log Analytics and Application Insights, then purges the two soft-deleted Foundry
# resources so that their names can be used again. Without -Delete it only lists what it would remove.
# It deletes the whole resource group: use a group that holds nothing but this test.
param([switch]$Delete)
. "$PSScriptRoot\common.ps1"
$APP_FOUNDRY = "$GATEWAY-apps"
if ((az group exists -n $RG) -ne 'true') { Write-Host "Resource group $RG does not exist"; return }
Show "az resource list -g $RG -o table"
az resource list -g $RG --query "[].{name:name, type:type}" -o table
if (-not $Delete) { Write-Host "`nList only. Run with -Delete to delete $RG and purge the Foundry resources $FOUNDRY_ACCOUNT and $APP_FOUNDRY."; return }

Show "az group delete -n $RG --yes"
az group delete -n $RG --yes
if (-not $?) { throw 'resource group delete failed' }
foreach ($a in $FOUNDRY_ACCOUNT, $APP_FOUNDRY) {
  if (az cognitiveservices account list-deleted --query "[?name=='$a'].name" -o tsv) {
    Show "az cognitiveservices account purge -l $LOCATION -g $RG -n $a"
    az cognitiveservices account purge -l $LOCATION -g $RG -n $a
    if (-not $?) { throw "purge of $a failed" }
  }
}
$left = az group exists -n $RG
$deleted = az cognitiveservices account list-deleted --query "[?name=='$FOUNDRY_ACCOUNT' || name=='$APP_FOUNDRY'].name" -o tsv
Write-Host "resource group exists: $left"
Write-Host ('soft-deleted Foundry resources left: ' + $(if ($deleted) { ($deleted -join ', ') } else { 'none' }))
if ($left -eq 'true' -or $deleted) { Write-Host 'REMOVE=INCOMPLETE'; exit 1 }
Write-Host 'REMOVE=PASS'
