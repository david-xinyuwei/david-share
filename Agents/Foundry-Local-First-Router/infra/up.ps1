<#
.SYNOPSIS
Sets up the local-first router on this computer, and the cloud model it needs in your Azure subscription.

.DESCRIPTION
Run it again at any time: it updates the same resources and keeps what is already downloaded.
Settings and the receipt go to ~/.foundry-local-first-router (or $env:LOCAL_FIRST_HOME). Nothing secret is written.

.EXAMPLE
./infra/up.ps1 -ResourceGroup rg-local-first -Location swedencentral
Creates a Microsoft Foundry resource with one model deployment, then sets up this computer.

.EXAMPLE
./infra/up.ps1 -CloudEndpoint https://<resource>.openai.azure.com -CloudDeployment <deployment>
Uses a model you already have and creates nothing in Azure.
#>
[CmdletBinding(DefaultParameterSetName = 'Create')]
param(
    [Parameter(ParameterSetName = 'Create')] [string] $ResourceGroup = 'rg-foundry-local-first-router',
    [Parameter(ParameterSetName = 'Create')] [string] $Location = 'swedencentral',
    [Parameter(ParameterSetName = 'Create')] [string] $ModelName = 'gpt-6-sol',
    [Parameter(ParameterSetName = 'Create')] [string] $ModelVersion = '2026-09-22',
    [Parameter(ParameterSetName = 'Create')] [ValidateSet('GlobalStandard', 'DataZoneStandard', 'Standard')] [string] $Sku = 'GlobalStandard',
    [Parameter(ParameterSetName = 'Create')] [int] $Capacity = 50,
    [Parameter(ParameterSetName = 'Existing', Mandatory)] [string] $CloudEndpoint,
    [Parameter(ParameterSetName = 'Existing', Mandatory)] [string] $CloudDeployment,
    [ValidateSet('auto', 'd3.1-nano', 'd3.1-nano-INT4', 'd3-lite')] [string] $Selector = 'auto',
    [string] $OnDeviceModel,
    [string] $Python = 'python'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$home_ = if ($env:LOCAL_FIRST_HOME) { $env:LOCAL_FIRST_HOME } else { Join-Path $HOME '.foundry-local-first-router' }
New-Item -ItemType Directory -Force -Path $home_ | Out-Null
$venvPython = Join-Path $home_ 'venv\Scripts\python.exe'
$receipt = [ordered]@{ status = 'FAIL'; started = (Get-Date).ToString('s'); steps = @() }

function Invoke-Step([string] $Name, [scriptblock] $Work) {
    Write-Host "`n$Name"
    $clock = [Diagnostics.Stopwatch]::StartNew()
    try {
        $result = & $Work
        $script:receipt.steps += [ordered]@{ name = $Name; status = 'PASS'; seconds = [int]$clock.Elapsed.TotalSeconds }
        return $result
    } catch {
        $script:receipt.steps += [ordered]@{ name = $Name; status = 'FAIL'; seconds = [int]$clock.Elapsed.TotalSeconds; error = "$_" }
        throw
    } finally {
        $script:receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $home_ 'up.json') -Encoding UTF8
    }
}

# Native tools write progress to stderr. Judge them by exit code only.
function Invoke-Tool([string] $Stop, [scriptblock] $Command) {
    $ErrorActionPreference = 'Continue'
    & $Command
    if ($LASTEXITCODE -ne 0) { throw $Stop }
}

# Asks Azure CLI a question. Windows PowerShell takes any text on stderr for a failure, so only the exit code counts.
function Read-Az([string[]] $Arguments) {
    $ErrorActionPreference = 'Continue'
    $text = & az @Arguments -o json 2>$null
    if ($LASTEXITCODE -eq 0 -and $text) { return ($text | Out-String | ConvertFrom-Json) }
}

# d3.1-nano needs 5.2 GB of GPU memory and its INT4 version 2.8 GB. The original also starts on a smaller GPU, but there it is five times slower than the INT4 version.
$gpuMB = 0
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) { $gpuMB = [int](& nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | Select-Object -First 1) }
$gpu = $gpuMB -ge 3500
if ($Selector -eq 'auto') { $Selector = if ($gpu -and $gpuMB -lt 7500) { 'd3.1-nano-INT4' } else { 'd3.1-nano' } }

Invoke-Step '1/5 Check this computer and the Azure sign-in' {
    $version = & $Python -c "import sys; print('%d.%02d' % sys.version_info[:2])"
    if ($LASTEXITCODE -ne 0 -or [version]$version -lt [version]'3.11') { throw "Python 3.11 or later is needed; '$Python' is $version. Pass another one with -Python." }
    $freeGB = [math]::Round((Get-PSDrive -Name (Split-Path -Qualifier $home_).TrimEnd(':')).Free / 1GB)
    if ($freeGB -lt 15) { throw "$freeGB GB free on the drive of $home_; 15 GB are needed. Set LOCAL_FIRST_HOME to a folder on another drive." }
    $memoryGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
    if ($Selector -eq 'd3.1-nano-INT4' -and -not $gpu) { throw 'd3.1-nano-INT4 needs an NVIDIA GPU with at least 4 GB. Leave -Selector out, and one that fits is chosen.' }
    if ($memoryGB -lt 24 -and -not $gpu) { Write-Warning "$memoryGB GB of memory. Without a GPU the two on-device models take about 15 GB of it." }
    $script:account = Read-Az @('account', 'show')
    if (-not $script:account) { throw 'Azure CLI is missing or not signed in. Run: az login' }
    Write-Host "   Python $version, $freeGB GB free, $memoryGB GB memory, subscription '$($script:account.name)'"
}

