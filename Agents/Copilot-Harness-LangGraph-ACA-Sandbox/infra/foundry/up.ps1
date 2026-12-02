#Requires -Version 7.3
<#
.SYNOPSIS
  The Foundry-hosted variant: let Microsoft Foundry host the Microsoft Copilot harness. Create a Foundry resource with a
  project and the two models, create the harness agent in the project, and set up the LangGraph agent on this machine,
  which calls it.

.DESCRIPTION
  1. Preflight: Azure CLI and Bicep, the signed-in account, the resource provider, the region on Microsoft's list of
     regions that offer the Microsoft Copilot harness, both models offered there and free quota for them, Python 3.10
     or later.
  2. Python environment for the LangGraph agent and tools/foundry.py in the state folder (before anything is created).
  3. Resource group.
  4. infra/foundry/main.bicep: Foundry resource with a project and the two model deployments, and your role on it.
  5. The harness agent: a prompt agent on the Microsoft Copilot harness with no tool of its own, built-in web and
     subagents off (tools/foundry.py create). Run again with an unchanged definition, Foundry keeps the version.
  6. First calls: one response of the harness agent and one model call of the LangGraph agent, both with your sign-in.

  Local state goes to -StateDir (default ~/.copilot-harness-foundry/<resource group>), never into the repository:
  outputs.json, agent.json, a receipt of each run, the LangGraph agent's conversations (langgraph.sqlite) and the
  Python environment. There is no sandbox to create or to lock: Foundry runs the harness's sandbox, one per conversation.

.EXAMPLE
  ./infra/foundry/up.ps1 -ResourceGroup rg-harness-foundry -Location swedencentral
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidatePattern('^[-\w.()]{1,90}$')][string]$ResourceGroup,
  [string]$Location = 'swedencentral',
  [string]$Subscription,
  [ValidatePattern('^[a-z][a-z0-9]{2,9}$')][string]$NamePrefix = 'harnessfdy',
  [ValidatePattern('^[a-z][a-z0-9-]{1,62}$')][string]$ProjectName = 'harness',
  [ValidatePattern('^[a-z][a-z0-9-]{1,62}$')][string]$HarnessAgent = 'copilot-harness',
  [string]$HarnessModel = 'gpt-5.5',
  [string]$HarnessModelVersion = '2026-04-24',
  [ValidateRange(1, 10000)][int]$HarnessCapacity = 200,
  [string]$AgentModel = 'gpt-4.1-mini',
  [string]$AgentModelVersion = '2025-04-14',
  [ValidateRange(1, 10000)][int]$AgentCapacity = 20,
  [string]$Python = $(if ($IsWindows) { 'python' } else { 'python3' }),
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version 3.0

# Regions that offer the Microsoft Copilot harness (preview): "Quotas and limits for Microsoft Foundry Agent Service",
# https://learn.microsoft.com/azure/foundry/agents/concepts/limits-quotas-regions#microsoft-copilot-harness-preview, read 2026-12-01.
$harnessRegions = @('australiaeast', 'brazilsouth', 'canadacentral', 'canadaeast', 'centralus', 'eastus', 'francecentral', 'germanywestcentral',
                    'italynorth', 'japaneast', 'koreacentral', 'northcentralus', 'norwayeast', 'polandcentral', 'southeastasia', 'southindia',
                    'spaincentral', 'swedencentral', 'uksouth', 'westeurope', 'westus', 'westus3')

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.copilot-harness-foundry') $ResourceGroup }
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
$utf8 = [Text.UTF8Encoding]::new($false)
$consoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = $utf8 } catch { }  # tools/foundry.py prints UTF-8
$errFile = Join-Path $StateDir 'az-stderr.txt'
$venv = Join-Path $StateDir 'venv'
$vpy = Join-Path $venv $(if ($IsWindows) { 'Scripts/python.exe' } else { 'bin/python' })
$started = Get-Date
$steps = [Collections.Generic.List[object]]::new()
$receipt = [ordered]@{ script = 'infra/foundry/up.ps1'; resourceGroup = $ResourceGroup; location = $Location; startedAt = $started.ToString('o'); steps = $steps }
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

