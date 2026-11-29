# Fetch Microsoft's Ignite 2026 BRK240 sample at the commit this test used, and prepare the Deal Economics agent.
# Usage (repository root): pwsh -File scripts/get_brk240.ps1
# Result: .brk240/  (src/deal-economics and src/deal-desk of commit 6e62b97, read by harness_setup.py for the skills)
#         agents/deal_economics/  (copy of src/deal-economics with three lines added to requirements.txt)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$url = 'https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry.git'
$commit = '6e62b97599969a24d566557f6ffac467250e6076'
$clone = Join-Path $repoRoot '.brk240'
$target = Join-Path $repoRoot 'agents\deal_economics'

if (-not (Test-Path -LiteralPath (Join-Path $clone '.git'))) {
    git clone --filter=blob:none --no-checkout $url $clone
    if ($LASTEXITCODE) { throw "git clone failed ($LASTEXITCODE)" }
}
git -C $clone sparse-checkout set src/deal-economics src/deal-desk
git -C $clone checkout --quiet $commit
if ($LASTEXITCODE) { throw "git checkout $commit failed ($LASTEXITCODE)" }
if ((git -C $clone rev-parse HEAD) -ne $commit) { throw 'unexpected commit' }

if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
Copy-Item -LiteralPath (Join-Path $clone 'src\deal-economics') -Destination $target -Recurse
# The only change to Microsoft's code: pin the agent-server packages that support memory snapshots
# (Microsoft Learn, "Enable memory snapshots for hosted agents", package versions).
$req = Join-Path $target 'requirements.txt'
$text = [IO.File]::ReadAllText($req)
if (-not $text.EndsWith("`n")) { $text += "`n" }
$text += "# Added 2026-11-28 for memory snapshots (Learn: use-hosted-agent-memory-snapshots, snapshot-capable packages)`n"
$text += "azure-ai-agentserver-core==2.3.0`nazure-ai-agentserver-responses==2.4.0`n"
[IO.File]::WriteAllText($req, $text, (New-Object Text.UTF8Encoding $false))
"BRK240 commit $commit -> $target ($((Get-ChildItem -LiteralPath $target -Recurse -File).Count) files)"
