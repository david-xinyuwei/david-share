#Requires -Version 7.3
<#
.SYNOPSIS
  Create every Azure resource of the sample, run the LangGraph agent on Azure Container Apps and add it as an A2A
  tool to a new Microsoft Copilot harness agent in Microsoft Foundry.

.DESCRIPTION
  1. Preflight: Azure CLI and Bicep, the signed-in account, resource providers, both models offered in the region and
     free quota for them, Python 3.10 or later.
  2. Resource group.
  3. infra/main.bicep, first pass: managed identity, container registry, Foundry resource with a project and the two
     model deployments, role assignments, Log Analytics and the Container Apps environment.
  4. Image: az acr build of agent/ in the registry (no Docker needed on this machine).
  5. infra/main.bicep, second pass: the container app with the LangGraph agent and the project's RemoteA2A
     connection with key auth.
  6. Check from this machine: the agent card answers without a key, a message without the key gets HTTP 401.
  7. The harness agent: a prompt agent on the Microsoft Copilot harness with the A2A tool (tools/harness.py create).

  Local state goes to -StateDir (default ~/.foundry-harness-a2a/<resource group>), never into the repository:
  outputs.json, a receipt of each run, the A2A key and a Python environment for tools/.
  Run it again with the same resource group to rebuild the image and update the app; the key is kept.

.EXAMPLE
  ./infra/up.ps1 -ResourceGroup rg-harness-a2a -Location swedencentral
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidatePattern('^[-\w.()]{1,90}$')][string]$ResourceGroup,
  [string]$Location = 'swedencentral',
  [string]$Subscription,
  [ValidatePattern('^[a-z][a-z0-9]{2,9}$')][string]$NamePrefix = 'harnessa2a',
  [string]$HarnessModel = 'gpt-5.5',
  [string]$HarnessModelVersion = '2026-04-24',
  [ValidateRange(1, 10000)][int]$HarnessCapacity = 200,
  [string]$AgentModel = 'gpt-4.1-mini',
  [string]$AgentModelVersion = '2025-04-14',
  [ValidateRange(1, 10000)][int]$AgentCapacity = 20,
  [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,62}$')][string]$AgentName = 'fx-harness',
  [string]$Python = $(if ($IsWindows) { 'python' } else { 'python3' }),
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version 3.0

$root = Split-Path -Parent $PSScriptRoot
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.foundry-harness-a2a') $ResourceGroup }
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
$utf8 = [Text.UTF8Encoding]::new($false)
$errFile = Join-Path $StateDir 'az-stderr.txt'
$started = Get-Date
$steps = [Collections.Generic.List[object]]::new()
$receipt = [ordered]@{ script = 'infra/up.ps1'; resourceGroup = $ResourceGroup; location = $Location; startedAt = $started.ToString('o'); steps = $steps }
$subArgs = @()

function Invoke-Az([string[]]$Arguments, [switch]$Json, [switch]$AllowFail, [switch]$NoSubscription) {
  $all = $Arguments + $(if ($NoSubscription) { @() } else { $subArgs })
  $out = & az @all 2>$errFile
  $code = $LASTEXITCODE
  if ($code -ne 0) {
    if ($AllowFail) { return $null }
    $err = (Get-Content -Raw -LiteralPath $errFile -ErrorAction SilentlyContinue) -replace '\s+', ' '
    throw "az $($Arguments[0..([Math]::Min(2, $Arguments.Count - 1))] -join ' ') failed (exit $code): $err"
  }
  $text = ($out -join "`n").Trim()
  if ($Json) { return $(if ($text) { $text | ConvertFrom-Json -Depth 64 } else { $null }) }
  return $text
}

function Step([string]$Name, [scriptblock]$Body) {
  $t = Get-Date
  Write-Host ("[{0:HH:mm:ss}] {1}" -f $t, $Name) -ForegroundColor Cyan
  try {
    $result = & $Body
    $steps.Add([ordered]@{ name = $Name; status = 'PASS'; seconds = [Math]::Round(((Get-Date) - $t).TotalSeconds, 1) })
    return $result
  } catch {
    $steps.Add([ordered]@{ name = $Name; status = 'FAIL'; seconds = [Math]::Round(((Get-Date) - $t).TotalSeconds, 1); error = "$($_.Exception.Message)" })
    throw
  }
}

