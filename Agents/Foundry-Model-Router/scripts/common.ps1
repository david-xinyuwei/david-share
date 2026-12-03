# Shared settings of the test scripts. Dot-source it: . "$PSScriptRoot\common.ps1"
# Calls follow the model router pages of Microsoft Learn; lab 28 of Azure/aigateway (commit feac191) supplies the prompts.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
function Need([string]$name) { $v = [Environment]::GetEnvironmentVariable($name); if (-not $v) { throw "Set the environment variable $name (README, step 2)" }; $v }
$RUN      = if ($env:ROUTER_OUT) { $env:ROUTER_OUT } else { Join-Path (Split-Path -Parent $PSScriptRoot) 'out' }
$LABS     = Need 'ROUTER_LABS'
$RG       = Need 'ROUTER_RESOURCE_GROUP'
$LOCATION = if ($env:ROUTER_LOCATION) { $env:ROUTER_LOCATION } else { 'swedencentral' }
$FOUNDRY_RG      = $RG
$FOUNDRY_ACCOUNT = Need 'ROUTER_FOUNDRY_ACCOUNT'
$MINI     = 'gpt-5.4-mini'
$MINI_VERSION = '2026-03-17'
$SOL      = 'gpt-6-sol'
$SOL_VERSION  = '2026-09-22'
[IO.Directory]::CreateDirectory((Join-Path $RUN 'console')) | Out-Null
[IO.Directory]::CreateDirectory((Join-Path $RUN 'raw')) | Out-Null
$TMP = Join-Path $RUN 'tmp'
[IO.Directory]::CreateDirectory($TMP) | Out-Null

# Print the command as typed, so the console log reads like the lab's own steps.
function Show([string]$cmd) { Write-Host ''; Write-Host ("PS> " + $cmd) -ForegroundColor Cyan }
function Stamp([string]$label) { Write-Host ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz'), $label) -ForegroundColor DarkGray }
function SaveRaw([string]$name, $obj) {
  $path = Join-Path $RUN "raw\$name"
  if ($obj -is [string]) { [IO.File]::WriteAllText($path, $obj, [Text.UTF8Encoding]::new($false)) }
  else { [IO.File]::WriteAllText($path, ($obj | ConvertTo-Json -Depth 30), [Text.UTF8Encoding]::new($false)) }
  Write-Host "  saved raw\$name" -ForegroundColor DarkGray
}
function FoundryContext {
  $script:FOUNDRY_ID = az cognitiveservices account show -g $FOUNDRY_RG -n $FOUNDRY_ACCOUNT --query id -o tsv
  if (-not $script:FOUNDRY_ID) { throw 'foundry id is empty' }
}
