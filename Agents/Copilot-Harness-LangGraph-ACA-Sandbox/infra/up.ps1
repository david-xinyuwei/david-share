#Requires -Version 7.3
<#
.SYNOPSIS
  Create every Azure resource of the sample and an Azure Container Apps sandbox with locked egress, and set up the
  LangGraph agent with the Microsoft Copilot harness in its process on this machine; the harness's shell commands run
  in the sandbox.

.DESCRIPTION
  1. Preflight: Azure CLI and Bicep, the signed-in account, resource providers, sandbox groups offered in the region,
     both models offered there and free quota for them, Python 3.13 or later.
  2. Python environment for the LangGraph agent, the Copilot harness and tools/ in the state folder, and the Copilot
     runtime that the Copilot SDK pins (downloaded once from GitHub Releases and checked against its published
     checksum). This step creates nothing in Azure.
  3. Resource group.
  4. infra/main.bicep: Foundry resource with the two model deployments, sandbox group, and your two roles: Foundry User
     on the Foundry resource (both agents call their models with your sign-in) and the data-plane role on the sandbox
     group.
  5. Sandbox: create it. Nothing is installed in it.
  6. Egress policy: default Deny; only the hosts of -AllowHost are allowed (none by default).
  7. First model calls with your sign-in: one turn of the harness in this process with one command in the sandbox,
     and one call of the LangGraph agent's model.

  Local state goes to -StateDir (default ~/.copilot-harness-sandbox/<resource group>), never into the repository:
  outputs.json, sandbox.json, a receipt of each run, the LangGraph agent's conversations (langgraph.sqlite), the
  harness's sessions (copilot/), records of the turns and the Python environment. Run it again with the same resource
  group to check the deployment or after you changed a parameter: the sandbox is kept and the egress policy is set
  again. agent/ and harness/ run on this machine, so a change to them needs no new deployment.

.EXAMPLE
  ./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidatePattern('^[-\w.()]{1,90}$')][string]$ResourceGroup,
  [string]$Location = 'swedencentral',
  [string]$Subscription,
  [ValidatePattern('^[a-z][a-z0-9]{2,9}$')][string]$NamePrefix = 'harnesssbx',
  [string]$HarnessModel = 'gpt-5.5',
  [string]$HarnessModelVersion = '2026-04-24',
  [ValidateRange(1, 10000)][int]$HarnessCapacity = 200,
  [string]$AgentModel = 'gpt-4.1-mini',
  [string]$AgentModelVersion = '2025-04-14',
  [ValidateRange(1, 10000)][int]$AgentCapacity = 20,
  [string[]]$AllowHost = @(),
  [string]$SandboxCpu = '1000m',
  [string]$SandboxMemory = '2048Mi',
  [ValidateRange(1, 2147483647)][int]$AutoSuspendSeconds = 3600,
  [string]$Python = $(if ($IsWindows) { 'python' } else { 'python3' }),
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version 3.0

$root = Split-Path -Parent $PSScriptRoot
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-sandbox') $ResourceGroup }
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
$utf8 = [Text.UTF8Encoding]::new($false)
$consoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = $utf8 } catch { }  # tools/sbx.py prints UTF-8
$errFile = Join-Path $StateDir 'az-stderr.txt'
$venv = Join-Path $StateDir 'venv'
$vpy = Join-Path $venv $(if ($IsWindows) { 'Scripts/python.exe' } else { 'bin/python' })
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
  # Quota names do not always spell the model as the catalog does: gpt-4.1-mini is listed as "gpt4.1-mini".
  $want = ($Name -replace '-', '').ToLower()
  $u = @($Usage | Where-Object { $_ -and ($_.name.value -replace '-', '').ToLower() -eq $want }) | Select-Object -First 1
  if (-not $u) { return $null }
  return [double]$u.limit - [double]$u.currentValue
}

function Invoke-Sbx([string]$Command) {
  # Write-Host keeps the lines on the screen and in a transcript or a redirected log; they are not the step's result.
  & $vpy (Join-Path $root 'tools/sbx.py') $Command --state $StateDir | ForEach-Object { Write-Host $_ }
  if ($LASTEXITCODE -ne 0) { throw "tools/sbx.py $Command failed (exit $LASTEXITCODE); records in $(Join-Path $StateDir 'records')" }
}

