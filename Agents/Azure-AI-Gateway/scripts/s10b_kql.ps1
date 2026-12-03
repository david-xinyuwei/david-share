# Stage 10b = lab 13 "Query telemetry with KQL", read-only. The lab's starter query returned no rows in stage 10
# although spans had arrived, so first list what the gateway's spans carry, then count model calls by the names found.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s10b_kql_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 10b: KQL over the gateway spans'
  $LAW_CUSTOMER_ID = az monitor log-analytics workspace show -g $RG -n "$GATEWAY-logs" --query customerId -o tsv
  # KQL strings in single quotes: az.cmd drops double quotes on Windows; in the run three of these queries had them and failed.
  $queries = [ordered]@{
    tables      = 'search * | where TimeGenerated > ago(3h) | summarize Rows = count() by $table'
    span_names  = 'OTelSpans | where TimeGenerated > ago(3h) | summarize Spans = count() by Name, Kind | order by Spans desc'
    attr_keys   = "OTelSpans | where TimeGenerated > ago(3h) | where Kind =~ 'Server' | take 50 | mv-expand k = bag_keys(Attributes) | summarize n = count() by tostring(k) | order by n desc"
    server_span = "OTelSpans | where TimeGenerated > ago(3h) | where Kind =~ 'Server' | take 1 | project Name, Attributes"
    starter     = "OTelSpans | where TimeGenerated > ago(3h) | where Kind =~ 'Server' and tostring(Attributes['http.route']) contains '/models/' | summarize Calls = count() by Model = tostring(Attributes['gen_ai.request.model']), Status = toint(Attributes['http.response.status_code'])"
  }
  $res = [ordered]@{}
  foreach ($k in $queries.Keys) {
    Show "az monitor log-analytics query -w <workspace> --analytics-query `"$($queries[$k])`""
    $rows = az monitor log-analytics query -w $LAW_CUSTOMER_ID --analytics-query $queries[$k] -o json | ConvertFrom-Json
    $rows | Format-Table -AutoSize | Out-String -Width 250 | Write-Host
    $res[$k] = $rows
  }
  SaveRaw 's10b_kql.json' $res
  Stamp 'STAGE10B=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