function Get-FreeQuota($Usage, [string]$Name) {
  $u = @($Usage | Where-Object { $_ -and $_.name.value -eq $Name }) | Select-Object -First 1
  if (-not $u) { return $null }
  return [double]$u.limit - [double]$u.currentValue
}

function Save-Secret([string]$Path, [string]$Value) {
  [IO.File]::WriteAllText($Path, $Value, $utf8)
  if (-not $IsWindows) { & chmod 600 $Path }
}

function Deploy-Template([hashtable]$Values, [string]$Name) {
  # Parameters go through a file in the state directory, so the key never appears on a command line.
  $p = [ordered]@{ '$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'; contentVersion = '1.0.0.0'; parameters = [ordered]@{} }
  foreach ($k in $Values.Keys) { $p.parameters[$k] = @{ value = $Values[$k] } }
  $file = Join-Path $StateDir "$Name.parameters.json"
  Save-Secret $file ($p | ConvertTo-Json -Depth 8)
  $d = Invoke-Az @('deployment', 'group', 'create', '-g', $ResourceGroup, '-n', $Name, '-f', (Join-Path $PSScriptRoot 'main.bicep'),
                  '-p', "@$file", '-o', 'json') -Json
  $o = [ordered]@{}
  foreach ($prop in $d.properties.outputs.PSObject.Properties) { $o[$prop.Name] = $prop.Value.value }
  return $o
}