$status = 'FAIL'
try {
  # 1 ------------------------------------------------------------------------------------------------ preflight
  $plan = Step '1/7 preflight: Azure CLI, sign-in, providers, sandbox groups, models and quota, Python' {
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

    $providers = @{}
    foreach ($ns in 'Microsoft.App', 'Microsoft.CognitiveServices') {
      $providers[$ns] = Invoke-Az @('provider', 'show', '-n', $ns, '-o', 'json') -Json
      if ($providers[$ns].registrationState -ne 'Registered') {
        Write-Host "   registering $ns ($($providers[$ns].registrationState))"
        Invoke-Az @('provider', 'register', '-n', $ns, '--wait') | Out-Null
      }
    }
    $type = @($providers['Microsoft.App'].resourceTypes | Where-Object { $_.resourceType -eq 'sandboxGroups' }) | Select-Object -First 1
    $regions = @($type.locations | ForEach-Object { ($_ -replace '\s', '').ToLower() })
    if ($regions -notcontains $Location.ToLower()) { throw "Azure Container Apps sandbox groups are not offered in $Location for this subscription. Pick another -Location." }
    Write-Host "   sandbox groups (Microsoft.App/sandboxGroups) are offered in $Location"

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

    if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) { throw "Python not found as '$Python': install Python 3.13 or later, or pass -Python <path>." }
    $ver = & $Python -c 'import sys; print("%d.%d" % sys.version_info[:2])'
    if ([version]$ver -lt [version]'3.13') { throw "Python $ver found; the azure-containerapps-sandbox package in tools/ needs 3.13 or later (-Python <path>)." }
    $receipt.python = $ver
    [pscustomobject]@{ Principal = $principal; PrincipalType = $principalType; TenantId = $account.tenantId }
  }

  # 2 ------------------------------------------------------------------------------------------------ tools environment
  Step '2/7 Python environment for the LangGraph agent, the Copilot harness and tools/, and the Copilot runtime' {
    if (-not (Test-Path -LiteralPath $vpy)) {
      Write-Host '   creating it (first run only)'
      & $Python -m venv $venv | ForEach-Object { Write-Host $_ }
      if ($LASTEXITCODE -ne 0) { throw 'python -m venv failed' }
    }
    & $vpy -m pip install --quiet --disable-pip-version-check -r (Join-Path $root 'tools/requirements.txt') | ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) {
      throw 'pip install -r tools/requirements.txt failed. If pip reports "No matching distribution found", your package index lacks azure-containerapps-sandbox 1.0.0b1 or microsoft-copilot-sdk 2.0.1: set PIP_INDEX_URL to https://pypi.org/simple and run again.'
    }
    Write-Host "   $venv"
    # the SDK's own command (python -m copilot download-runtime --in-process); kept when the pinned version is cached
    & $vpy (Join-Path $root 'harness/harness.py') download-runtime --in-process | ForEach-Object { Write-Host "   $_" }
    if ($LASTEXITCODE -ne 0) { throw 'The Copilot runtime could not be downloaded: github.com must be reachable from this machine once (Copilot SDK runtime release).' }
  }

  # 3 ------------------------------------------------------------------------------------------------ resource group
  Step "3/7 resource group $ResourceGroup" {
    if ((Invoke-Az @('group', 'exists', '-n', $ResourceGroup)) -eq 'true') {
      Write-Host "   exists in $((Invoke-Az @('group', 'show', '-n', $ResourceGroup, '-o', 'json') -Json).location): kept; the resources go to $Location"
    } else {
      Invoke-Az @('group', 'create', '-n', $ResourceGroup, '-l', $Location, '--tags', 'app=copilot-harness-sandbox', '-o', 'none') | Out-Null
      Write-Host "   created in $Location"
    }
  }

  # 4 ------------------------------------------------------------------------------------------------ Azure resources
  $base = Step '4/7 Azure resources (infra/main.bicep): Foundry resource and models, sandbox group, your roles' {
    # roles of the template: you on the Foundry resource and on the sandbox group's data plane
    $values = [ordered]@{
      location = $Location; namePrefix = $NamePrefix
      harnessModel = $HarnessModel; harnessModelVersion = $HarnessModelVersion; harnessCapacity = $HarnessCapacity
      agentModel = $AgentModel; agentModelVersion = $AgentModelVersion; agentCapacity = $AgentCapacity
      deployerPrincipalId = $plan.Principal; deployerPrincipalType = $plan.PrincipalType
    }
    $p = [ordered]@{ '$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'; contentVersion = '1.0.0.0'; parameters = [ordered]@{} }
    foreach ($k in $values.Keys) { $p.parameters[$k] = @{ value = $values[$k] } }
    $file = Join-Path $StateDir 'harness-sandbox.parameters.json'
    [IO.File]::WriteAllText($file, ($p | ConvertTo-Json -Depth 8), $utf8)
    $d = Invoke-Az @('deployment', 'group', 'create', '-g', $ResourceGroup, '-n', 'harness-sandbox', '-f', (Join-Path $PSScriptRoot 'main.bicep'),
                    '-p', "@$file", '-o', 'json') -Json
    $o = [ordered]@{}
    foreach ($prop in $d.properties.outputs.PSObject.Properties) { $o[$prop.Name] = $prop.Value.value }
    Write-Host "   Foundry resource $($o.aiName) with $($o.harnessModel) and $($o.agentModel); sandbox group $($o.sandboxGroup)"
    $o
  }

  $outputs = [ordered]@{
    subscriptionId = $receipt.subscriptionId; tenantId = $plan.TenantId; resourceGroup = $ResourceGroup; location = $Location
    aiName = $base.aiName; foundryEndpoint = $base.foundryEndpoint; harnessModel = $base.harnessModel; agentModel = $base.agentModel
    sandboxGroup = $base.sandboxGroup
    allowHosts = @($AllowHost); disk = 'ubuntu'; cpu = $SandboxCpu; memory = $SandboxMemory; autoSuspendSeconds = $AutoSuspendSeconds
    python = $vpy
  }
  [IO.File]::WriteAllText((Join-Path $StateDir 'outputs.json'), ($outputs | ConvertTo-Json -Depth 5), $utf8)

  # 5 ------------------------------------------------------------------------------------------------ sandbox
  Step '5/7 sandbox: create it (nothing is installed in it)' {
    Invoke-Sbx 'create'
  }

  # 6 ------------------------------------------------------------------------------------------------ egress
  Step "6/7 egress policy: default Deny; allowed: $(if ($AllowHost.Count) { $AllowHost -join ', ' } else { 'no host' })" {
    Invoke-Sbx 'lock'
  }

  # 7 ------------------------------------------------------------------------------------------------ first model calls
  Step "7/7 first model calls with your sign-in: the harness here ($($outputs.harnessModel)) with one command in the sandbox, the LangGraph agent ($($outputs.agentModel))" {
    Invoke-Sbx 'hello'
  }

  $sandbox = Get-Content -Raw -LiteralPath (Join-Path $StateDir 'sandbox.json') | ConvertFrom-Json
  $receipt.sandboxGroup = $outputs.sandboxGroup
  $receipt.sandboxId = $sandbox.sandboxId
  $status = 'PASS'

  Write-Host ''
  Write-Host 'The LangGraph agent and the Copilot harness run here; the harness''s commands run in the sandbox with egress locked' -ForegroundColor Green
  Write-Host "  Agent     agent/graph.py on this machine, with $($outputs.agentModel) and your sign-in; conversations in $(Join-Path $StateDir 'langgraph.sqlite')"
  Write-Host "  Harness   harness/harness.py in the agent's process, with $($outputs.harnessModel) and your sign-in; sessions in $(Join-Path $StateDir 'copilot')"
  Write-Host "  Sandbox   $($sandbox.sandboxId) in group $($outputs.sandboxGroup) ($Location): runs the harness's shell commands"
  Write-Host "  Egress    default Deny; allowed: $(if ($AllowHost.Count) { $AllowHost -join ', ' } else { 'no host' })"
  Write-Host "  Check     ./infra/verify.ps1 -ResourceGroup $ResourceGroup"
  Write-Host "  Ask       ./tools/sbx.ps1 -ResourceGroup $ResourceGroup ask `"Convert EUR 5,000 into JPY at the latest ECB reference rate.`""
  Write-Host "  Remove    ./infra/down.ps1 -ResourceGroup $ResourceGroup"
  Write-Host "  The sandbox suspends itself after $AutoSuspendSeconds s without activity; the models bill per token."
} finally {
  $receipt.status = $status
  $receipt.finishedAt = (Get-Date).ToString('o')
  $receipt.minutes = [Math]::Round(((Get-Date) - $started).TotalMinutes, 1)
  $receiptFile = Join-Path $StateDir ('up-{0:yyyyMMdd-HHmmss}.json' -f $started)
  [IO.File]::WriteAllText($receiptFile, ($receipt | ConvertTo-Json -Depth 6), $utf8)
  Write-Host "receipt: $receiptFile ($status)"
  try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
