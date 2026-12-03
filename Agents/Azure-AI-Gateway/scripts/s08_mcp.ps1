# Stage 8 = official labs 04 (federate MCP tools) and 05 (MCP tool controls), Azure CLI track, with the labs' own
# list-tools and trigger-request-rate scripts. Backend: the public Microsoft Learn MCP server, no credentials.
# At the end the rate limit is removed and the catalog restored; the learn MCP server stays until scripts/remove.ps1.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s08_mcp_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 8: labs 04 and 05, MCP server learn'
  GatewayContext
  UseKey 'app-first-call'
  $tmp = Join-Path $TMP 'mcp.json'
  function Try-Script([scriptblock]$sb) { try { & $sb | Out-String -Width 200 | Write-Host } catch { Write-Host "❌ $($_.Exception.Message)" } }
  $have = az aigateway mcp list -g $RG --gateway-name $GATEWAY --query "[?name=='learn'].name" -o tsv
  if (-not $have) {
    ConvertTo-Json -Depth 10 -Compress -InputObject @(
      @{ kind = 'mcp'; namespace = 'learn'; required = $true; mcp = @{ transport = 'streamableHttp'; url = 'https://learn.microsoft.com/api/mcp' } }
    ) | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
    Show "az aigateway mcp create -g $RG --gateway-name $GATEWAY -n learn --display-name ""Microsoft Learn"" --description ""Search and fetch official Microsoft documentation and code samples."" --endpoints '@endpoints.json'"
    az aigateway mcp create -g $RG --gateway-name $GATEWAY -n learn --display-name 'Microsoft Learn' `
      --description 'Search and fetch official Microsoft documentation and code samples.' --endpoints "@$tmp" `
      --query "{name:name,mcpEndpoint:properties.gatewayEndpoints[0].url}" -o json
    if (-not $?) { throw 'mcp create failed' }
    Remove-Item -LiteralPath $tmp
    Write-Host 'Waiting 30 s'
    Start-Sleep -Seconds 30
  }
  Show "./infra/list-tools.ps1 -Server learn -Tool learn_microsoft_docs_search -Query ""How do I add a token limit in AI Gateway?""      # official helper of lab 04"
  Try-Script { & "$LABS\04-federate-mcp-tools\infra\list-tools.ps1" -Server learn -Tool learn_microsoft_docs_search -Query 'How do I add a token limit in AI Gateway?' }

  Show "az aigateway mcp source add -g $RG --gateway-name $GATEWAY -n learn --namespace docs --kind mcp --required false --mcp '@mcp.json'   # the same Learn server again, optional"
  @{ transport = 'streamableHttp'; url = 'https://learn.microsoft.com/api/mcp' } | ConvertTo-Json -Compress | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az aigateway mcp source add -g $RG --gateway-name $GATEWAY -n learn --namespace docs --kind mcp --required false --mcp "@$tmp" `
    --query "[].{namespace:namespace,mode:mode,url:mcp.endpoint.url}" -o table
  Remove-Item -LiteralPath $tmp
  Start-Sleep -Seconds 30
  Show './infra/list-tools.ps1 -Server learn      # tools of both backends, kept apart by namespace'
  Try-Script { & "$LABS\04-federate-mcp-tools\infra\list-tools.ps1" -Server learn }

  Show "az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --versions 2025-06-18 --query properties.versions"
  az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --versions 2025-06-18 --query properties.versions -o json
  Start-Sleep -Seconds 30
  $mcp = "$($env:AI_GATEWAY_URL.TrimEnd('/'))/default/toolservers/learn/mcp"
  $headers = @{ Authorization = "Bearer $env:AI_GATEWAY_API_KEY"; Accept = 'application/json, text/event-stream' }
  $body = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"pwsh","version":"1.0"}}}'
  Show "POST $mcp   initialize, protocolVersion 2025-03-26"
  $r = Invoke-WebRequest -Method Post -Uri $mcp -Headers $headers -ContentType 'application/json' -Body $body -SkipHttpErrorCheck
  Write-Host "HTTP $($r.StatusCode)  $($r.Content)"
  Show "POST $mcp   tools/list with MCP-Protocol-Version 2026-07-28 (not in the list): expect 400"
  $r = Invoke-WebRequest -Method Post -Uri $mcp -SkipHttpErrorCheck -ContentType 'application/json' `
    -Headers ($headers + @{ 'MCP-Protocol-Version' = '2026-07-28' }) -Body '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
  Write-Host "HTTP $($r.StatusCode)  $($r.Content)"

  # ---- lab 05
  Show "az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --allow-list ""*_search"" --block-list ""*code_sample*"""
  az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --allow-list '*_search' --block-list '*code_sample*' `
    --query "properties.{allowList:allowList,blockList:blockList}" -o json
  Start-Sleep -Seconds 30
  Show './infra/list-tools.ps1 -Server learn -Tool learn_microsoft_docs_search -Query "What is AI Gateway?"      # official helper of lab 05'
  Try-Script { & "$LABS\05-mcp-tool-controls\infra\list-tools.ps1" -Server learn -Tool learn_microsoft_docs_search -Query 'What is AI Gateway?' }
  Show './infra/list-tools.ps1 -Server learn -Tool learn_microsoft_code_sample_search -Query "Python MCP client"      # listed but blocked'
  Try-Script { & "$LABS\05-mcp-tool-controls\infra\list-tools.ps1" -Server learn -Tool learn_microsoft_code_sample_search -Query 'Python MCP client' }

  $URL = "https://management.azure.com$GATEWAY_ID/workspaces/default/toolServers/learn?api-version=2026-11-01"
  Show "az rest --method patch --url .../toolServers/learn --body '{""properties"":{""accessState"":""blocked""}}'"
  '{"properties":{"accessState":"blocked"}}' | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az rest --method patch --url $URL --body "@$tmp" --query properties.accessState -o tsv
  Remove-Item -LiteralPath $tmp
  Start-Sleep -Seconds 30
  Show './infra/list-tools.ps1 -Server learn      # expect initialize to fail with AccessBlockedByGateway'
  Try-Script { & "$LABS\05-mcp-tool-controls\infra\list-tools.ps1" -Server learn }
  Show "az rest --method patch --url .../toolServers/learn --body '{""properties"":{""accessState"":""active""}}'"
  '{"properties":{"accessState":"active"}}' | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az rest --method patch --url $URL --body "@$tmp" --query properties.accessState -o tsv
  Remove-Item -LiteralPath $tmp
  Start-Sleep -Seconds 30
  Show './infra/list-tools.ps1 -Server learn      # connects again'
  Try-Script { & "$LABS\05-mcp-tool-controls\infra\list-tools.ps1" -Server learn }

  $current = az aigateway mcp show -g $RG --gateway-name $GATEWAY -n learn -o json | ConvertFrom-Json
  $policies = @($current.properties.policies | Where-Object { $_ -and $_.type -ne 'requestRateLimit' })
  $keep = $policies
  $policies += [pscustomobject]@{ type = 'requestRateLimit'; count = 5; period = 'PT30S'; counterKey = @('identity') }
  ConvertTo-Json -Depth 10 -Compress -InputObject $policies | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  Show "az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --policies '@policies.json'   # requestRateLimit: 5 calls per 30 s per caller identity"
  az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --policies "@$tmp" --query properties.policies -o json
  Remove-Item -LiteralPath $tmp
  Start-Sleep -Seconds 45
  Show './infra/trigger-request-rate.ps1 -Server learn -Requests 8      # official helper of lab 05: expect 429 after 5 calls in 30 s'
  Try-Script { & "$LABS\05-mcp-tool-controls\infra\trigger-request-rate.ps1" -Server learn -Requests 8 }
  $final = az aigateway mcp show -g $RG --gateway-name $GATEWAY -n learn -o json | ConvertFrom-Json
  SaveRaw 's08_mcp_server.json' $final

  Show 'Clean up (configuration only): remove the rate limit, clear the allow and block lists; the server stays'
  ConvertTo-Json -Depth 10 -Compress -InputObject @($keep) | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
  az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --policies "@$tmp" --query properties.policies -o json
  Remove-Item -LiteralPath $tmp
  az aigateway mcp update -g $RG --gateway-name $GATEWAY -n learn --allow-list null --block-list null `
    --query "properties.{allowList:allowList,blockList:blockList}" -o json
  Stamp 'STAGE8=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
