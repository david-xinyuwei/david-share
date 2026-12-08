# NemoClaw on Azure: Sandboxed OpenClaw Deployment, Azure OpenAI Proxy, and Pi Architecture Verification

[![Stack](https://img.shields.io/badge/stack-NemoClaw%20v0.0.14%20%2B%20OpenShell%20v0.0.26%20%2B%20OpenClaw%20v2026.3.11-0078D4)](#purpose)
[![Environment](https://img.shields.io/badge/Azure%20VM-Ubuntu%2024.04%20%C2%B7%204%20vCPU%20%C2%B7%208%20GB%20RAM-0078D4)](#results)
[![Tested](https://img.shields.io/badge/tested-April%202026%20%C2%B7%20Alpha-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Autonomous coding and personal AI agents that execute shell commands, read and write files, and call external endpoints need host isolation before teams evaluate them on cloud virtual machines. This folder combines two April 2026 Azure evaluations: running NVIDIA [NemoClaw](https://github.com/NVIDIA/NemoClaw) ([OpenShell](https://github.com/NVIDIA/OpenShell) sandbox runtime plus [OpenClaw](https://openclaw.ai/)) on an Azure Linux VM with Azure OpenAI GPT-5.4 via a local proxy, and the earlier [`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README.md) chapter merged into this folder on 7 December 2026 (original files and April 2026 findings preserved unchanged). Together they answer 4 questions:

1. Can NemoClaw install and run an OpenClaw agent on an Azure Linux VM, and how much VM compute and disk space does it require?
2. Does NemoClaw support Azure OpenAI natively, and how does [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) translate OpenAI-compatible requests for Azure OpenAI GPT-5.4?
3. What security isolation layers does NemoClaw add over native OpenClaw, and can it support multi-user or cross-VM enterprise deployments?
4. In the merged [`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README.md) chapter, how do Pi's minimalist architecture, source-level features, and OpenClaw's Azure deployment hold up in hands-on testing?

The answers are under [Results](#results). The full NemoClaw deployment guide, all 8 documented inference providers, the 7-dimension comparison with native OpenClaw, multi-user capability matrix, and 7 known limitations are in [`docs/GUIDE.md`](docs/GUIDE.md). Offline verification checks are in [`docs/TESTING.md`](docs/TESTING.md). The full Pi and OpenClaw architecture study lives in [`Pi-Agent-OpenClaw-Architecture/README.md`](Pi-Agent-OpenClaw-Architecture/README.md). To reproduce the offline tests and Azure VM deployment, follow the [Steps](#steps).

```mermaid
graph LR
    A["OpenClaw Agent in Sandbox"] -->|"inference.local"| B["OpenShell Gateway (k3s)"]
    B -->|"Authorization: Bearer"| C["scripts/aoai-proxy.js (host :9100)"]
    C -->|"api-key + /openai/deployments/..."| D["Azure OpenAI / APIM (GPT-5.4)"]
```

What the figure shows: the three-layer stack (NemoClaw CLI/policies operating the OpenShell k3s gateway and the isolated OpenClaw sandbox) connected to Azure OpenAI through the host-side Node.js proxy [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js). The agent inside the sandbox reaches only `inference.local`, keeping inference credentials on the host VM. It is an original explanatory diagram.

Four things to know before you start: all findings reflect software state as of April 2026 (first repository commit recorded on 15 June 2026) with NemoClaw `v0.0.14`, OpenShell `v0.0.26`, and OpenClaw `v2026.3.11`; [NemoClaw](https://docs.nvidia.com/nemoclaw/latest/) is Alpha software (since March 2026), not production-ready, and APIs may change without notice; the original April 2026 test notes do not record the Azure region or per-step installation durations (marked as not recorded below); and [`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README.md) keeps its original April 2026 files and conclusions intact.

## Results

Four results, in the order of the work:

1. [NemoClaw installs manually on an Azure Linux VM and needs 12 to 15 GB of disk](#result-1-nemoclaw-installs-manually-on-an-azure-linux-vm-and-needs-12-to-15-gb-of-disk): validated in April 2026 on Ubuntu `24.04` (4 vCPU, 8 GB RAM, 1 TB data disk) with NemoClaw `v0.0.14`, OpenShell `v0.0.26`, and OpenClaw `v2026.3.11` (`29dc654`), requiring Node.js `22.16+`, `40GB+` recommended disk, and `~12-15 GB` minimum storage (`~3.8 GB` base image, `~3.8 GB` built image, `~850 MB` k3s gateway, `~2-3 GB` extracted layers).
2. [Local proxy on port 9100 bridges NemoClaw to Azure OpenAI GPT-5.4](#result-2-local-proxy-on-port-9100-bridges-nemoclaw-to-azure-openai-gpt-54): Azure OpenAI is absent from NemoClaw's 8 documented providers; running [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) on host port `9100` translates `Authorization: Bearer` to `api-key` and maps OpenAI paths to Azure OpenAI (`api-version=2025-04-01-preview`, default `gpt-5.4`), validating GPT-5.4 via Azure OpenAI APIM inside the sandbox.
3. [NemoClaw adds 4 isolation layers but remains single-user Alpha software](#result-3-nemoclaw-adds-4-isolation-layers-but-remains-single-user-alpha-software): enforces default-deny YAML network egress, Landlock LSM read-only `/sandbox`, seccomp with `ulimit 512` processes, and gateway-side inference credential injection, but is Alpha software (since March `2026`) with no native per-user sandbox isolation, cross-VM management, central dashboard, or RBAC.
4. [Pi Agent and OpenClaw chapter verifies 23 providers, 833 models, and GPT-5.4 coding](#result-4-pi-agent-and-openclaw-chapter-verifies-23-providers-833-models-and-gpt-54-coding): installing `@mariozechner/pi-coding-agent` (`257` packages in `13` seconds on Node `22`) confirmed 4 default tools (7 total), `23` providers (`10` API adapters), `833` pre-configured models, a `24`-line system prompt (under `50` claimed), `~300`-line context compaction (`200K` to `~22K` tokens), `~336`-line fuzzy edit matching, an Azure OpenAI GPT-5.4 APIM chat call (`Paris`), an autonomous `fibonacci(10) = 55` coding run, and OpenClaw's `20+` channels (requiring `openai-completions` mode to avoid `400 Bad Request` errors).

Where they come from: results 1 to 3 come from the April 2026 Azure Linux VM evaluation recorded in [`docs/GUIDE.md`](docs/GUIDE.md) and the proxy implementation in [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js). Result 4 comes from the April 2026 source-code analysis and hands-on verification in [`Pi-Agent-OpenClaw-Architecture/README.md`](Pi-Agent-OpenClaw-Architecture/README.md). Offline structural, syntax, and number-parity checks are documented in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: NemoClaw installs manually on an Azure Linux VM and needs 12 to 15 GB of disk

There is no official Azure deployment path for NemoClaw, but manual installation on an Azure Linux VM worked in April 2026. The sandbox image is about 4 GB compressed, and total container plus k3s runtime storage reaches 12 to 15 GB, so a small 30 GB OS disk runs out of space unless Docker and k3s data are moved to a data disk ([`docs/GUIDE.md`](docs/GUIDE.md#disk-space-considerations)).

| VM or Storage Component | Tested Configuration or Minimum Requirement |
|---|---|
| April 2026 test VM | Azure Linux VM, Ubuntu 24.04, 4 vCPU, 8 GB RAM, 1 TB data disk (region not recorded) |
| Tested software stack | NemoClaw `v0.0.14`, OpenShell `v0.0.26`, OpenClaw `v2026.3.11` (`29dc654`) |
| Minimum VM prerequisites | Ubuntu 24.04 recommended, 4 vCPU, 8 GB RAM, `40GB+` disk, Docker, Node.js `22.16+` |
| Sandbox base image | `~3.8 GB` |
| Built sandbox image | `~3.8 GB` |
| OpenShell gateway (k3s) | `~850 MB` |
| k3s extracted layers and total minimum | `~2-3 GB` extracted layers; `~12-15 GB` total minimum |

Recorded sandbox response after onboarding and connecting ([`docs/GUIDE.md`](docs/GUIDE.md#expected-output)):

```text
OpenClaw 2026.3.11 (29dc654)

Hello! I'm your AI assistant running inside a secure NemoClaw sandbox.
```

Limits: the April 2026 record covers one Ubuntu 24.04 VM setup; Azure region and per-step installation durations were not recorded.

### Result 2: Local proxy on port 9100 bridges NemoClaw to Azure OpenAI GPT-5.4

NemoClaw documents 8 inference providers (NVIDIA Endpoints, OpenAI, Other OpenAI-compatible, Anthropic, Google Gemini, Local Ollama, Local vLLM, and Local NVIDIA NIM) and does not include Azure OpenAI natively ([`docs/GUIDE.md`](docs/GUIDE.md#supported-inference-providers)). Deploying [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) on the host VM bridges NemoClaw's "Other OpenAI-compatible endpoint" option to Azure OpenAI GPT-5.4 via APIM without modifying NemoClaw.

| Routing Field or Path | NemoClaw OpenAI-Compatible Request | `scripts/aoai-proxy.js` Azure OpenAI Output |
|---|---|---|
| Authentication header | `Authorization: Bearer <key>` | `api-key: <key>` (`authorization` and `connection` headers stripped) |
| Chat completions path | `/v1/chat/completions` or `/chat/completions` | `/openai/deployments/{AOAI_MODEL}/chat/completions?api-version=2025-04-01-preview` |
| Responses path | `/v1/responses` or `/responses` | `/openai/responses?api-version=2025-04-01-preview` |
| Models path | `/v1/models` or `/models` | `/openai/models?api-version=2025-04-01-preview` |
| Default host binding and configuration | `http://127.0.0.1:9100` or `http://localhost:9100/v1` | listens on `0.0.0.0:9100`; env `AOAI_BASE`, `AOAI_PATH_PREFIX=/openai`, `AOAI_API_VERSION=2025-04-01-preview`, `AOAI_MODEL=gpt-5.4`, `PROXY_PORT=9100` |

Limits: [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) routes chat completions using the `AOAI_MODEL` environment variable (default `gpt-5.4`) rather than parsing the JSON request body's `model` field, binds `0.0.0.0:9100` rather than loopback-only, and returns HTTP `502` (`Proxy error: ...`) if `AOAI_BASE` is left at its placeholder `https://<your-aoai-resource>.openai.azure.com`.

### Result 3: NemoClaw adds 4 isolation layers but remains single-user Alpha software

OpenClaw can run directly on any machine without NemoClaw. Adding NemoClaw wraps the agent in 4 isolation layers and strips build toolchains (`gcc`, `g++`, `make`) and `netcat` from the runtime image ([`docs/GUIDE.md`](docs/GUIDE.md#security-features)):

| Security Isolation Layer | Enforcement Mechanism | Hot-Reloadable at Runtime |
|---|---|---|
| Network | Deny-by-default egress with YAML policy; unlisted hosts require operator approval | Yes |
| Filesystem | Landlock LSM; `/sandbox` and agent home directory read-only; only declared paths writable | No (locked at creation) |
| Process | seccomp filters, `ulimit 512` processes, no privilege escalation | No (locked at creation) |
| Inference | All calls routed through OpenShell gateway (`inference.local`); API keys stay on host | Yes |

Multi-user and operational limits recorded in April 2026 ([`docs/GUIDE.md`](docs/GUIDE.md#multi-user-capabilities) and [`docs/GUIDE.md`](docs/GUIDE.md#known-limitations)): NemoClaw is Alpha software (since March 2026) designed for a single user and single sandbox. Multiple users can share one bot via channel messaging (Telegram, Discord, Slack) with shared context and no isolation between users, while per-user isolated sandboxes, cross-VM management, a central dashboard, and RBAC are not supported natively. Kubernetes multi-pod deployment is experimental and requires privileged Docker-in-Docker pods. Full 7-dimension Native OpenClaw comparison and all 7 documented limitations are in [`docs/GUIDE.md`](docs/GUIDE.md#nemoclaw-vs-native-openclaw).

### Result 4: Pi Agent and OpenClaw chapter verifies 23 providers, 833 models, and GPT-5.4 coding

The merged [`Pi-Agent-OpenClaw-Architecture/`](Pi-Agent-OpenClaw-Architecture/README.md) chapter analyzes the 7-package `pi-mono` monorepo behind OpenClaw and verifies its architecture claims and Azure OpenAI deployment in April 2026 hands-on testing:

| Pi or OpenClaw Verification Area | Claim or Scope | April 2026 Measured or Source-Code Result |
|---|---|---|
| CLI installation | `npm install -g @mariozechner/pi-coding-agent` | Installed `257` packages in `13` seconds on Node `22` |
| Tool surface | 4 default tools, 7 available | `pi --help` confirmed `read,bash,edit,write` (default) plus `grep,find,ls` (optional) = 7 |
| Providers and models | `22+` providers via `pi-ai` (`10` API adapters) | `getProviders()` returned `23` providers; `getModels()` returned `833` pre-configured models (`OpenRouter: 253`, `Bedrock: 87`) |
| System prompt length | Under `50` lines | `buildSystemPrompt()` output `24` lines (including tool list) |
| Source-code engineering value | 7 features beyond a raw tool loop | Context compaction (`~300` lines, compacting `200K` tokens to `~22K`, `keepRecentTokens: 20000`, `reserveTokens: 16384`, GPT-5.4 `272K` window) and two-level fuzzy edit match (`~336` lines) |
| Azure OpenAI GPT-5.4 SDK and agent run | `@mariozechner/pi-ai` via APIM (`openai-completions`) | Chat check returned `Paris`; autonomous agent wrote `/tmp/pi-test/fib.py` and verified `fibonacci(10) = 55` |
| OpenClaw production channels and Azure caveats | `20+` channels on Pi core (WeChat via `@tencent-weixin/openclaw-weixin`, OpenClaw `>= 2026.3.22`) | Explicit `openai-completions` mode avoids `400 Bad Request` reasoning-token errors from `openai-responses`; Windows Service Session `0` blocks non-headless Playwright |

Limits: the chapter's tests reflect April 2026 package versions (`@mariozechner/pi-coding-agent`, `@mariozechner/pi-ai`, and OpenClaw `>= 2026.3.22`) and were not re-executed in offline tests.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Install Docker and NemoClaw (Step 2) | Azure Linux VM: Ubuntu 24.04, 4 vCPU, 8 GB RAM, 1 TB data disk; VM size and region not recorded | not recorded | not computed: VM size not recorded |
| Start [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) and check `/v1/chat/completions` (Step 3) | the same VM, on the host outside the sandbox; Azure OpenAI GPT-5.4 through APIM | not recorded | not computed: VM size and Azure OpenAI tokens not recorded |
| Onboard NemoClaw, connect, and send a test prompt (Step 4) | the same VM, inside the OpenShell sandbox; Azure OpenAI GPT-5.4 through APIM | not recorded | not computed: VM size and Azure OpenAI tokens not recorded |
| Install `@mariozechner/pi-coding-agent` (Pi chapter) | Node 22; machine not recorded | 13 seconds for 257 packages | not computed: machine not recorded |
| Check Pi's claims with `pi --help`, `getProviders()`, `getModels()` and `buildSystemPrompt()` (Pi chapter) | machine not recorded | not recorded | not computed: machine not recorded |
| Call GPT-5.4 through Pi: the chat check that returned `Paris` and the coding task that verified `fibonacci(10) = 55` (Pi chapter) | machine not recorded; Azure OpenAI GPT-5.4 through APIM | not recorded | not computed: machine and Azure OpenAI tokens not recorded |
| Deploy OpenClaw behind Caddy or Tailscale, calling GPT-5.4 through APIM (Pi chapter) | Azure; host size and region not recorded | not recorded | not computed: host size and Azure OpenAI tokens not recorded |
| Run the offline tests (Step 1) | your machine: Python 3 standard library, Node.js optional | under 1 second for 20 tests (8 December 2026) | no Azure charge |

Where these come from: the NemoClaw rows come from [`docs/GUIDE.md`](docs/GUIDE.md), and the Pi rows from sections [8](Pi-Agent-OpenClaw-Architecture/README.md#8-deployment-on-azure) and [10](Pi-Agent-OpenClaw-Architecture/README.md#10-hands-on-verification) of the Pi chapter, both dated April 2026. The only duration either file records is the line under the install command, `# 257 packages, 13 seconds`; neither records a VM size or a region. The offline-test time was measured on 8 December 2026 by running Step 1 with Python 3.13 and Node.js on `PATH`: unittest reported 20 tests in 0.177 s, and the whole command took 0.36 s including interpreter start-up. No row has a cost, because a list price needs a recorded VM size and run time. The price source is the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026); that read covers GPU VM sizes only and has no price for `Standard_D4s_v3`, the size Step 2 suggests, so check its price for your region before you create the VM. The figures leave out storage (the 1 TB data disk), network, idle time and Azure OpenAI GPT-5.4 tokens, which the April 2026 notes do not record.

## Steps

These steps run the offline test suite locally and reproduce the Azure Linux VM deployment of NemoClaw with Azure OpenAI GPT-5.4.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `git sparse-checkout set Agents/NemoClaw-on-Azure`, `python -m unittest discover -s tests -v` | under 1 second for tests |
| 2 | Azure Linux VM | install Docker and NemoClaw (move Docker data first if OS disk is 30 GB) | `sudo apt-get install -y docker.io`, `curl -fsSL https://www.nvidia.com/nemoclaw.sh \| bash` | not recorded |
| 3 | Azure Linux VM (host) | start [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js) and verify `/v1/chat/completions` | `export AOAI_BASE=...`, `node scripts/aoai-proxy.js &`, `curl -s http://127.0.0.1:9100/v1/chat/completions ...` | not recorded |
| 4 | Azure Linux VM | onboard NemoClaw to the local proxy, connect, and send a test prompt | `nemoclaw onboard --non-interactive`, `nemoclaw my-assistant connect`, `openclaw agent ...` | not recorded |

Prerequisites:

- **Offline tests only (Step 1).** Python 3 standard library (optional Node.js to execute `node --check scripts/aoai-proxy.js`). No Azure subscription, API key, or network call is required.
- **Azure Linux VM (Steps 2 to 4).** Ubuntu 24.04 recommended, minimum 4 vCPU, 8 GB RAM, and `40GB+` disk (or an attached data disk such as the 1 TB disk used in April 2026 if the OS disk is 30 GB).
- **VM software.** Docker running (`docker.io`) and Node.js `22.16+` (handled by the official NemoClaw installer via `nvm`).
- **Azure OpenAI endpoint.** An Azure OpenAI or Azure API Management endpoint URL (`AOAI_BASE`), deployment name (`AOAI_MODEL`, default `gpt-5.4`), and subscription or API key.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/NemoClaw-on-Azure
cd Agents/NemoClaw-on-Azure

python -m unittest discover -s tests -v
```

Expected end of output (no network or Azure access needed):

```text
Ran 20 tests in <n>s

OK
```

### 2. Install Docker and NemoClaw on the Azure Linux VM

On the Azure Linux VM (Ubuntu 24.04, `Standard_D4s_v3` or similar), install Docker and run only the official NVIDIA installer script:

```bash
# Install and start Docker
sudo apt-get update && sudo apt-get install -y docker.io
sudo systemctl enable --now docker

# Optional: if your OS disk is 30 GB, move Docker data to a data disk before installing NemoClaw
# sudo systemctl stop docker docker.socket
# sudo mkdir -p /data/docker && sudo rsync -aP /var/lib/docker/ /data/docker/
# sudo rm -rf /var/lib/docker && sudo ln -s /data/docker /var/lib/docker
# sudo systemctl start docker

# Install NemoClaw via the official script (do not use npm install -g nemoclaw)
curl -fsSL https://www.nvidia.com/nemoclaw.sh | bash
source ~/.bashrc
```

### 3. Start the local Azure OpenAI proxy

Run the proxy on the host VM (outside the sandbox) with your real `AOAI_BASE` and `AOAI_MODEL`:

```bash
export AOAI_BASE="https://<your-aoai-resource>.openai.azure.com"
export AOAI_MODEL="gpt-5.4"
node scripts/aoai-proxy.js &

# Verify header and path translation against Azure OpenAI
curl -s http://127.0.0.1:9100/v1/chat/completions \
  -H "Authorization: Bearer <your-apim-key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-5.4","messages":[{"role":"user","content":"hello"}],"max_completion_tokens":10}'
```

Expected proxy startup log (from [`scripts/aoai-proxy.js`](scripts/aoai-proxy.js)):

```text
AOAI proxy on http://0.0.0.0:9100
Target: https://<your-aoai-resource>.openai.azure.com/openai (model: gpt-5.4)
Authorization: Bearer → api-key | OpenAI paths → AOAI paths
```

### 4. Onboard NemoClaw and verify inside the sandbox

Configure NemoClaw to use the local proxy, connect to the sandbox, and run a single-message check:

```bash
NEMOCLAW_PROVIDER=custom \
NEMOCLAW_ENDPOINT_URL="http://localhost:9100/v1" \
NEMOCLAW_MODEL="gpt-5.4" \
COMPATIBLE_API_KEY="<your-key>" \
nemoclaw onboard --non-interactive

nemoclaw my-assistant connect
openclaw agent --agent main -m "Hello!" --session-id test
```

Expected output inside the sandbox ([`docs/GUIDE.md`](docs/GUIDE.md#expected-output)):

```text
OpenClaw 2026.3.11 (29dc654)

Hello! I'm your AI assistant running inside a secure NemoClaw sandbox.
```

### If a step stops

| You see | Do |
|---|---|
| `Proxy error: <message>` (HTTP `502`) from `scripts/aoai-proxy.js` | Set a real `AOAI_BASE` environment variable (do not leave the `https://<your-aoai-resource>.openai.azure.com` placeholder) and verify HTTPS reachability from the host VM |
| No Azure OpenAI option in `nemoclaw onboard` | Choose `"Other OpenAI-compatible endpoint"` (or `NEMOCLAW_PROVIDER=custom`) pointing to `http://127.0.0.1:9100` or `http://localhost:9100/v1` while `scripts/aoai-proxy.js` is running on the host |
| `npm install -g nemoclaw` installs a fake empty package | Uninstall it and run only the official installer `curl -fsSL https://www.nvidia.com/nemoclaw.sh \| bash` |
| Out of disk space on a 30 GB OS disk during image build or k3s start | Attach a data disk (40 GB+ recommended; 12 to 15 GB minimum used), move `/var/lib/docker` to `/data/docker`, symlink it, and restart Docker |
| Web Dashboard device pairing fails over SSH tunnels | Use the CLI (`openclaw agent`) or interactive TUI (`openclaw tui`) inside the sandbox instead of the Web Dashboard |
| `400 Bad Request` with reasoning tokens in Pi or OpenClaw on Azure OpenAI | Explicitly set the provider API mode to `openai-completions` and supply `?api-version=` via APIM inbound policy or a fetch interceptor |
| Playwright browser automation fails under a Windows Service | Windows Session `0` cannot access the desktop; run OpenClaw in a foreground user session, in WSL, or with `--headless` in a container |
