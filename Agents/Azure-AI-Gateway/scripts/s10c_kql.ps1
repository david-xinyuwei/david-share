# Stage 10c = lab 13 "Run the starter queries", read-only, with the lab's KQL strings in single quotes. On Windows the lab's
# PowerShell line passes the query through az.cmd, and cmd.exe strips its double quotes ("Server" became Server, error
# SEM0100, hidden by 2>$null in stage 10), so the "no spans" of stage 10 was a quoting error, not missing telemetry.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s10c_kql_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 10c: lab 13 starter KQL with single-quoted strings'
  $LAW_CUSTOMER_ID = az monitor log-analytics workspace show -g $RG -n "$GATEWAY-logs" --query customerId -o tsv
  $queries = [ordered]@{
    starter    = "OTelSpans | where TimeGenerated > ago(3h) | where Kind =~ 'Server' and tostring(Attributes['http.route']) contains '/models/' | summarize Calls = count() by Model = tostring(Attributes['gen_ai.request.model']), Status = toint(Attributes['http.response.status_code'])"
    by_route   = "OTelSpans | where TimeGenerated > ago(3h) | where Kind =~ 'Server' | summarize Spans = count() by Route = tostring(Attributes['http.route']), Status = toint(Attributes['http.response.status_code']) | order by Spans desc"
    attr_keys  = "OTelSpans | where TimeGenerated > ago(3h) | where Kind =~ 'Server' | take 50 | mv-expand k = bag_keys(Attributes) | summarize n = count() by Key = tostring(k) | order by n desc"
    client_ai  = "OTelSpans | where TimeGenerated > ago(3h) | where Name startswith 'chat ' | project TimeGenerated, Name, Model = tostring(Attributes['gen_ai.response.model']), InTok = toint(Attributes['gen_ai.usage.input_tokens']), OutTok = toint(Attributes['gen_ai.usage.output_tokens']), DurationMs | order by TimeGenerated asc | take 12"
    failed     = "OTelSpans | where TimeGenerated > ago(3h) | where Kind =~ 'Server' and toint(Attributes['http.response.status_code']) >= 400 or StatusCode =~ 'Error' | project TimeGenerated, Name, Kind, Status = tostring(Attributes['http.response.status_code']), StatusCode, StatusMessage | take 10"
    logs       = "OTelLogs | where TimeGenerated > ago(3h) | take 3 | project TimeGenerated, Body, Attributes"
  }
  $res = [ordered]@{}
  foreach ($k in $queries.Keys) {
    Show "az monitor log-analytics query -w <workspace> --analytics-query `"$($queries[$k])`""
    $rows = az monitor log-analytics query -w $LAW_CUSTOMER_ID --analytics-query $queries[$k] -o json | ConvertFrom-Json
    $rows | Select-Object * -ExcludeProperty TableName | Format-Table -AutoSize | Out-String -Width 260 | Write-Host
    $res[$k] = $rows
  }
  SaveRaw 's10c_kql.json' $res
  Stamp 'STAGE10C=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
