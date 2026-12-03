# Stage 10 = official lab 13 (monitor usage, cost, and traces), Azure CLI track, with the lab's own traffic script.
# Creates a Log Analytics workspace and an Application Insights component in the test resource group, turns on
# OTLP ingestion, lets the gateway's identity publish, adds the telemetry exporter, sends traffic, then queries the
# gateway's spans with the lab's starter KQL until they arrive. Everything stays until scripts/remove.ps1.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s10_monitoring_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 10: lab 13 monitoring'
  $env:AZURE_EXTENSION_USE_DYNAMIC_INSTALL = 'yes_without_prompt'
  GatewayContext
  $LOCATION = az aigateway show -g $RG -n $GATEWAY --query location -o tsv
  $LAW = "$GATEWAY-logs"; $AI = "$GATEWAY-insights"
  $LAW_CUSTOMER_ID = az monitor log-analytics workspace show -g $RG -n $LAW --query customerId -o tsv 2>$null
  if (-not $LAW_CUSTOMER_ID) {
    Show "az monitor log-analytics workspace create -g $RG -n $LAW -l $LOCATION --query customerId -o tsv"
    $LAW_CUSTOMER_ID = az monitor log-analytics workspace create -g $RG -n $LAW -l $LOCATION --query customerId -o tsv
    if (-not $LAW_CUSTOMER_ID) { throw 'workspace create failed' }
  }
  # Existence by exact name from the resource list: the first app-insights call installs the CLI extension and its
  # messages land on stdout, which made an earlier "show" look like a hit (run 12:30, create was skipped).
  $have = az resource list -g $RG --resource-type Microsoft.Insights/components --query "[].name" -o tsv
  if (-not (@($have) -contains $AI)) {
    Show "az monitor app-insights component create -g $RG -a $AI -l $LOCATION --kind web --application-type web --workspace $LAW"
    az monitor app-insights component create -g $RG -a $AI -l $LOCATION --kind web --application-type web --workspace $LAW -o none
    if (-not $?) { throw 'app insights create failed' }
  }
  Show "az resource update -g $RG -n $AI --resource-type Microsoft.Insights/components --api-version 2020-02-02 --set properties.AzureMonitorWorkspaceIngestionMode=Enabled"
  $COMPONENT_ID = az resource update -g $RG -n $AI --resource-type Microsoft.Insights/components --api-version 2020-02-02 `
    --set properties.AzureMonitorWorkspaceIngestionMode=Enabled --query id -o tsv
  if (-not $COMPONENT_ID) { throw "OTLP ingestion update failed: $AI not found" }
  $READY = "(properties.OTLPMetricsEndpoint && properties.OTLPLogsEndpoint && properties.OTLPTracesEndpoint) && properties.DataCollectionRuleResourceId || ''"
  $t0 = Get-Date
  while (-not (az resource show --ids $COMPONENT_ID --api-version 2020-02-02 --query $READY -o tsv)) {
    if (((Get-Date) - $t0).TotalSeconds -gt 600) { throw 'OTLP endpoints did not appear in 10 minutes' }
    Write-Host '⏳ Waiting for the OTLP endpoints'; Start-Sleep -Seconds 10
  }
  function otlp($name) { az resource show --ids $COMPONENT_ID --api-version 2020-02-02 --query "properties.$name" -o tsv }
  $DCR_ID = otlp DataCollectionRuleResourceId
  $METRICS_URL = otlp OTLPMetricsEndpoint; $LOGS_URL = otlp OTLPLogsEndpoint; $TRACES_URL = otlp OTLPTracesEndpoint
  Write-Host "🆔 Data Collection Rule: $(Split-Path $DCR_ID -Leaf)"
  Write-Host "🌐 Metrics endpoint: $(($METRICS_URL -split '/dataCollectionRules/')[0])"
  Write-Host "🌐 Logs and traces endpoint: $(($LOGS_URL -split '/dataCollectionRules/')[0])"
  $PRINCIPAL_ID = az aigateway show -g $RG -n $GATEWAY --query identity.principalId -o tsv
  Show "az role assignment create --assignee-object-id <gateway identity> --assignee-principal-type ServicePrincipal --role ""Monitoring Metrics Publisher"" --scope <DCR>"
  az role assignment create --assignee-object-id $PRINCIPAL_ID --assignee-principal-type ServicePrincipal `
    --role 'Monitoring Metrics Publisher' --scope $DCR_ID -o none
  $have = az aigateway telemetry-exporter list -g $RG --gateway-name $GATEWAY --query "[?name=='appinsights'].name" -o tsv
  if (-not $have) {
    Show "az aigateway telemetry-exporter create -g $RG --gateway-name $GATEWAY -n appinsights --kind OpenTelemetry --payload-capture false --open-telemetry ""{metricsEndpoint, logsEndpoint, tracesEndpoint, credentials:{managedIdentity:{resource:'https://monitor.azure.com'}}}"" --telemetry ""{attributes: tid, oid, appid, azp claims}"""
    az aigateway telemetry-exporter create -g $RG --gateway-name $GATEWAY -n appinsights --kind OpenTelemetry --payload-capture false `
      --open-telemetry "{metricsEndpoint:'$METRICS_URL',logsEndpoint:'$LOGS_URL',tracesEndpoint:'$TRACES_URL',credentials:{managedIdentity:{resource:'https://monitor.azure.com'}}}" `
      --telemetry "{attributes:[{source:{kind:claims,value:tid},signals:[logs,traces,metrics]},{source:{kind:claims,value:oid},signals:[logs,traces,metrics]},{source:{kind:claims,value:appid},signals:[logs,traces]},{source:{kind:claims,value:azp},signals:[logs,traces]}]}" `
      -o none
    if (-not $?) { throw 'telemetry exporter create failed' }
  }
  az aigateway telemetry-exporter list -g $RG --gateway-name $GATEWAY --query "[].{name:name, kind:properties.telemetryExporterType}" -o table
  Write-Host 'Waiting 120 s for the exporter and the role assignment to apply'
  Start-Sleep -Seconds 120
  UseKey 'app-first-call'
  $trafficStart = (Get-Date).ToUniversalTime()
  Show "./infra/generate-traffic.ps1 -Model $MINI -Requests 10 -ToolServer learn      # official helper of lab 13"
  & "$LABS\13-monitoring\infra\generate-traffic.ps1" -Model $MINI -Requests 10 -ToolServer learn | Out-String -Width 200 | Write-Host
  # KQL strings in single quotes: az.cmd drops double quotes on Windows (SEM0100); the run used the lab's double quotes here.
  $kql = "OTelSpans | where TimeGenerated > ago(1h) | where Kind =~ 'Server' and tostring(Attributes['http.route']) contains '/models/' | summarize Calls = count() by Model = tostring(Attributes['gen_ai.request.model']), Status = toint(Attributes['http.response.status_code'])"
  Show "az monitor log-analytics query -w <workspace> --analytics-query `"$kql`""
  $t0 = Get-Date; $rows = $null
  while ($true) {
    $rows = az monitor log-analytics query -w $LAW_CUSTOMER_ID --analytics-query $kql -o json 2>$null | ConvertFrom-Json
    $s = [int]((Get-Date) - $t0).TotalSeconds
    if ($rows -and @($rows).Count -gt 0) { break }
    if ($s -gt 1200) { Write-Host 'No spans after 20 minutes'; break }
    Write-Host "  +$s s: no spans yet"; Start-Sleep -Seconds 60
  }
  $rows | Format-Table -AutoSize | Out-String | Write-Host
  $kql2 = "OTelSpans | where TimeGenerated > ago(1h) | where Kind =~ 'Server' | summarize Spans = count() by Route = tostring(Attributes['http.route']), Status = toint(Attributes['http.response.status_code']) | order by Spans desc"
  Show "az monitor log-analytics query -w <workspace> --analytics-query `"$kql2`""
  $rows2 = az monitor log-analytics query -w $LAW_CUSTOMER_ID --analytics-query $kql2 -o json | ConvertFrom-Json
  $rows2 | Format-Table -AutoSize | Out-String -Width 220 | Write-Host
  $kql3 = 'OTelSpans | where TimeGenerated > ago(1h) | take 1 | project Name, Kind, Attributes'
  $one = az monitor log-analytics query -w $LAW_CUSTOMER_ID --analytics-query $kql3 -o json | ConvertFrom-Json
  SaveRaw 's10_monitoring.json' @{ traffic_start = $trafficStart.ToString('o'); workspace = $LAW; component = $AI; dcr = (Split-Path $DCR_ID -Leaf); by_model = $rows; by_route = $rows2; sample_span = $one }
  Stamp 'STAGE10=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