if ($PSCmdlet.ParameterSetName -eq 'Create') {
    $cloud = Invoke-Step "2/5 Create the cloud model (infra/main.bicep) in $ResourceGroup" {
        $quotaName = "OpenAI.$Sku.$ModelName"
        $quota = Read-Az @('cognitiveservices', 'usage', 'list', '--location', $Location) | Where-Object { $_.name.value -eq $quotaName }
        if (-not $quota) { throw "$Location offers no $Sku quota for $ModelName to this subscription. Try another -Location or -ModelName." }
        $free = $quota.limit - $quota.currentValue
        $existing = Read-Az @('cognitiveservices', 'account', 'list', '--resource-group', $ResourceGroup)
        if (-not $existing -and $free -lt $Capacity) { throw "Only $free of $($quota.limit) thousand tokens per minute are free for $ModelName in $Location. Pass a smaller -Capacity or another -Location." }
        $me = (Read-Az @('ad', 'signed-in-user', 'show')).id
        if (-not $me) { throw 'The signed-in account is not a user account, so no person can be given access to the model.' }
        $outputs = az deployment sub create --name 'foundry-local-first-router' --location $Location --template-file (Join-Path $PSScriptRoot 'main.bicep') `
            --parameters resourceGroupName=$ResourceGroup location=$Location userObjectId=$me modelName=$ModelName modelVersion=$ModelVersion skuName=$Sku capacity=$Capacity `
            --query properties.outputs -o json
        if ($LASTEXITCODE -ne 0) { throw 'The deployment failed; the message above names the resource and the reason.' }
        $outputs = $outputs | ConvertFrom-Json
        $script:receipt.resourceGroup = $ResourceGroup
        Write-Host "   $($outputs.endpoint.value), deployment $($outputs.deployment.value)"
        @{ endpoint = $outputs.endpoint.value; deployment = $outputs.deployment.value }
    }
} else {
    $cloud = Invoke-Step '2/5 Use the cloud model you passed' {
        if ($CloudEndpoint -notmatch '^https://[^/]+/?$') { throw "-CloudEndpoint is the resource address only, such as https://<resource>.openai.azure.com" }
        @{ endpoint = $CloudEndpoint.TrimEnd('/'); deployment = $CloudDeployment }
    }
}

Invoke-Step '3/5 Install the Python packages' {
    # Run every time: it also repairs an environment that an interrupted run left half-built.
    Invoke-Tool 'Creating the Python environment failed.' { & $Python -m venv (Join-Path $home_ 'venv') }
    $index = if ($gpu) { 'https://download.pytorch.org/whl/cu132' } else { 'https://download.pytorch.org/whl/cpu' }
    # Only PyTorch itself comes from its own index. What it needs comes with the other packages, from PyPI or the mirror pip is set to:
    # the index would fetch those from files.pythonhosted.org, which some company networks block.
    Invoke-Tool 'Installing PyTorch failed.' { & $venvPython -m pip install --quiet --disable-pip-version-check --no-deps -r (Join-Path $repo 'requirements-torch.txt') --index-url $index }
    Invoke-Tool 'Installing the packages failed.' { & $venvPython -m pip install --quiet --disable-pip-version-check -r (Join-Path $repo 'requirements-torch.txt') -r (Join-Path $repo 'requirements.txt') }
    if ($Selector -eq 'd3.1-nano-INT4') { Invoke-Tool 'Installing the packages for the INT4 selector failed.' { & $venvPython -m pip install --quiet --disable-pip-version-check -r (Join-Path $repo 'requirements-int4.txt') } }
    Write-Host "   $venvPython ($(if ($gpu) { "NVIDIA GPU with $([math]::Round($gpuMB / 1024)) GB" } else { 'CPU only' }))"
}

$settings = [ordered]@{
    cloud_endpoint   = $cloud.endpoint
    cloud_deployment = $cloud.deployment
    selector_path    = Join-Path $home_ $Selector
}
if ($Selector -eq 'd3-lite') {
    # It judges much better when it reads the two places in both orders. This cut-off was chosen for that; see docs/RESULTS.md.
    $settings.selector_both_orders = $true
    $settings.cutoff = 0.59
}
if ($OnDeviceModel) { $settings.on_device_model = $OnDeviceModel }
$configPath = Join-Path $home_ 'config.json'

Invoke-Step '4/5 Download the two on-device models' {
    $settings | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    $env:LOCAL_FIRST_HOME = $home_
    Push-Location -LiteralPath $repo
    try {
        Invoke-Tool "Downloading $Selector failed." { & $venvPython tools/get_selector.py --model $Selector --to $settings.selector_path }
        Invoke-Tool 'Foundry Local could not download or load the model.' {
            & $venvPython -c "from localfirst.config import load_config; from localfirst.engines import OnDeviceModel; m = OnDeviceModel(load_config().on_device_model); print('   ' + m.name + ' is ready'); m.close()"
        }
    } finally { Pop-Location }
}

Invoke-Step '5/5 Write the settings' { Write-Host "   $configPath" }
$receipt.status = 'PASS'
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $home_ 'up.json') -Encoding UTF8
Write-Host "`nREADY. Next: ./infra/verify.ps1"