$status = 'FAIL'
try {
  # 1 ------------------------------------------------------------------------------------------------ preflight
  $plan = Step '1/7 preflight: Azure CLI, sign-in, providers, models and quota, Python' {
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) { throw 'Azure CLI not found: https://learn.microsoft.com/cli/azure/install-azure-cli' }
    $receipt.azureCli = (Invoke-Az @('version', '-o', 'json') -Json -NoSubscription).'azure-cli'
    & az bicep version *> $null
    if ($LASTEXITCODE -ne 0) { Invoke-Az @('bicep', 'install') -NoSubscription | Out-Null }
    $script:subArgs = $(if ($Subscription) { @('--subscription', $Subscription) } else { @() })
    $account = Invoke-Az @('account', 'show', '-o', 'json') -Json -AllowFail
    if (-not $account) { throw 'Not signed in to Azure: run az login (and az account set --subscription <id>) first.' }
    $receipt.subscriptionId = $account.id
    Write-Host "   subscription $($account.name) ($($account.id))"
    if ($account.user.type -eq 'servicePrincipal') {
      $principal = (Invoke-Az @('ad', 'sp', 'show', '--id', $account.user.name, '-o', 'json') -Json -NoSubscription).id
      $principalType = 'ServicePrincipal'
    } else {
      $principal = (Invoke-Az @('ad', 'signed-in-user', 'show', '-o', 'json') -Json -NoSubscription).id
      $principalType = 'User'
    }
    Write-Host "   deploying account $($account.user.name) ($principalType)"

    foreach ($ns in 'Microsoft.App', 'Microsoft.CognitiveServices', 'Microsoft.ContainerRegistry', 'Microsoft.OperationalInsights', 'Microsoft.ManagedIdentity') {
      $state = Invoke-Az @('provider', 'show', '-n', $ns, '--query', 'registrationState', '-o', 'tsv')
      if ($state -ne 'Registered') {
        Write-Host "   registering $ns ($state)"
        Invoke-Az @('provider', 'register', '-n', $ns, '--wait') | Out-Null
      }
    }

    $catalog = @(Invoke-Az @('cognitiveservices', 'model', 'list', '-l', $Location, '-o', 'json') -Json | Where-Object { $_ -and $_.kind -eq 'AIServices' })
    $usage = $null
    $existing = @()
    $ai = @(Invoke-Az @('cognitiveservices', 'account', 'list', '-g', $ResourceGroup, '-o', 'json') -Json -AllowFail |
            Where-Object { $_ -and $_.kind -eq 'AIServices' }) | Select-Object -First 1
    if ($ai) { $existing = @(Invoke-Az @('cognitiveservices', 'account', 'deployment', 'list', '-g', $ResourceGroup, '-n', $ai.name, '-o', 'json') -Json) }
    foreach ($w in @(@{ name = $HarnessModel; version = $HarnessModelVersion; capacity = $HarnessCapacity; flag = '-HarnessModel/-HarnessModelVersion' },
                     @{ name = $AgentModel; version = $AgentModelVersion; capacity = $AgentCapacity; flag = '-AgentModel/-AgentModelVersion' })) {
      $offered = @($catalog | Where-Object { $_.model.name -eq $w.name -and $_.model.version -eq $w.version -and
                   @($_.model.skus | Where-Object { $_ -and $_.name -eq 'GlobalStandard' }).Count })
      if (-not $offered.Count) { throw "Model $($w.name) version $($w.version) is not offered as Global Standard in $Location. Pick another -Location or $($w.flag)." }
      if (@($existing | Where-Object { $_ -and $_.name -eq $w.name }).Count) { Write-Host "   $($w.name) already deployed in this group: kept"; continue }
      if (-not $usage) { $usage = Invoke-Az @('cognitiveservices', 'usage', 'list', '-l', $Location, '-o', 'json') -Json }
      $free = Get-FreeQuota $usage "OpenAI.GlobalStandard.$($w.name)"
      if ($null -eq $free) { Write-Host "   $($w.name) Global Standard in ${Location}: quota not listed for this subscription; the deployment will tell" -ForegroundColor Yellow }
      elseif ($free -lt $w.capacity) { throw "No free $($w.name) Global Standard quota for $($w.capacity)K tokens/min in $Location ($free free). Lower the capacity, pick another -Location or request quota." }
      else { Write-Host "   $($w.name) $($w.version) Global Standard in ${Location}: $($free)K tokens/min free, $($w.capacity)K needed" }
    }

    $py = Get-Command $Python -ErrorAction SilentlyContinue
    if (-not $py) { throw "Python not found as '$Python': install Python 3.10 or later, or pass -Python <path>." }
    $ver = & $Python -c 'import sys; print("%d.%d" % sys.version_info[:2])'
    if ([version]$ver -lt [version]'3.10') { throw "Python $ver found; tools/ needs 3.10 or later (-Python <path>)." }
    $receipt.python = $ver
    [pscustomobject]@{ Principal = $principal; PrincipalType = $principalType }
  }

  # 2 ------------------------------------------------------------------------------------------------ resource group
  Step "2/7 resource group $ResourceGroup" {
    if ((Invoke-Az @('group', 'exists', '-n', $ResourceGroup)) -eq 'true') {
      Write-Host "   exists in $((Invoke-Az @('group', 'show', '-n', $ResourceGroup, '-o', 'json') -Json).location): kept; the resources go to $Location"
    } else {
      Invoke-Az @('group', 'create', '-n', $ResourceGroup, '-l', $Location, '--tags', 'app=foundry-harness-a2a', '-o', 'none') | Out-Null
      Write-Host "   created in $Location"
    }
  }

  $common = @{
    location = $Location; namePrefix = $NamePrefix
    harnessModel = $HarnessModel; harnessModelVersion = $HarnessModelVersion; harnessCapacity = $HarnessCapacity
    agentModel = $AgentModel; agentModelVersion = $AgentModelVersion; agentCapacity = $AgentCapacity
    deployerPrincipalId = $plan.Principal; deployerPrincipalType = $plan.PrincipalType
  }

  # 3 ------------------------------------------------------------------------------------------------ base resources
  $base = Step '3/7 Azure resources (infra/main.bicep, pass 1): identity, registry, Foundry project and models, roles, Container Apps environment' {
    $o = Deploy-Template $common 'harness-a2a-base'
    Write-Host "   Foundry resource $($o.aiName), project $($o.projectName); registry $($o.acrName)"
    $o
  }

  # 4 ------------------------------------------------------------------------------------------------ image
  $image = Step '4/7 image of the LangGraph agent (az acr build of agent/)' {
    $files = Get-ChildItem -LiteralPath (Join-Path $root 'agent') -File | Sort-Object Name
    $sha = [Security.Cryptography.SHA256]::Create()
    $all = [Collections.Generic.List[byte]]::new()
    foreach ($f in $files) { $all.AddRange([Text.Encoding]::UTF8.GetBytes($f.Name)); $all.AddRange([IO.File]::ReadAllBytes($f.FullName)) }
    $tag = ([BitConverter]::ToString($sha.ComputeHash($all.ToArray())) -replace '-', '').Substring(0, 12).ToLower()
    $ref = "$($base.acrLoginServer)/fxdesk:$tag"
    $have = Invoke-Az @('acr', 'repository', 'show-tags', '-n', $base.acrName, '--repository', 'fxdesk', '-o', 'json') -Json -AllowFail
    if (@($have | Where-Object { $_ -eq $tag }).Count) {
      Write-Host "   fxdesk:$tag already in the registry: kept"
    } else {
      Write-Host "   building fxdesk:$tag in $($base.acrName) (about a minute; log in $StateDir)"
      $log = Invoke-Az @('acr', 'build', '-r', $base.acrName, '-g', $ResourceGroup, '-t', "fxdesk:$tag", '--platform', 'linux/amd64',
                         (Join-Path $root 'agent'))
      [IO.File]::WriteAllText((Join-Path $StateDir "acr-build-$tag.log"), $log, $utf8)
      $have = Invoke-Az @('acr', 'repository', 'show-tags', '-n', $base.acrName, '--repository', 'fxdesk', '-o', 'json') -Json
      if (-not @($have | Where-Object { $_ -eq $tag }).Count) { throw "az acr build returned but fxdesk:$tag is not in $($base.acrName)" }
    }
    $ref
  }
  $receipt.image = $image

  # 5 ------------------------------------------------------------------------------------------------ app + connection
  $keyFile = Join-Path $StateDir 'a2a-key.txt'
  if (-not (Test-Path -LiteralPath $keyFile)) {
    $bytes = [byte[]]::new(32); [Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    Save-Secret $keyFile ([Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_'))
  }
  $key = (Get-Content -Raw -LiteralPath $keyFile).Trim()
  $out = Step '5/7 container app and RemoteA2A connection (infra/main.bicep, pass 2)' {
    $o = Deploy-Template ($common + @{ image = $image; a2aKey = $key }) 'harness-a2a-app'
    Remove-Item -LiteralPath (Join-Path $StateDir 'harness-a2a-app.parameters.json') -Force
    Write-Host "   container app $($o.appName) at $($o.appUrl); connection $($o.connectionName)"
    $o
  }

  # 6 ------------------------------------------------------------------------------------------------ endpoint check
  Step '6/7 A2A endpoint: agent card without a key, HTTP 401 for a message without the key' {
    $card = $null
    $deadline = (Get-Date).AddMinutes(5)
    while (-not $card -and (Get-Date) -lt $deadline) {
      try { $card = Invoke-RestMethod -Uri "$($out.appUrl)/.well-known/agent-card.json" -TimeoutSec 20 } catch { Start-Sleep -Seconds 10 }
    }
    if (-not $card) { throw "$($out.appUrl)/.well-known/agent-card.json did not answer within 5 minutes" }
    Write-Host "   agent card: $($card.name), A2A $($card.supportedInterfaces[0].protocolVersion) $($card.supportedInterfaces[0].protocolBinding)"
    $body = '{"jsonrpc":"2.0","id":"up-no-key","method":"SendMessage","params":{"message":{"messageId":"up-no-key","role":"ROLE_USER","parts":[{"text":"ping"}]}}}'
    $r = Invoke-WebRequest -Uri "$($out.appUrl)/" -Method Post -Body $body -ContentType 'application/json' -Headers @{ 'A2A-Version' = '1.0' } -SkipHttpErrorCheck -TimeoutSec 30
    if ($r.StatusCode -ne 401) { throw "a message without the key got HTTP $($r.StatusCode), expected 401" }
    Write-Host '   message without the key: HTTP 401'
  }

  # 7 ------------------------------------------------------------------------------------------------ harness agent
  $agent = Step "7/7 harness agent $AgentName (Microsoft Copilot harness, $HarnessModel, A2A tool $($out.connectionName))" {
    $venv = Join-Path $StateDir 'venv'
    $vpy = Join-Path $venv $(if ($IsWindows) { 'Scripts/python.exe' } else { 'bin/python' })
    if (-not (Test-Path -LiteralPath $vpy)) {
      Write-Host '   Python environment for tools/ (first run only: a few minutes)'
      & $Python -m venv $venv | Out-Host
      if ($LASTEXITCODE -ne 0) { throw 'python -m venv failed' }
    }
    & $vpy -m pip install --quiet --disable-pip-version-check -r (Join-Path $root 'tools/requirements.txt') | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'pip install -r tools/requirements.txt failed' }
    $result = $null
    $pyErr = Join-Path $StateDir 'harness-create-stderr.txt'
    for ($try = 1; $try -le 10 -and -not $result; $try++) {
      # The Azure AI User role of step 3 can take a few minutes to reach the Foundry data plane.
      $text = & $vpy (Join-Path $root 'tools/harness.py') create --endpoint $out.projectEndpoint --connection $out.connectionName --model $HarnessModel --agent $AgentName 2>$pyErr
      if ($LASTEXITCODE -eq 0) { $result = ($text | Select-Object -Last 1) | ConvertFrom-Json; break }
      $msg = (Get-Content -Raw -LiteralPath $pyErr) -replace '\s+', ' '
      if ($msg -notmatch 'PermissionDenied|AuthorizationFailed|\b403\b|lacks the required data action') { throw "tools/harness.py create failed: $($msg.Substring([Math]::Max(0, $msg.Length - 600)))" }
      Write-Host "   waiting for the role to reach the data plane ($try/10)"
      Start-Sleep -Seconds 30
    }
    if (-not $result) { throw 'tools/harness.py create still got 403 after 5 minutes' }
    Write-Host "   agent $($result.agent) version $($result.version)"
    $result
  }

  $outputs = [ordered]@{}
  foreach ($k in $out.Keys) { $outputs[$k] = $out[$k] }
  $outputs.resourceGroup = $ResourceGroup
  $outputs.location = $Location
  $outputs.subscriptionId = $receipt.subscriptionId
  $outputs.image = $image
  $outputs.agentName = $agent.agent
  $outputs.agentVersion = $agent.version
  $outputs.keyFile = $keyFile
  $outputs.python = Join-Path $StateDir $(if ($IsWindows) { 'venv/Scripts/python.exe' } else { 'venv/bin/python' })
  [IO.File]::WriteAllText((Join-Path $StateDir 'outputs.json'), ($outputs | ConvertTo-Json -Depth 5), $utf8)
  $status = 'PASS'

  Write-Host ''
  Write-Host 'The LangGraph agent is running and the harness agent can call it' -ForegroundColor Green
  Write-Host "  A2A endpoint   $($outputs.appUrl)"
  Write-Host "  Foundry        project $($outputs.projectName) in $($outputs.aiName), agent $($outputs.agentName)"
  Write-Host "  Check          ./infra/verify.ps1 -ResourceGroup $ResourceGroup"
  Write-Host "  Remove         ./infra/down.ps1 -ResourceGroup $ResourceGroup"
  Write-Host '  The container app bills while it runs (one replica); the models bill per token.'
} finally {
  $receipt.status = $status
  $receipt.finishedAt = (Get-Date).ToString('o')
  $receipt.minutes = [Math]::Round(((Get-Date) - $started).TotalMinutes, 1)
  $receiptFile = Join-Path $StateDir ('up-{0:yyyyMMdd-HHmmss}.json' -f $started)
  [IO.File]::WriteAllText($receiptFile, ($receipt | ConvertTo-Json -Depth 6), $utf8)
  Write-Host "receipt: $receiptFile ($status)"
}
