#Requires -Version 7.3
<#
.SYNOPSIS
  Deploy the Thermal 3D Modeling Studio as a Microsoft Foundry hosted agent with a web front on Azure Container Apps.

.DESCRIPTION
  The same studio code as infra/up.ps1 deploys on a VM, run in two parts (studio/hosted/README.md):
  a hosted agent in Foundry Agent Service runs every model call and every OpenCascade build, one sandbox per signed-in
  visitor; a small web front on Azure Container Apps serves the page, the sign-in and the saved examples.

  1. Preflight: Azure CLI and Bicep, the signed-in account, a region that offers hosted agents and the models, free model
     quota, Python 3.10 or later (for infra/deploy_agent.py).
  2. Resource group.
  3. infra/hosted.bicep, first pass: a Foundry resource with a project and the model deployments (Microsoft Entra sign-in
     only), a container registry, the web front's managed identity, a Container Apps environment and the roles.
  4. Three images, built in the registry (no local Docker): dependencies, data (three.js files are fetched and the STEP
     solids of the 20 saved examples are built inside the build), code. An image whose inputs did not change is not built again.
  5. The hosted agent: a version with the code image, created by infra/deploy_agent.py.
  6. infra/hosted.bicep, second pass: the agent's own identity gets model access; the web front. Then a check through the
     front's public address: health, sign-in and one model call made by the agent.

  Local state goes to -StateDir (default ~/.thermal-3d-studio/<resource group>), never into the repository: outputs.json,
  a receipt of each run, the build logs, a Python virtual environment and the generated secrets. infra/verify.ps1 and
  infra/down.ps1 read the same directory. Run it again with the same resource group to update the deployment.

.EXAMPLE
  ./infra/up-hosted.ps1 -ResourceGroup rg-thermal-hosted -Location swedencentral
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidatePattern('^[-\w.()]{1,90}$')][string]$ResourceGroup,
  [string]$Location = 'swedencentral',
  [string]$FrontLocation,   # empty: -Location, else the next region below where Container Apps can create an environment
  [string]$Subscription,
  [string]$GptModel = 'gpt-6.3-astra',
  [string]$GptModelVersion = '2026-12-11',
  [ValidateSet('Auto', 'GlobalStandard', 'DataZoneStandard')][string]$GptSku = 'Auto',
  [ValidateRange(1, 10000)][int]$GptCapacity = 100,
  [switch]$SkipImageModel,
  [string]$ImageModel = 'gpt-image-2.5-sunburst',
  [string]$ImageModelVersion = '2026-09-08',
  [ValidateRange(1, 100)][int]$ImageCapacity = 2,
  [ValidatePattern('^[a-z][a-z0-9]{2,11}$')][string]$NamePrefix = 'thermal',
  [ValidatePattern('^[a-z0-9][a-z0-9-]{1,62}$')][string]$AgentName = 'thermal-3d-studio',
  [ValidateSet('1', '2', '4', '8')][string]$AgentCpu = '4',
  [string]$PortalUsername = 'studio',
  [SecureString]$PortalPassword,
  [string]$StateDir
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version 3.0

if (-not $StateDir) { $StateDir = Join-Path (Join-Path $HOME '.thermal-3d-studio') $ResourceGroup }
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
$studio = Join-Path (Split-Path $PSScriptRoot) 'studio'
$utf8 = [Text.UTF8Encoding]::new($false)
$errFile = Join-Path $StateDir 'az-stderr.txt'
$started = Get-Date
$steps = [Collections.Generic.List[object]]::new()
$receipt = [ordered]@{ script = 'infra/up-hosted.ps1'; resourceGroup = $ResourceGroup; location = $Location
                       startedAt = $started.ToString('o'); steps = $steps }
