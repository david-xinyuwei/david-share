# Stage 2 = official lab 22 (route an alias across models by priority and weight), PowerShell track.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s02_weights_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 2: lab 22 weights and priority'
  GatewayContext
  UseKey 'app-first-call'
  $ALIAS = 'chat'
  Show "az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $ALIAS --description ""Canary: 80/20 between the current and the new model"" --backend-model resource-id=""`$MODELS/$MINI"" priority=0 weight=80 --backend-model resource-id=""`$MODELS/$SOL"" priority=0 weight=20"
  az aigateway model-alias set -g $RG --gateway-name $GATEWAY -n $ALIAS `
    --description "Canary: 80/20 between the current and the new model" `
    --backend-model resource-id="$MODELS/$MINI" priority=0 weight=80 `
    --backend-model resource-id="$MODELS/$SOL" priority=0 weight=20 `
    --only-show-errors --query properties.backendModels -o json |
    ConvertFrom-Json | ForEach-Object { '{0}  priority {1}  weight {2}' -f ($_.resourceId -split '/')[-1], $_.priority, $_.weight }
  Start-Sleep -Seconds 15
  Show "./infra/count-models.ps1 -Alias $ALIAS -Count 40      # official helper of lab 22, unchanged"
  $split = & "$LABS\22-model-routing\infra\count-models.ps1" -Alias $ALIAS -Count 40
  SaveRaw 's02_weights_80_20.json' @($split)

  Show "az aigateway model-alias update -g $RG --gateway-name $GATEWAY -n $ALIAS --description ""Prefer the current model"" --backend-model resource-id=""`$MODELS/$MINI"" priority=0 weight=1 --backend-model resource-id=""`$MODELS/$SOL"" priority=1 weight=1"
  az aigateway model-alias update -g $RG --gateway-name $GATEWAY -n $ALIAS `
    --description "Prefer the current model" `
    --backend-model resource-id="$MODELS/$MINI" priority=0 weight=1 `
    --backend-model resource-id="$MODELS/$SOL" priority=1 weight=1 `
    --only-show-errors --query properties.backendModels -o json |
    ConvertFrom-Json | ForEach-Object { '{0}  priority {1}  weight {2}' -f ($_.resourceId -split '/')[-1], $_.priority, $_.weight }
  Start-Sleep -Seconds 15
  Show "./infra/count-models.ps1 -Alias $ALIAS -Count 10"
  $prio = & "$LABS\22-model-routing\infra\count-models.ps1" -Alias $ALIAS -Count 10
  SaveRaw 's02_priority.json' @($prio)
  Stamp 'STAGE2=PASS'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