function Invoke-Foundry([string]$Command) {
  & $vpy (Join-Path $root 'tools/foundry.py') $Command --state $StateDir | ForEach-Object { Write-Host $_ }
  if ($LASTEXITCODE -ne 0) { throw "tools/foundry.py $Command failed (exit $LASTEXITCODE)" }
}

$status = 'FAIL'
try {
  # 1 ------------------------------------------------------------------------------------------------ preflight
  $plan = Step '1/6 preflight: Azure CLI, sign-in, provider, harness region, models and quota, Python' {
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

    $provider = Invoke-Az @('provider', 'show', '-n', 'Microsoft.CognitiveServices', '-o', 'json') -Json
    if ($provider.registrationState -ne 'Registered') {
      Write-Host "   registering Microsoft.CognitiveServices ($($provider.registrationState))"
      Invoke-Az @('provider', 'register', '-n', 'Microsoft.CognitiveServices', '--wait') | Out-Null
    }
    if ($harnessRegions -notcontains $Location.ToLower()) {
      throw "The Microsoft Copilot harness is not offered in $Location (Microsoft's list: $($harnessRegions -join ', ')). Pick another -Location."
    }
    Write-Host "   the Microsoft Copilot harness is offered in $Location"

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

    if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) { throw "Python not found as '$Python': install Python 3.10 or later, or pass -Python <path>." }
    $ver = & $Python -c 'import sys; print("%d.%d" % sys.version_info[:2])'
    if ([version]$ver -lt [version]'3.10') { throw "Python $ver found; LangGraph needs 3.10 or later (-Python <path>)." }
    $receipt.python = $ver
    [pscustomobject]@{ Principal = $principal; PrincipalType = $principalType; TenantId = $account.tenantId }
  }

  # 2 ------------------------------------------------------------------------------------------------ tools environment
  Step '2/6 Python environment for the LangGraph agent and tools/foundry.py' {
    if (-not (Test-Path -LiteralPath $vpy)) {
      Write-Host '   creating it (first run only)'
      & $Python -m venv $venv | ForEach-Object { Write-Host $_ }
      if ($LASTEXITCODE -ne 0) { throw 'python -m venv failed' }
    }
    & $vpy -m pip install --quiet --disable-pip-version-check -r (Join-Path $root 'tools/requirements-foundry.txt') | ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) { throw 'pip install -r tools/requirements-foundry.txt failed. If pip reports "No matching distribution found", set PIP_INDEX_URL to https://pypi.org/simple and run again.' }
    Write-Host "   $venv"
  }

  # 3 ------------------------------------------------------------------------------------------------ resource group
  Step "3/6 resource group $ResourceGroup" {
    if ((Invoke-Az @('group', 'exists', '-n', $ResourceGroup)) -eq 'true') {
      Write-Host "   exists in $((Invoke-Az @('group', 'show', '-n', $ResourceGroup, '-o', 'json') -Json).location): kept; the resources go to $Location"
    } else {
      Invoke-Az @('group', 'create', '-n', $ResourceGroup, '-l', $Location, '--tags', 'app=copilot-harness-foundry', '-o', 'none') | Out-Null
      Write-Host "   created in $Location"
    }
  }

  # 4 ------------------------------------------------------------------------------------------------ Azure resources
  $base = Step '4/6 Azure resources (infra/foundry/main.bicep): Foundry resource with a project and the two models, your role' {
    $values = [ordered]@{
      location = $Location; namePrefix = $NamePrefix; projectName = $ProjectName
      harnessModel = $HarnessModel; harnessModelVersion = $HarnessModelVersion; harnessCapacity = $HarnessCapacity
      agentModel = $AgentModel; agentModelVersion = $AgentModelVersion; agentCapacity = $AgentCapacity
      deployerPrincipalId = $plan.Principal; deployerPrincipalType = $plan.PrincipalType
    }
    $p = [ordered]@{ '$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'; contentVersion = '1.0.0.0'; parameters = [ordered]@{} }
    foreach ($k in $values.Keys) { $p.parameters[$k] = @{ value = $values[$k] } }
    $file = Join-Path $StateDir 'harness-foundry.parameters.json'
    [IO.File]::WriteAllText($file, ($p | ConvertTo-Json -Depth 8), $utf8)
    $d = Invoke-Az @('deployment', 'group', 'create', '-g', $ResourceGroup, '-n', 'harness-foundry', '-f', (Join-Path $PSScriptRoot 'main.bicep'),
                    '-p', "@$file", '-o', 'json') -Json
    $o = [ordered]@{}
    foreach ($prop in $d.properties.outputs.PSObject.Properties) { $o[$prop.Name] = $prop.Value.value }
    Write-Host "   Foundry resource $($o.aiName) with project $($o.projectName), $($o.harnessModel) and $($o.agentModel)"
    $o
  }

  $outputs = [ordered]@{
    subscriptionId = $receipt.subscriptionId; tenantId = $plan.TenantId; resourceGroup = $ResourceGroup; location = $Location
    aiName = $base.aiName; foundryEndpoint = $base.foundryEndpoint; projectName = $base.projectName; projectEndpoint = $base.projectEndpoint
    harnessModel = $base.harnessModel; agentModel = $base.agentModel; harnessAgent = $HarnessAgent; python = $vpy
  }
  [IO.File]::WriteAllText((Join-Path $StateDir 'outputs.json'), ($outputs | ConvertTo-Json -Depth 5), $utf8)

  # 5 ------------------------------------------------------------------------------------------------ harness agent
  Step "5/6 harness agent $HarnessAgent in project $($outputs.projectName): Microsoft Copilot harness, $($outputs.harnessModel), no tool of its own, web and subagents off" {
    Invoke-Foundry 'create'
  }

  # 6 ------------------------------------------------------------------------------------------------ first calls
  Step "6/6 first calls: the harness agent ($($outputs.harnessModel)) and the LangGraph agent here ($($outputs.agentModel))" {
    Invoke-Foundry 'hello'
  }

  $agent = Get-Content -Raw -LiteralPath (Join-Path $StateDir 'agent.json') | ConvertFrom-Json
  $receipt.harnessAgent = $HarnessAgent
  $receipt.harnessAgentVersion = $agent.version
  $status = 'PASS'

  Write-Host ''
  Write-Host 'Foundry hosts the harness; the LangGraph agent runs here and calls it' -ForegroundColor Green
  Write-Host "  Agent     agent/graph.py on this machine, with $($outputs.agentModel) and your sign-in; conversations in $(Join-Path $StateDir 'langgraph.sqlite')"
  Write-Host "  Harness   agent $HarnessAgent version $($agent.version) in project $($outputs.projectName) of $($outputs.aiName) ($Location), with $($outputs.harnessModel)"
  Write-Host "  Check     ./infra/foundry/verify.ps1 -ResourceGroup $ResourceGroup"
  Write-Host "  Ask       ./tools/foundry.ps1 -ResourceGroup $ResourceGroup ask `"Convert EUR 5,000 into JPY at the latest ECB reference rate.`""
  Write-Host "  Remove    ./infra/foundry/down.ps1 -ResourceGroup $ResourceGroup"
  Write-Host '  Foundry bills the harness by the vCPU-hours and GiB-hours of its sandbox, the models per token.'
} finally {
  $receipt.status = $status
  $receipt.finishedAt = (Get-Date).ToString('o')
  $receipt.minutes = [Math]::Round(((Get-Date) - $started).TotalMinutes, 1)
  $receiptFile = Join-Path $StateDir ('up-{0:yyyyMMdd-HHmmss}.json' -f $started)
  [IO.File]::WriteAllText($receiptFile, ($receipt | ConvertTo-Json -Depth 6), $utf8)
  Write-Host "receipt: $receiptFile ($status)"
  try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