$subArgs = @()
# Regions that offer hosted agents (Microsoft Learn, "Hosted agents in Foundry Agent Service", updated 2026-12-10).
$hostedAgentRegions = @('australiaeast', 'brazilsouth', 'canadacentral', 'canadaeast', 'centralus', 'eastus', 'eastus2', 'francecentral',
  'germanywestcentral', 'italynorth', 'japaneast', 'japanwest', 'koreacentral', 'northcentralus', 'norwayeast', 'polandcentral',
  'southafricanorth', 'southcentralus', 'southindia', 'southeastasia', 'spaincentral', 'swedencentral', 'switzerlandnorth',
  'switzerlandwest', 'uaenorth', 'uksouth', 'ukwest', 'westcentralus', 'westeurope', 'westus', 'westus3')
# Where the web front goes when Container Apps answers ManagedEnvironmentCapacityHeavyUsageError (seen in Sweden Central on
# 13 and 14 December 2026): the front only relays requests, so another region adds network time, not compute.
$frontFallback = @('northeurope', 'westeurope', 'francecentral', 'uksouth', 'eastus2', 'eastasia')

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
  $u = @($Usage | Where-Object { $_.name.value -eq $Name }) | Select-Object -First 1
  if (-not $u) { return 0 }
  return [double]$u.limit - [double]$u.currentValue
}

function New-Secret([int]$Length, [string]$Alphabet = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789') {
  -join (1..$Length | ForEach-Object { $Alphabet[[Security.Cryptography.RandomNumberGenerator]::GetInt32($Alphabet.Length)] })
}

function Save-Secret([string]$Path, [string]$Value) {
  [IO.File]::WriteAllText($Path, $Value, $utf8)
  if (-not $IsWindows) { & chmod 600 $Path }
}

function Find-Python {
  foreach ($candidate in @(@('python3'), @('python'), @('py', '-3'))) {
    if (-not (Get-Command $candidate[0] -ErrorAction SilentlyContinue)) { continue }
    $rest = @($candidate | Select-Object -Skip 1)
    $v = & $candidate[0] @rest -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>$null
    if ($LASTEXITCODE -eq 0 -and "$v" -match '^\d+\.\d+$' -and [version]"$v" -ge [version]'3.10') { return , $candidate }
  }
  return $null
}

