# Stage 9 = official lab 11 (Microsoft Entra ID and RBAC), runtime part, with the lab's own assign-roles.ps1.
# Keyless calls with the signed-in user's token: first with no runtime role (expect 403), then with AI Gateway Models
# User on one alias only (that alias 200, another alias 403), then on all assets. A token for another audience is
# refused. The control-plane part (an app registration with a client secret) is not run. Role assignments stay.
. "$PSScriptRoot\common.ps1"
$log = Join-Path $RUN "console\s09_entra_$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
Start-Transcript -LiteralPath $log | Out-Null
try {
  Stamp 'Stage 9: lab 11 Entra ID, keyless calls'
  GatewayContext
  Remove-Item Env:AI_GATEWAY_API_KEY -ErrorAction SilentlyContinue
  Write-Host '🔑 AI_GATEWAY_API_KEY is removed, so every call in this stage is keyless'
  $url = "$($env:AI_GATEWAY_URL.TrimEnd('/'))/default/models/openai/v1/chat/completions"
  function Call-WithToken([string]$model, [string]$token) {
    $body = @{ model = $model; max_completion_tokens = 50; messages = @(@{ role = 'user'; content = 'Say hello in five words.' }) } | ConvertTo-Json -Depth 5
    $r = Invoke-WebRequest -Method Post -Uri $url -Headers @{ Authorization = "Bearer $token" } -ContentType 'application/json' -Body $body -SkipHttpErrorCheck
    $text = if ($r.StatusCode -eq 200) { ($r.Content | ConvertFrom-Json).choices[0].message.content } else { [string]$r.Content }
    [pscustomobject]@{ model = $model; status = [int]$r.StatusCode; text = $text; time = (Get-Date).ToUniversalTime().ToString('o') }
  }
  function Wait-For([string]$model, [int]$want, [int]$maxSeconds = 600) {
    $t0 = Get-Date
    while ($true) {
      $tok = az account get-access-token --scope https://ai.gateway.azure.com/Data.All --query accessToken -o tsv
      $c = Call-WithToken $model $tok
      $s = [int]((Get-Date) - $t0).TotalSeconds
      Write-Host ("  +{0,3} s  {1}: HTTP {2}" -f $s, $model, $c.status)
      if ($c.status -eq $want -or $s -ge $maxSeconds) { return $c }
      Start-Sleep -Seconds 30
    }
  }
  $res = [ordered]@{}
  Show 'az account get-access-token --scope https://ai.gateway.azure.com/Data.All'
  $TOKEN = az account get-access-token --scope https://ai.gateway.azure.com/Data.All --query accessToken -o tsv
  $payload = ($TOKEN -split '\.')[1].Replace('-', '+').Replace('_', '/')
  $payload = $payload.PadRight($payload.Length + (4 - $payload.Length % 4) % 4, '=')
  $claims = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($payload)) | ConvertFrom-Json
  Write-Host "Token claims: aud=$($claims.aud)  scp=$($claims.scp)  (tid, oid kept in raw)"
  $res.claims = $claims | Select-Object aud, scp, tid, oid, azp
  Show 'az role assignment list --all --assignee <me> (AI Gateway roles on this gateway)'
  $me = az ad signed-in-user show --query id -o tsv
  az role assignment list --all --assignee $me --query "[?contains(scope, '/aigateways/$GATEWAY')].{Role:roleDefinitionName, Scope:scope}" -o table
  Show "POST $url   model=$MINI, Authorization: Bearer <Entra token>, no runtime role yet"
  $res.no_role = Call-WithToken $MINI $TOKEN
  Write-Host "HTTP $($res.no_role.status)  $($res.no_role.text)"

  Show "./infra/assign-roles.ps1 -Role models -Scope ""alias:$MINI""      # official helper of lab 11"
  & "$LABS\11-entra-rbac\infra\assign-roles.ps1" -Role models -Scope "alias:$MINI" -ResourceGroup $RG -GatewayName $GATEWAY | Out-String | Write-Host
  Write-Host "Polling $MINI every 30 s until 200 (role assignments can take several minutes)"
  $res.alias_role_mini = Wait-For $MINI 200
  Write-Host "HTTP $($res.alias_role_mini.status)  $($res.alias_role_mini.text)"
  Show "POST $url   model=$SOL, the role covers only alias $MINI"
  $tok = az account get-access-token --scope https://ai.gateway.azure.com/Data.All --query accessToken -o tsv
  $res.alias_role_sol = Call-WithToken $SOL $tok
  Write-Host "HTTP $($res.alias_role_sol.status)  $($res.alias_role_sol.text)"

  Show './infra/assign-roles.ps1 -Role models      # all assets, the default workspace'
  & "$LABS\11-entra-rbac\infra\assign-roles.ps1" -Role models -ResourceGroup $RG -GatewayName $GATEWAY | Out-String | Write-Host
  Write-Host "Polling $SOL every 30 s until 200"
  $res.workspace_role_sol = Wait-For $SOL 200
  Write-Host "HTTP $($res.workspace_role_sol.status)  $($res.workspace_role_sol.text)"

  Show 'az account get-access-token --resource https://management.azure.com   # a token for the wrong audience'
  $wrong = az account get-access-token --resource https://management.azure.com --query accessToken -o tsv
  $res.wrong_audience = Call-WithToken $MINI $wrong
  Write-Host "HTTP $($res.wrong_audience.status)  $($res.wrong_audience.text)"
  Show 'az role definition list --query "[?starts_with(roleName, ''AI Gateway'')].{Role:roleName, Id:name}" -o table'
  az role definition list --query "[?starts_with(roleName, 'AI Gateway')].{Role:roleName, Id:name}" -o table
  SaveRaw 's09_entra.json' $res
  Stamp 'STAGE9=DONE'
}
finally { Stop-Transcript | Out-Null; Write-Host "console log: $log" }