# Copies a folder for an image build: no virtual environments, caches, tests, local configuration or job output.
function Copy-Tree([string]$Source, [string]$Destination, [string[]]$SkipDirs, [string[]]$SkipFiles) {
  foreach ($f in Get-ChildItem -LiteralPath $Source -Recurse -File -Force) {
    $rel = [IO.Path]::GetRelativePath($Source, $f.FullName).Replace('\', '/')
    $dirs = @($rel.Split('/') | Select-Object -SkipLast 1)
    if (@($dirs | Where-Object { $_ -in $SkipDirs }).Count) { continue }
    if (@($SkipFiles | Where-Object { $f.Name -like $_ }).Count) { continue }
    $target = Join-Path $Destination $rel
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    Copy-Item -LiteralPath $f.FullName -Destination $target
  }
}

# Shell scripts run in Linux: a Windows checkout may hold them with CRLF line ends.
function Set-LfEndings([string]$Root) {
  foreach ($f in Get-ChildItem -LiteralPath $Root -Recurse -File -Filter '*.sh') {
    [IO.File]::WriteAllText($f.FullName, ([IO.File]::ReadAllText($f.FullName)).Replace("`r`n", "`n"), $utf8)
  }
}

# Image tag = hash of every file of the build context plus the tag of the image it starts from.
function Get-ContextTag([string]$Root, [string]$Prefix, [string]$Parent) {
  $rows = [Collections.Generic.List[string]]::new()
  foreach ($f in Get-ChildItem -LiteralPath $Root -Recurse -File -Force) {
    $rel = [IO.Path]::GetRelativePath($Root, $f.FullName).Replace('\', '/')
    $rows.Add("$rel $((Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash)")
  }
  $sorted = [string[]]$rows.ToArray()
  [Array]::Sort($sorted, [StringComparer]::Ordinal)
  $bytes = $utf8.GetBytes(($sorted -join "`n") + "`nparent=$Parent")
  $hash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant()
  return "$Prefix-$($hash.Substring(0, 12))"
}

function Build-Image([string]$Acr, [string]$Repository, [string]$Context, [string]$Tag, [string[]]$BuildArgs, [int]$TimeoutSeconds) {
  $image = "${Repository}:$Tag"
  if (Invoke-Az @('acr', 'repository', 'show', '--name', $Acr, '--image', $image, '-o', 'json') -AllowFail) {
    Write-Host "   $image already in the registry: not built again"
    return
  }
  $log = Join-Path $StateDir "build-$Repository-$Tag.log"
  $size = Get-ChildItem -LiteralPath $Context -Recurse -File | Measure-Object Length -Sum
  Write-Host ("   building {0} from {1} files, {2:N1} MB (log: {3})" -f $image, $size.Count, ($size.Sum / 1MB), $log)
  $buildArgList = @(foreach ($b in $BuildArgs) { '--build-arg'; $b })
  & az @(@('acr', 'build', '--registry', $Acr, '--image', $image, '--file', (Join-Path $Context 'Dockerfile'), '--timeout', "$TimeoutSeconds") +
         $buildArgList + @($Context) + $subArgs) *> $log
  $code = $LASTEXITCODE
  if ($code -ne 0) {
    Get-Content -LiteralPath $log -Tail 25 | ForEach-Object { Write-Host "   | $_" }
    throw "az acr build $image failed (exit $code); full log: $log"
  }
  Get-Content -LiteralPath $log | Select-String -Pattern 'IMPORT_OK|BUILD_DATA=|saved solids' | ForEach-Object { Write-Host "   $($_.Line.Trim())" }
}

$status = 'FAIL'
$secretParams = Join-Path $StateDir 'parameters-secrets.json'
try {
  # 1 ------------------------------------------------------------------------------------------------ preflight
  $plan = Step '1/6 preflight: Azure CLI, sign-in, region, model quota, Python' {
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) { throw 'Azure CLI not found: https://learn.microsoft.com/cli/azure/install-azure-cli' }
    $receipt.azureCli = (Invoke-Az @('version', '-o', 'json') -Json -NoSubscription).'azure-cli'
    & az bicep version *> $null
    if ($LASTEXITCODE -ne 0) { Invoke-Az @('bicep', 'install') -NoSubscription | Out-Null }
    $script:subArgs = $(if ($Subscription) { @('--subscription', $Subscription) } else { @() })
    $account = Invoke-Az @('account', 'show', '-o', 'json') -Json -AllowFail
    if (-not $account) { throw 'Not signed in to Azure: run az login (and az account set --subscription <id>) first.' }
    $receipt.subscriptionId = $account.id
    Write-Host "   subscription $($account.name) ($($account.id))"
    if ($Location -notin $hostedAgentRegions) {
      throw "Hosted agents are not offered in $Location. Pick -Location from: $($hostedAgentRegions -join ', ') (https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents#region-availability)"
    }
    foreach ($p in 'Microsoft.CognitiveServices', 'Microsoft.ContainerRegistry', 'Microsoft.App', 'Microsoft.ManagedIdentity') {
      if ((Invoke-Az @('provider', 'show', '-n', $p, '--query', 'registrationState', '-o', 'tsv')) -ne 'Registered') {
        Write-Host "   registering resource provider $p (a minute or two)"
        Invoke-Az @('provider', 'register', '-n', $p, '--wait') | Out-Null
      }
    }

    $existingAi = @(Invoke-Az @('cognitiveservices', 'account', 'list', '-g', $ResourceGroup, '-o', 'json') -Json -AllowFail |
                    Where-Object { $_ -and $_.kind -eq 'AIServices' }) | Select-Object -First 1
    $existingDeployments = @()
    if ($existingAi) {
      $existingDeployments = @(Invoke-Az @('cognitiveservices', 'account', 'deployment', 'list', '-g', $ResourceGroup, '-n', $existingAi.name, '-o', 'json') -Json)
    }
    $wanted = @(@{ name = $GptModel; version = $GptModelVersion })
    if (-not $SkipImageModel) { $wanted += @{ name = $ImageModel; version = $ImageModelVersion } }
    $catalog = @(Invoke-Az @('cognitiveservices', 'model', 'list', '-l', $Location, '-o', 'json') -Json | Where-Object { $_ -and $_.kind -eq 'AIServices' })
    foreach ($w in $wanted) {
      if (-not ($catalog | Where-Object { $_.model.name -eq $w.name -and $_.model.version -eq $w.version })) {
        throw "Model $($w.name) version $($w.version) is not offered in $Location. Pick another -Location$(if ($w.name -ne $GptModel) { ', -ImageModel/-ImageModelVersion or -SkipImageModel' } else { ' or -GptModel/-GptModelVersion' })."
      }
    }
    Write-Host "   models offered in ${Location}: $(($wanted | ForEach-Object { "$($_.name) $($_.version)" }) -join ', ')"
    $usage = $null
    $gpt = @($existingDeployments | Where-Object { $_ -and $_.name -eq $GptModel }) | Select-Object -First 1
    if ($gpt) {
      $sku = $gpt.sku.name
      Write-Host "   $GptModel already deployed ($sku, $($gpt.sku.capacity)K tokens/min): kept"
    } else {
      $usage = Invoke-Az @('cognitiveservices', 'usage', 'list', '-l', $Location, '-o', 'json') -Json
      $candidates = if ($GptSku -eq 'Auto') { @('GlobalStandard', 'DataZoneStandard') } else { @($GptSku) }
      $sku = $null
      foreach ($c in $candidates) {
        $free = Get-FreeQuota $usage "OpenAI.$c.$GptModel"
        Write-Host "   $GptModel $c in ${Location}: $free K tokens/min free, $GptCapacity needed"
        if ($free -ge $GptCapacity) { $sku = $c; break }
      }
      if (-not $sku) { throw "No free $GptModel quota for $GptCapacity K tokens/min in $Location ($($candidates -join ', ')). Lower -GptCapacity, pick another -Location or -GptModel, or request quota." }
    }
    if (-not $SkipImageModel -and -not ($existingDeployments | Where-Object { $_ -and $_.name -eq $ImageModel })) {
      if (-not $usage) { $usage = Invoke-Az @('cognitiveservices', 'usage', 'list', '-l', $Location, '-o', 'json') -Json }
      $free = Get-FreeQuota $usage "OpenAI.GlobalStandard.$ImageModel"
      Write-Host "   $ImageModel GlobalStandard in ${Location}: $free free, $ImageCapacity needed"
      if ($free -lt $ImageCapacity) { throw "No free $ImageModel quota in $Location. Use -SkipImageModel (renders and concept images off) or a lower -ImageCapacity." }
    }
    $python = Find-Python
    if (-not $python) { throw 'Python 3.10 or later not found (python3, python or py -3): it runs infra/deploy_agent.py. https://www.python.org/downloads/' }
    Write-Host "   Python: $($python -join ' ')"
    $token = Invoke-Az @('account', 'get-access-token', '--resource', 'https://management.azure.com/', '--query', 'accessToken', '-o', 'tsv')
    $part = $token.Split('.')[1].Replace('-', '+').Replace('_', '/')
    $claims = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($part + ('=' * ((4 - $part.Length % 4) % 4)))) | ConvertFrom-Json
    $principalType = $(if ($claims.PSObject.Properties['idtyp'] -and $claims.idtyp -eq 'app') { 'ServicePrincipal' } else { 'User' })
    [pscustomobject]@{ Sku = $sku; Python = $python; PrincipalId = $claims.oid; PrincipalType = $principalType }
  }
  $receipt.gptSku = $plan.Sku

  # 2 ------------------------------------------------------------------------------------------------ resource group
  Step "2/6 resource group $ResourceGroup" {
    if ((Invoke-Az @('group', 'exists', '-n', $ResourceGroup)) -eq 'true') {
      Write-Host "   exists in $((Invoke-Az @('group', 'show', '-n', $ResourceGroup, '-o', 'json') -Json).location): kept; the resources go to $Location"
    } else {
      Invoke-Az @('group', 'create', '-n', $ResourceGroup, '-l', $Location, '--tags', 'app=thermal-3d-studio', 'edition=hosted-agent', '-o', 'none') | Out-Null
      Write-Host "   created in $Location"
    }
  }

  # Bicep parameters shared by both passes; the secrets of the second pass go to a separate file that is deleted after use.
  $parameters = [ordered]@{
    location              = @{ value = $Location }
    frontLocation         = @{ value = $(if ($FrontLocation) { $FrontLocation } else { '' }) }
    namePrefix            = @{ value = $NamePrefix }
    gptModel              = @{ value = $GptModel }
    gptModelVersion       = @{ value = $GptModelVersion }
    gptSku                = @{ value = $plan.Sku }
    gptCapacity           = @{ value = $GptCapacity }
    deployImageModel      = @{ value = -not $SkipImageModel.IsPresent }
    imageModelName        = @{ value = $ImageModel }
    imageModelVersion     = @{ value = $ImageModelVersion }
    imageCapacity         = @{ value = $ImageCapacity }
    deployerPrincipalId   = @{ value = $plan.PrincipalId }
    deployerPrincipalType = @{ value = $plan.PrincipalType }
    portalUsername        = @{ value = $PortalUsername }
  }
  function Invoke-Template([hashtable]$Extra, [string]$Secrets) {
    $p = [ordered]@{ '$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'; contentVersion = '1.0.0.0'
                     parameters = [ordered]@{} }
    foreach ($k in $parameters.Keys) { $p.parameters[$k] = $parameters[$k] }
    foreach ($k in $Extra.Keys) { $p.parameters[$k] = @{ value = $Extra[$k] } }
    $file = Join-Path $StateDir 'parameters-hosted.json'
    [IO.File]::WriteAllText($file, ($p | ConvertTo-Json -Depth 8), $utf8)
    $cmd = @('deployment', 'group', 'create', '-g', $ResourceGroup, '-n', 'thermal-3d-studio-hosted', '-f', (Join-Path $PSScriptRoot 'hosted.bicep'),
             '-p', "@$file")
    if ($Secrets) { $cmd += @('-p', "@$Secrets") }
    $o = Invoke-Az ($cmd + @('--query', 'properties.outputs', '-o', 'json')) -Json
    $values = [ordered]@{}
    foreach ($q in $o.PSObject.Properties) { $values[$q.Name] = $q.Value.value }
    return $values
  }

  # 3 ------------------------------------------------------------------------------------------------ Azure resources
  $base = Step '3/6 Azure resources (infra/hosted.bicep, first pass): Foundry resource, project and models, registry, identity, environment, roles' {
    $pinned = Join-Path $StateDir 'front-region.txt'
    $regions = @(if ($FrontLocation) { $FrontLocation }
                 elseif (Test-Path -LiteralPath $pinned) { (Get-Content -Raw -LiteralPath $pinned).Trim() }
                 else {
                   # An interrupted run leaves no front-region.txt: take the environment it made, and leave out a region that refused
                   # one (a second deployment onto the refused environment waited for 17 minutes, 26 December 2026).
                   $url = "https://management.azure.com/subscriptions/$($receipt.subscriptionId)/resourceGroups/$ResourceGroup/providers/Microsoft.App/managedEnvironments?api-version=2024-03-01"
                   $made = @((Invoke-Az @('rest', '--method', 'get', '--url', $url, '-o', 'json') -Json -NoSubscription).value | Where-Object { $_ } |
                             ForEach-Object { [pscustomobject]@{ region = $_.name -replace '^.*-env-', ''; ready = $_.properties.provisioningState -eq 'Succeeded' } })
                   $ready = @($made | Where-Object { $_.ready } | ForEach-Object { $_.region })
                   $refused = @($made | Where-Object { -not $_.ready } | ForEach-Object { $_.region })
                   if ($ready.Count) { $ready[0] } else { @($Location) + $frontFallback | Select-Object -Unique | Where-Object { $_ -notin $refused } }
                 })
    if (-not $regions.Count) { throw 'ManagedEnvironmentCapacityHeavyUsageError in every region of the list on an earlier run. Pass -FrontLocation with another region.' }
    $v = $null
    foreach ($r in $regions) {
      $parameters.frontLocation = @{ value = $r }
      try {
        $v = Invoke-Template @{ deployFront = $false } ''
        [IO.File]::WriteAllText($pinned, $r, $utf8)
        break
      } catch {
        if ("$($_.Exception.Message)" -notmatch 'ManagedEnvironmentCapacityHeavyUsageError' -or $r -eq $regions[-1]) { throw }
        Write-Host "   Container Apps cannot create a new environment in $r now (high demand); the web front goes to the next region"
      }
    }
    Write-Host "   $($v.aiName): $($v.gpt6Deployment) ($($plan.Sku))$(if ($v.imageDeployment) { ', ' + $v.imageDeployment }); project $($v.projectEndpoint); registry $($v.acrLoginServer); web front region $($v.frontLocation)"
    $v
  }

  # 4 ------------------------------------------------------------------------------------------------ images
  $image = Step '4/6 images, built in the registry: dependencies, data (three.js and the saved solids are built here: the longest part the first time), code' {
    $work = Join-Path $StateDir 'build'
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    $ctxBase, $ctxData, $ctxCode = (Join-Path $work 'base'), (Join-Path $work 'data'), (Join-Path $work 'code')
    New-Item -ItemType Directory -Force -Path $ctxBase, $ctxData, $ctxCode | Out-Null

    Copy-Item -LiteralPath (Join-Path $studio 'requirements.txt'), (Join-Path $studio 'deploy/constraints.txt'),
                           (Join-Path $studio 'hosted/requirements-hosted.txt') -Destination $ctxBase
    Copy-Item -LiteralPath (Join-Path $studio 'hosted/Dockerfile.base') -Destination (Join-Path $ctxBase 'Dockerfile')
    # Data: what the page serves, and what hosted/build_data.sh needs to fetch three.js and build the solids. Folders a
    # local run already filled (static/vendor, cad_cache, cad_cache_en, render_cache) are used as they are.
    foreach ($d in 'static', 'cache', 'cad_saved', 'cad_saved_en', 'cad_examples', 'cad_examples_en', 'cad_cache', 'cad_cache_en', 'render_cache') {
      if (Test-Path -LiteralPath (Join-Path $studio $d)) { Copy-Tree (Join-Path $studio $d) (Join-Path $ctxData $d) @('__pycache__') @('*.pyc', '*.js.gz') }
    }
    New-Item -ItemType Directory -Force -Path (Join-Path $ctxData 'tools'), (Join-Path $ctxData 'hosted') | Out-Null
    Copy-Item -LiteralPath (Join-Path $studio 'pregen_cad.py'), (Join-Path $studio 'cad_runner.py'), (Join-Path $studio 'scenarios.py') -Destination $ctxData
    Copy-Item -LiteralPath (Join-Path (Split-Path $studio) 'tools/vendor_three.py') -Destination (Join-Path $ctxData 'tools')
    Copy-Item -LiteralPath (Join-Path $studio 'hosted/build_data.sh') -Destination (Join-Path $ctxData 'hosted')
    Copy-Item -LiteralPath (Join-Path $studio 'hosted/Dockerfile.data') -Destination (Join-Path $ctxData 'Dockerfile')
    Get-ChildItem -LiteralPath $studio -Filter '*.py' -File | Copy-Item -Destination $ctxCode
    foreach ($d in 'cad_examples', 'cad_examples_en', 'assets', 'hosted') {
      Copy-Tree (Join-Path $studio $d) (Join-Path $ctxCode $d) @('__pycache__') @('*.pyc')
    }
    Copy-Item -LiteralPath (Join-Path $studio 'hosted/Dockerfile') -Destination (Join-Path $ctxCode 'Dockerfile')
    foreach ($c in $ctxBase, $ctxData, $ctxCode) { Set-LfEndings $c }

    $acr, $server = $base.acrName, $base.acrLoginServer
    $tagBase = Get-ContextTag $ctxBase 'b' ''
    Build-Image $acr 'thermal3d-base' $ctxBase $tagBase @() 3600
    $tagData = Get-ContextTag $ctxData 'd' $tagBase
    Build-Image $acr 'thermal3d-data' $ctxData $tagData @("BASE=$server/thermal3d-base:$tagBase") 5400
    $tagCode = Get-ContextTag $ctxCode 'c' $tagData
    Build-Image $acr 'thermal3d-studio' $ctxCode $tagCode @("DATA=$server/thermal3d-data:$tagData") 3600
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
    "$server/thermal3d-studio:$tagCode"
  }
  $receipt.image = $image

  # 5 ------------------------------------------------------------------------------------------------ hosted agent
  $agent = Step "5/6 hosted agent $AgentName (infra/deploy_agent.py)" {
    $venv = Join-Path $StateDir 'venv'
    $venvPy = $(if ($IsWindows) { Join-Path $venv 'Scripts/python.exe' } else { Join-Path $venv 'bin/python' })
    if (-not (Test-Path -LiteralPath $venvPy)) {
      $rest = @($plan.Python | Select-Object -Skip 1)
      & $plan.Python[0] @rest -m venv $venv | Out-Host
      if ($LASTEXITCODE -ne 0) { throw "python -m venv $venv failed" }
    }
    & $venvPy -m pip install --quiet --disable-pip-version-check -r (Join-Path $PSScriptRoot 'requirements-deploy.txt') *> (Join-Path $StateDir 'pip.log')
    if ($LASTEXITCODE -ne 0) { throw "pip install failed; log: $(Join-Path $StateDir 'pip.log')" }
    $envVars = @('PYTHONNOUSERSITE=1', 'STUDIO_HOSTED=1', "AOAI_ENDPOINT=$($base.aiEndpoint)", "AOAI_DEPLOYMENT=$($base.gpt6Deployment)",
                 'AOAI_REASONING_EFFORT=low', 'RESPONSES_REASONING_EFFORT=low')
    if ($base.imageDeployment) { $envVars += "AOAI_IMAGE_DEPLOYMENT=$($base.imageDeployment)" }
    $out = Join-Path $StateDir 'agent.json'
    $env:PYTHONUTF8 = '1'
    # Its progress lines go to the screen; the step's result is only the object read from agent.json below.
    & $venvPy (Join-Path $PSScriptRoot 'deploy_agent.py') --endpoint $base.projectEndpoint --agent $AgentName --image $image `
      --cpu $AgentCpu --memory "$([int]$AgentCpu * 2)Gi" --out $out --env @envVars | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "infra/deploy_agent.py failed (exit $LASTEXITCODE)" }
    $a = Get-Content -Raw -LiteralPath $out | ConvertFrom-Json
    Write-Host "   version $($a.version) $($a.status)$(if (-not $a.created) { ' (unchanged)' })"
    $a
  }
  $receipt.agentVersion = $agent.version

  # 6 ------------------------------------------------------------------------------------------------ web front and check
  $front = Step '6/6 web front (infra/hosted.bicep, second pass) and a check through its public address' {
    $pwFile = Join-Path $StateDir 'portal-password.txt'
    if ($PortalPassword) {
      $password = ConvertFrom-SecureString -SecureString $PortalPassword -AsPlainText
      if ($password -notmatch '^[A-Za-z0-9._~@%+=,-]{12,128}$') { throw 'The password needs 12-128 characters from A-Z a-z 0-9 . _ ~ @ % + = , -' }
      Save-Secret $pwFile $password
    } elseif (Test-Path -LiteralPath $pwFile) {
      $password = (Get-Content -Raw -LiteralPath $pwFile).Trim()
    } else {
      $password = New-Secret 20
      Save-Secret $pwFile $password
    }
    $secretFile = Join-Path $StateDir 'session-secret.txt'
    if (-not (Test-Path -LiteralPath $secretFile)) { Save-Secret $secretFile (New-Secret 64 '0123456789abcdef') }
    $secrets = @{ '$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'; contentVersion = '1.0.0.0'
                  parameters = @{ portalPassword = @{ value = $password }; sessionSecret = @{ value = (Get-Content -Raw -LiteralPath $secretFile).Trim() } } }
    Save-Secret $secretParams ($secrets | ConvertTo-Json -Depth 5)
    try {
      $v = Invoke-Template @{ deployFront = $true; agentPrincipalId = $agent.instancePrincipalId; frontImage = $image; agentEndpoint = $agent.endpoint } $secretParams
    } finally {
      Remove-Item -LiteralPath $secretParams -Force -ErrorAction SilentlyContinue
    }
    $url = "https://$($v.fqdn)"
    Write-Host "   $($v.frontApp) at $url ($($v.frontLocation))"

    $health = $null
    for ($i = 1; $i -le 60 -and -not $health; $i++) {
      try { $health = Invoke-RestMethod -Uri "$url/healthz" -TimeoutSec 15 } catch { Start-Sleep -Seconds 5 }
    }
    if (-not $health -or -not $health.ok) { throw "$url/healthz did not answer ok within 5 minutes" }
    Write-Host "   healthz: $($health | ConvertTo-Json -Compress)"
    # The agent's model role takes a few minutes to apply; the first call also starts the visitor's agent session.
    $body = @{ username = $PortalUsername; password = $password } | ConvertTo-Json
    $null = Invoke-RestMethod -Uri "$url/api/login" -Method Post -ContentType 'application/json' -Body $body -SessionVariable s -TimeoutSec 30
    $answer, $last = $null, ''
    for ($i = 1; $i -le 30 -and -not $answer; $i++) {
      try {
        $r = Invoke-RestMethod -Uri "$url/api/connection/test?lang=en" -Method Post -WebSession $s -TimeoutSec 120
        if ($r.ok) { $answer = $r } else { $last = "$($r | ConvertTo-Json -Compress -Depth 4)" }
      } catch { $last = $_.Exception.Message }
      if (-not $answer) { Start-Sleep -Seconds 20 }
    }
    if (-not $answer) { throw "the agent's model call did not succeed within 10 minutes: $last" }
    Write-Host "   model call through the agent: $($answer | ConvertTo-Json -Compress -Depth 4)"
    $v
  }

  $outputs = [ordered]@{ edition = 'hosted-agent' }
  foreach ($k in $base.Keys) { $outputs[$k] = $base[$k] }
  $outputs.frontApp = $front.frontApp
  $outputs.fqdn = $front.fqdn
  $outputs.url = "https://$($front.fqdn)/"
  $outputs.image = $image
  $outputs.agentName = $AgentName
  $outputs.agentVersion = $agent.version
  $outputs.agentEndpoint = $agent.endpoint
  $outputs.resourceGroup = $ResourceGroup
  $outputs.subscriptionId = $receipt.subscriptionId
  $outputs.portalUsername = $PortalUsername
  $outputs.passwordFile = Join-Path $StateDir 'portal-password.txt'
  [IO.File]::WriteAllText((Join-Path $StateDir 'outputs.json'), ($outputs | ConvertTo-Json -Depth 5), $utf8)
  $status = 'PASS'

  Write-Host ''
  Write-Host 'Thermal 3D Modeling Studio is running as a Microsoft Foundry hosted agent' -ForegroundColor Green
  Write-Host "  Open      $($outputs.url)"
  Write-Host "  Sign in   user $PortalUsername; password in $($outputs.passwordFile)"
  Write-Host "  Check     ./infra/verify.ps1 -ResourceGroup $ResourceGroup"
  Write-Host "  Remove    ./infra/down.ps1 -ResourceGroup $ResourceGroup"
  Write-Host '  The web front bills while it runs; each visitor''s agent session bills while its compute runs (it stops after'
  Write-Host '  30 minutes without a request); the models bill per token.'
} finally {
  Remove-Item -LiteralPath $secretParams -Force -ErrorAction SilentlyContinue
  $receipt.status = $status
  $receipt.finishedAt = (Get-Date).ToString('o')
  $receipt.minutes = [Math]::Round(((Get-Date) - $started).TotalMinutes, 1)
  $receiptFile = Join-Path $StateDir ('up-hosted-{0:yyyyMMdd-HHmmss}.json' -f $started)
  [IO.File]::WriteAllText($receiptFile, ($receipt | ConvertTo-Json -Depth 6), $utf8)
  Write-Host "receipt: $receiptFile ($status)"
}
