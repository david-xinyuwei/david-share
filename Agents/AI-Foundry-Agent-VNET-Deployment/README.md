# Azure AI Foundry Agent Service: BYO VNET Deployment, Private Link Verification, and Private Endpoint Hardening

[![Network](https://img.shields.io/badge/network-BYO%20VNET%20(GA)%20%2B%20Private%20Endpoint-0078D4)](#purpose)
[![Templates](https://img.shields.io/badge/templates-Bicep%20Template%2015%20%2B%20Terraform%2015b-0078D4)](#results)
[![Recorded](https://img.shields.io/badge/recorded-2026--06--15%20(first%20commit)-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-17%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Enterprise teams deploying Azure AI Foundry Agent Service in isolated networks run into four recurring blockers: Class A subnet rejections during `CapabilityHost` creation in non-whitelisted regions, failed Project connections on Managed VNET preview templates, undocumented Assistants API `LIST` throttling, and preventing developers from exposing public endpoints or deploying unapproved models. This folder combines the validated BYO VNET deployment and verification scripts ([`scripts/deploy.sh`](scripts/deploy.sh), [`scripts/verify.sh`](scripts/verify.sh), [`scripts/cleanup.sh`](scripts/cleanup.sh); full reference in [`docs/GUIDE.md`](docs/GUIDE.md)) with the previously standalone [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) chapter merged here on `2026-12-07` (keeping its own README, screenshots, dates, and results intact). Together they answer 5 questions:

1. Which RFC 1918 subnet address classes (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) succeed for BYO VNET Agent Service deployment and `CapabilityHost` creation across regions?
2. From inside the BYO VNET, do Foundry endpoints resolve to private IPs and create Agents over Private Link, and how does BYO VNET compare against Managed VNET (Preview)?
3. What control-plane rate limits, Account/Project/Agent isolation boundaries, and tool constraints apply under BYO VNET?
4. How is a Foundry project locked down with Private Endpoint, Azure Bastion, and NAT Gateway so public access is blocked while a zero-public-IP Windows 10 VM reaches Agents and models privately?
5. How can custom RBAC roles and Azure Policy restrict compute creation and enforce a model deployment whitelist inside that private Foundry project?

The answers and recorded outputs are under [Results](#results). The full BYO VNET guide (all 4 deployment drills, 18-region Class A whitelist, 18-tool support matrix, template decision table, and Terraform links) is in [`docs/GUIDE.md`](docs/GUIDE.md); offline verification coverage and known script caveats are in [`docs/TESTING.md`](docs/TESTING.md); the merged Private Endpoint hardening walkthrough is in [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/). To run the offline checks or reproduce the setup in your own Azure subscription, follow [Steps](#steps).

<img src="AI-Agent-Private-Endpoint/images/1.png" width="900" alt="Architecture diagram of Agent Service in your own virtual network: Azure Storage, Azure AI Search, the AI Foundry resource and Cosmos DB are each reached through a private endpoint in the private endpoint subnet; the agent client subnet is in the same Azure VNet; an on-premises network reaches the VNet over ExpressRoute or a VPN connection, or through Azure Bastion and a jump box VM.">

What the figure shows: the BYO VNET setup that Results 1 to 3 test, and the access path through Azure Bastion and a jump box VM that Result 4 uses. Azure Storage, Azure AI Search, the AI Foundry resource and Cosmos DB each have a private endpoint in the private endpoint subnet of your Azure VNet; agents run in the agent client subnet of the same VNet; you reach the VNet from on-premises over ExpressRoute or a VPN connection, or through Azure Bastion and a jump box VM. This folder keeps an earlier version of Microsoft's architecture diagram from the Microsoft Learn article [Set up private networking for Foundry Agent Service](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/virtual-networks); the version on that page on 8 December 2026 names the service Foundry Agent Service, labels the agent subnet "Agents, Evaluations subnet" and adds an optional firewall. The Mermaid diagram below draws the same setup as `scripts/deploy.sh` deploys it, with the subnet ranges and the 6 Private DNS Zones.

```mermaid
flowchart TB
    subgraph VNet["Your VNet (192.168.0.0/16)"]
        subgraph AgentSubnet["agent-subnet (192.168.0.0/24)"]
            CA["Agent Client<br/>Microsoft.App/environments<br/>delegation"]
        end
        subgraph PESubnet["pe-subnet (192.168.1.0/24)"]
            PE1["PE: AI Account"]
            PE2["PE: Cosmos DB"]
            PE3["PE: AI Search"]
            PE4["PE: Storage"]
            JB["Jumpbox VM<br/>(verification)"]
        end
    end

    subgraph AzurePaaS["Azure PaaS (All Private)"]
        AI["AI Foundry Account<br/>+ CapabilityHost<br/>+ Project"]
        COSMOS["Cosmos DB<br/>(Thread Storage)"]
        SEARCH["AI Search<br/>(Vector Store)"]
        STOR["Storage Account<br/>(File Storage)"]
        GPT["GPT-4o Model"]
    end

    subgraph DNS["Private DNS Zones (x6)"]
        D1["privatelink.cognitiveservices"]
        D2["privatelink.openai"]
        D3["privatelink.services.ai"]
        D4["privatelink.documents"]
        D5["privatelink.search.windows"]
        D6["privatelink.blob"]
    end

    CA -->|"Private Link"| AI
    PE1 -->|"Private Endpoint"| AI
    PE2 -->|"Private Endpoint"| COSMOS
    PE3 -->|"Private Endpoint"| SEARCH
    PE4 -->|"Private Endpoint"| STOR
    AI --> GPT
    JB -->|"DNS resolves to<br/>Private IP"| PE1

    DNS -.->|"192.168.1.x"| PESubnet

    style VNet fill:#e8f4fd,stroke:#0078d4
    style AzurePaaS fill:#fff3e0,stroke:#ff8c00
    style DNS fill:#f3e5f5,stroke:#9c27b0
```

What the figure shows: the BYO VNET topology deployed by official template `15-private-network-standard-agent-setup` and [`scripts/deploy.sh`](scripts/deploy.sh) (author's diagram). `agent-subnet` (`192.168.0.0/24`) is delegated to `Microsoft.App/environments` at the Foundry Account level, `pe-subnet` (`192.168.1.0/24`) hosts 4 Private Endpoints (AI Account, Cosmos DB, AI Search, Storage) plus the verification jumpbox VM, and 6 Private DNS Zones resolve all endpoints to private `192.168.1.x` addresses.

Four things to know before you start:

- **Dates and preview status.** Neither original README recorded exact drill execution dates; the work is dated by the first commit in this repository (`2026-06-15`), alongside the official-source dates recorded in the guide (`2026-06-03` for official template 15 commit `af94c90`, `2026-05-26` / updated `2026-06-05` for MS Learn network isolation docs). As of `2026-06-15`, BYO VNET (`15-private-network-standard-agent-setup`) was GA, Managed VNET (`18-managed-virtual-network-preview`), template `16`, and Foundry IQ were Preview, and [`scripts/verify.sh`](scripts/verify.sh) called Assistants API `2024-07-01-preview`.
- **Cost and mandatory purge.** Azure AI Search `Standard` SKU costs roughly `$8` per day. Deleting the resource group alone is not enough: you must purge the soft-deleted Cognitive Services account (`az cognitiveservices account purge`), or the delegated `agent-subnet` stays locked for future deployments.
- **Unmodified legacy script caveats.** Existing scripts under `scripts/` and files inside [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) are preserved untouched. Before running [`scripts/verify.sh`](scripts/verify.sh) live, replace the redacted placeholder `--role "<resource-id>"` on line `77` with `Cognitive Services OpenAI Contributor` (see [If a step stops](#if-a-step-stops) and [`docs/TESTING.md`](docs/TESTING.md)); also note that `scripts/deploy.sh` prints a legacy hint mentioning `./test_agent.sh`, which does not exist in this folder.
- **Evidence scope.** Results reflect single-environment deployment drills in `swedencentral`, `koreacentral`, `francecentral` (Managed VNET test), and `australiaeast`, not production SLAs.

## Results

5 results, in the order of the work:

1. [RFC 1918 subnet class verification and regional whitelist](#result-1-rfc-1918-subnet-class-verification-and-regional-whitelist): in Korea Central, Class B (`172.16.0.0/24`) and Class C (`192.168.0.0/24`) passed all `16` sub-deployments (`4/4` Private Endpoints, `6/6` Private DNS Zones), while Class A (`10.0.0.0/24`) failed at `CapabilityHost` and is restricted to `18` regions.
2. [End-to-end Private Link verification vs Managed VNET (Preview)](#result-2-end-to-end-private-link-verification-vs-managed-vnet-preview): in Sweden Central (Class C), all `16` sub-deployments succeeded, DNS inside the VNet resolved to `192.168.1.8` and `192.168.1.9`, and Agent creation returned HTTP `200`; Managed VNET template `18` failed with `InternalServerError` in both Sweden Central and France Central.
3. [Control-plane rate limit, isolation scope, and tool boundaries](#result-3-control-plane-rate-limit-isolation-scope-and-tool-boundaries): `CREATE Agent` had `0` rejects across `10/25/50/100` concurrent requests, while `LIST Agents` (`100` threads × `200` calls) rejected `72/200` with HTTP `429` (`~128` RPM, `Retry-After: 59s`); VNET injection is Account-scoped, data isolation is Project-scoped, and tools behind VNET require template `19`.
4. [Private Endpoint hardening with Bastion and NAT Gateway](#result-4-private-endpoint-hardening-with-bastion-and-nat-gateway): in [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) (`australiaeast`), disabling public network access blocked laptop access, while a Windows `10` VM with `0` public IPs, outbound NSG ports `80/443`, Azure Bastion, and a NAT Gateway (`4`-minute idle timeout) reached Agents and `gpt-4.1` privately and blocked Internet inbound port `3389`.
5. [Custom RBAC role and Azure Policy model whitelist](#result-5-custom-rbac-role-and-azure-policy-model-whitelist): in [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/), the custom role `AI Developer without Compute` (`5` script variables) allowed invoking existing `gpt-4.1` while blocking new deployments, and a subscription-level `deny` Azure Policy enforced `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]`, blocking unlisted `Phi-4`.

Where they come from: Results 1 to 3 come from the 4 deployment drills, concurrent stress test, and official template/MS Learn checks first committed on `2026-06-15` in [`docs/GUIDE.md`](docs/GUIDE.md) alongside [`scripts/deploy.sh`](scripts/deploy.sh), [`scripts/verify.sh`](scripts/verify.sh), and [`scripts/cleanup.sh`](scripts/cleanup.sh). Results 4 and 5 come from the network hardening, RBAC, and Azure Policy walkthrough first committed on `2026-06-15` and merged on `2026-12-07` in [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/). Offline validation rules and caveats are in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: RFC 1918 subnet class verification and regional whitelist

Exhaustive subnet-class drills in `koreacentral` (Drills 2, 3, and 4 in [`docs/GUIDE.md`](docs/GUIDE.md#validated-drill-results)) tested all three RFC 1918 private address ranges with official Bicep template `15-private-network-standard-agent-setup`:

| Subnet class | Tested subnet range (`koreacentral`) | Deployment result | CapabilityHost | Recorded error or detail |
|---|---|---|---|---|
| Class A (`10.0.0.0/8`) | `10.0.0.0/24` | Rejected | Failed | `"Provided subnet must be of the proper address space. Please provide a subnet which has address space in the range of 172 or 192."` |
| Class B (`172.16.0.0/12`) | `172.16.0.0/24` (`agent-subnet`) + `172.16.1.0/24` (`pe-subnet`) | Succeeded | Succeeded | All `16` sub-deployments Succeeded (`main: Succeeded`) |
| Class C (`192.168.0.0/16`) | `192.168.0.0/24` (`agent-subnet`) + `192.168.1.0/24` (`pe-subnet`) | Succeeded | Succeeded | All `16` sub-deployments Succeeded; `4/4` Private Endpoints; `6/6` Private DNS Zones |

Per [official template Limitations #3](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup) (commit `af94c90`, `2026-06-03`), Class A (`10.x.x.x`) works in only `18` regions (full 18-region table in [`docs/GUIDE.md`](docs/GUIDE.md#class-a-region-whitelist)); Class B and Class C work in all Agent Service regions. Enterprises using `10.x.x.x` in an unlisted region (such as Korea Central, East Asia, Southeast Asia, North Europe, Central US, or West Europe) can create a dedicated `172.16.x.x` VNet for Agent Service and VNet-peer it with the existing `10.x.x.x` hub.

### Result 2: End-to-end Private Link verification vs Managed VNET (Preview)

In Drill 1 (`swedencentral`, Class C, jumpbox VM inside `pe-subnet`), all `16` sub-deployments succeeded and the in-VNet verification check returned:

```text
<your-resource>.cognitiveservices.azure.com -> 192.168.1.8 [PRIVATE]
<your-resource>.openai.azure.com -> 192.168.1.9 [PRIVATE]
Token: OK
Create Agent: HTTP 200
ID: asst_URPw1iZyFgpFGAcECD2ahQVM
ALL TESTS PASSED
```

Comparing official BYO VNET against Managed VNET (Preview) across Sweden Central and France Central drills ([`docs/GUIDE.md`](docs/GUIDE.md#managed-vnet-vs-byo-vnet)):

| Comparison dimension | BYO VNET (template `15`, Terraform `15b`) | Managed VNET (template `18`, Terraform `18`) |
|---|---|---|
| Release status (as of `2026-06-15`) | GA | Public Preview |
| Production suitability | Recommended | Not for production |
| VNet control and peering | Full customer VNet control; VNet Peering supported | Microsoft-managed; VNet Peering not possible |
| Firewall | Bring your own | Managed |
| Recorded drill result | `16` sub-deployments Succeeded; Agent created via Private Link (`HTTP 200`) | Failed with `InternalServerError` on Project connections in both Sweden Central and France Central even with feature flag registered |

Two script bugs were also identified and recorded during these drills (`docs/GUIDE.md`): `deploy.sh` quota lookup was tightened to exact match `OpenAI.<sku>.<model>`, and `401 PermissionDenied` on Agent creation required `Cognitive Services OpenAI Contributor` at Account scope in addition to `Cognitive Services Contributor`.

### Result 3: Control-plane rate limit, isolation scope, and tool boundaries

Concurrent stress testing on the Assistants API recorded an undocumented `LIST` rate limit while `CREATE` showed zero rejections up to `100` concurrent calls ([`docs/GUIDE.md`](docs/GUIDE.md#control-plane-rate-limit)):

| Assistants API operation | Tested concurrency / volume | Recorded result |
|---|---|---|
| `CREATE Agent` | `10/25/50/100` concurrent requests | All succeeded (`0` rejects at `100` concurrent) |
| `LIST Agents` | `100` threads × `200` calls | `72/200` rejected (HTTP `429`), rate-limited at `~128` RPM with `Retry-After: 59s` (`1`-minute window) |

Network isolation in Microsoft Foundry operates at 3 distinct scopes ([`docs/GUIDE.md`](docs/GUIDE.md#network-isolation-scope)):

| Isolation level | What it controls | Key architectural constraint |
|---|---|---|
| Foundry Account | VNET injection (`agent-subnet` delegated to `Microsoft.App/environments` via `CapabilityHost`) | Shared by every Project and Agent under the Account; separate VNets require separate Foundry Accounts |
| Foundry Project | Data isolation (Cosmos DB containers `<projectId>-thread-message-store`, Storage containers, AI Search, Managed Identity) | Agents in one Project cannot access another Project's data resources |
| Individual Agent | No per-agent network or data boundary | All Agents in the same Project share thread storage, file storage, and search indexes |

Both Prompt Agents and Hosted Agents inherit the Account's `CapabilityHost` VNET injection, but Hosted Agents add two constraints as of `2026-05-26`: VNET must be configured at Account creation time, and ACR must keep public network access enabled. For tool availability under VNET (updated `2026-06-05`, source dated `2026-05-26`) and the 9-template decision matrix (`15`, `19`, `17`, `16`, `18`, `15a`, `11`, `41`, `40`), see [`docs/GUIDE.md`](docs/GUIDE.md#tool-support-under-network-isolation); tools deployed behind VNET (MCP, OpenAPI, Azure Functions, A2A) require [template 19](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/19-private-network-agent-tools).

### Result 4: Private Endpoint hardening with Bastion and NAT Gateway

The merged chapter [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) hardens an Azure AI Foundry project in `australiaeast` (`A100VM_group`, VNet `A100VM-vnet`) using three Azure networking controls:

| Hardening control | Configuration in `AI-Agent-Private-Endpoint/` | Verified outcome |
|---|---|---|
| AI Foundry Private Endpoint | Placed in `A100VM-vnet/default`; public network access disabled | Laptop access to both AI Agent and Azure OpenAI models blocked |
| Workload Windows `10` VM | Same subnet `default`; `0` public IPs; NSG blocks all inbound ports, opens egress `80/443` | Internet inbound `Test-NetConnection -Port 3389` failed; no public exposure |
| Azure Bastion | Dedicated subnet `A100VM-vnet/AzureBastionSubnet` | Admin connects over HTTPS without exposing RDP/SSH |
| Subnet NAT Gateway | `natgw-pe` + static Standard public IP `natgw-ip` (`--idle-timeout 4` min) on `default` | Inside VM: `nslookup ai.azure.com` and `Test-NetConnection ai.azure.com -Port 443` succeeded; Foundry Agents and `gpt-4.1` worked |

<img src="AI-Agent-Private-Endpoint/images/2.png" width="900" alt="Azure Portal Networking pane for AI Foundry resource admin-2854-private-endp-resource with Public network access set to Disabled so all public networks including the internet cannot access the resource.">

Screenshot from [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/): Azure Portal Networking pane with public network access disabled on the Foundry resource.

<img src="AI-Agent-Private-Endpoint/images/11.png" width="900" alt="Azure AI Foundry Agents playground of the resource admin-2854-private-endpoint, open in a browser inside an Azure Bastion session (bastion.azure.com in the outer address bar): the thread holds the question How are you doing? and the agent's reply, with run details 1s, 54t and AI quality 2; a red box marks Playgrounds in the left menu.">

Screenshot from [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/): Agents playground working inside the Windows `10` VM connected over Azure Bastion while public access from a laptop is blocked.

### Result 5: Custom RBAC role and Azure Policy model whitelist

The same chapter [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) pairs network isolation with two governance controls:

| Governance control | Scope and definition | Verified outcome |
|---|---|---|
| Custom RBAC role (`AI Developer without Compute`) | `role.json` assigned to `user@example.onmicrosoft.com` via `az role definition create` and `az role assignment create` (`5` configurable shell variables) | User can invoke existing `gpt-4.1` deployment in Foundry Portal, but cannot create new deployments or managed compute |
| Azure Policy (`Allowed AI models`) | Subscription-scoped `deny` policy on `Microsoft.CognitiveServices/accounts/deployments` with parameter `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]` | Unlisted `Phi-4` deployment blocked (`RequestDisallowedByPolicy`); whitelisted deployment succeeded |

<img src="AI-Agent-Private-Endpoint/images/23.png" width="900" alt="Azure AI Foundry deployment screen showing Phi-4 deployment blocked with RequestDisallowedByPolicy because Phi-4 is not in the Azure Policy allowedModels whitelist.">

Screenshot from [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/): deployment of unlisted `Phi-4` rejected by Azure Policy (`RequestDisallowedByPolicy`).

<img src="AI-Agent-Private-Endpoint/images/24.png" width="900" alt="Azure AI Foundry deployment screen showing a whitelisted model deployment succeeding under the subscription-level Azure Policy.">

Screenshot from [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/): deployment of a whitelisted model succeeding under the same policy.

Caveat on the untouched chapter snippet: the chapter's policy JSON checks `Microsoft.CognitiveServices/accounts/deployments/model.name` while its parameter example shows comma-joined `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]` strings; verify the exact field-to-parameter match in your subscription before enforcing in production.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine; Python standard library only | under 2 seconds: 0.20 to 0.23 s per run, 3 runs on 8 December 2026 | no Azure charge |
| Sign-in, provider registration and template clone (step 2) | your machine | not recorded | no Azure charge; no resource is created |
| BYO VNET deployment with template `15` (step 3; Drills 1 to 4, Results 1 and 2) | Azure `swedencentral` (Drill 1) and `koreacentral` (Drills 2 to 4): Foundry account, Cosmos DB, Azure AI Search `Standard`, Storage, 4 Private Endpoints, 6 Private DNS Zones; no VM | not recorded; `deploy.sh` prints the estimate "approximately 20-30 minutes" | Azure AI Search `Standard`: roughly `$8` per day while deployed; the other resources: not recorded |
| Managed VNET attempt with template `18` (Result 2) | Azure `swedencentral` and `francecentral` | not recorded | not recorded |
| Jumpbox VM and in-VNet check (step 4; Drill 1) | Azure `swedencentral`: jumpbox VM in `pe-subnet`, `verify.sh` default size `Standard_B2s`, image `Ubuntu2404` | not recorded; includes 120 s of fixed waits (`sleep 60` twice in `verify.sh`) | `Standard_B2s` price not recorded in this folder |
| Concurrent stress test of the Assistants API (Result 3) | client not recorded; calls to the Foundry account | not recorded | not recorded |
| Delete and purge (step 5) | your machine + Azure | not recorded; includes the 120 s wait before the purge in `cleanup.sh` | no Azure charge for the delete and purge calls |
| Private Endpoint, Bastion, NAT Gateway, custom RBAC role and Azure Policy (step 6; Results 4 and 5) | Azure `australiaeast`: Windows VM `Standard D4as v5` (4 vCPUs, 16 GiB memory), Azure Bastion, NAT Gateway, Private Endpoint | not recorded | VM, Bastion and NAT Gateway prices not recorded in this folder |

Where these come from: the offline-test time was measured on 8 December 2026 by running `python -m unittest discover -s tests` 3 times with Python 3.13 on Windows; unittest reported 17 tests in 0.033 to 0.057 s. [`docs/GUIDE.md`](docs/GUIDE.md) and the chapter [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) record no duration for any Azure stage; the only stage times in this folder are the estimate printed by [`scripts/deploy.sh`](scripts/deploy.sh) and the fixed waits in [`scripts/verify.sh`](scripts/verify.sh) and [`scripts/cleanup.sh`](scripts/cleanup.sh). The jumpbox size is the default in [`scripts/verify.sh`](scripts/verify.sh); the Windows VM size is shown in the chapter screenshot [`images/5.png`](AI-Agent-Private-Endpoint/images/5.png). The only price this folder records is roughly `$8` per day for Azure AI Search `Standard` in [`docs/GUIDE.md`](docs/GUIDE.md); the list prices read for this repository from the Azure Retail Prices API on 8 December 2026 (Linux, pay-as-you-go) cover GPU VM sizes only, so no row multiplies a time by a VM price. Not included: Cosmos DB, Storage, Private Endpoints, Private DNS Zones, Azure Bastion, NAT Gateway and its public IP, network traffic, idle time between steps, and Azure OpenAI tokens.

## Steps

Start with the offline tests, then run the BYO VNET scripts or the optional Private Endpoint hardening workflow in your own Azure subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse checkout this folder and run the `17` offline tests | `git clone --filter=blob:none --sparse ...` and `python -m unittest discover -s tests` | under 2 seconds (tests only, [measured](docs/TESTING.md#offline-tests)) |
| 2 | your machine | sign in to Azure, register `8` resource providers, clone `foundry-samples` | `az login`, `./scripts/deploy.sh --register-providers`, `git clone https://github.com/microsoft-foundry/foundry-samples.git` | not recorded |
| 3 | your machine + Azure | deploy BYO VNET Agent Service (template `15`) | `./scripts/deploy.sh --region swedencentral --name myagent --resource-group rg-agent-sweden --template-dir ...` | approximately 20–30 minutes |
| 4 | your machine + VNet jumpbox | create jumpbox VM and test private DNS + Agent API | `./scripts/verify.sh --resource-group rg-agent-sweden --vnet-name agent-vnet --account-name <your-account-name>` | not recorded (includes 120 s fixed waits) |
| 5 | your machine + Azure | delete resource group and purge Cognitive Services account | `./scripts/cleanup.sh --resource-group rg-agent-sweden --account-name <your-account-name> --region swedencentral` | not recorded (includes 120 s pre-purge wait) |
| 6 | Azure Portal + your machine (optional) | Private Endpoint + Bastion + NAT Gateway + custom RBAC + Azure Policy | Follow [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) (`az network nat gateway create`, `az role definition create`) | not recorded |

Prerequisites:

- **Roles.** `Owner`, or `Contributor` plus `Role Based Access Control Administrator`, on the target subscription or resource group so template `15` and `verify.sh` can create RBAC role assignments.
- **Quota.** Available model quota in the target region (default `gpt-4o`, `Standard`, capacity `30` thousand TPM; `koreacentral` example uses `gpt-4o-mini`, `GlobalStandard`). Check with `az cognitiveservices usage list --location <region>`.
- **Region and subnet class.** Use Class B (`172.16.0.0/24`) or Class C (`192.168.0.0/24`) in any Agent Service region; use Class A (`10.0.0.0/24`) only in the `18` whitelisted regions in [`docs/GUIDE.md`](docs/GUIDE.md#class-a-region-whitelist).
- **Tools.** Python `3.11+` for offline tests; Bash, Azure CLI (`az`), and Git for live deployment scripts (`scripts/*.sh`).
- **Cost.** Azure AI Search `Standard` SKU bills roughly `$8` per day plus VM/NAT Gateway/Bastion costs while deployed. Delete and purge resources after testing.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/AI-Foundry-Agent-VNET-Deployment
cd Agents/AI-Foundry-Agent-VNET-Deployment

python -m unittest discover -s tests
```

The last command needs no Azure access and ends with:

```text
Ran 17 tests in <n>s

OK
```

### 2. Sign in, register providers, and clone the official template

```bash
# 1. Login to Azure
az login

# 2. Register required resource providers (one-time)
./scripts/deploy.sh --register-providers

# 3. Clone the official template
git clone https://github.com/microsoft-foundry/foundry-samples.git
```

Expected output from `--register-providers`:

```text
=== Registering required resource providers ===
  Registering Microsoft.KeyVault...
  ...
=== All providers registered ===
```

### 3. Deploy BYO VNET Agent Service

```bash
# Deploy to Sweden Central (Class C subnet, Standard SKU)
./scripts/deploy.sh \
  --region swedencentral \
  --name myagent \
  --resource-group rg-agent-sweden \
  --template-dir foundry-samples/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup

# Deploy to Korea Central (Class C subnet, GlobalStandard SKU)
./scripts/deploy.sh \
  --region koreacentral \
  --name kragent \
  --resource-group rg-agent-korea \
  --model gpt-4o-mini \
  --sku GlobalStandard \
  --template-dir foundry-samples/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup
```

Expected deployment outcome (recorded in Drill 2):

```text
All 16 sub-deployments Succeeded (including CapabilityHost)
VNet: 192.168.0.0/24 (agent-subnet) + 192.168.1.0/24 (pe-subnet)
Private Endpoints: 4/4 Succeeded
Private DNS Zones: 6/6 Configured
```

### 4. Verify DNS and Agent creation from inside the VNet

Before running [`scripts/verify.sh`](scripts/verify.sh) live, note that line `77` keeps a redacted placeholder `--role "<resource-id>"`; pass `Cognitive Services OpenAI Contributor` in your local copy or assign that role to the jumpbox Managed Identity at the Foundry account scope.

```bash
# Deploy jumpbox VM + run end-to-end verification
./scripts/verify.sh \
  --resource-group rg-agent-sweden \
  --vnet-name agent-vnet \
  --account-name <your-account-name>
```

Expected output (recorded in Drill 1):

```text
<your-resource>.cognitiveservices.azure.com -> 192.168.1.8 [PRIVATE]
<your-resource>.openai.azure.com -> 192.168.1.9 [PRIVATE]
Token: OK
Create Agent: HTTP 200
ID: asst_URPw1iZyFgpFGAcECD2ahQVM
ALL TESTS PASSED
```

### 5. Delete and purge resources

```bash
./scripts/cleanup.sh \
  --resource-group rg-agent-sweden \
  --account-name <your-account-name> \
  --region swedencentral
```

Expected tail output:

```text
=== Cleanup complete ===
```

### 6. Private Endpoint hardening, custom RBAC, and Azure Policy (optional)

Follow [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) to disable public access, attach the Private Endpoint, deploy the Windows `10` VM (`0` public IPs) + Azure Bastion, attach the subnet NAT Gateway, and verify from inside the VM over Bastion:

```bash
az network public-ip create \
  --resource-group $RG \
  --name $PIP_NAME \
  --sku Standard \
  --allocation-method Static \
  --location $LOC

az network nat gateway create \
  --resource-group $RG \
  --name $NATGW_NAME \
  --location $LOC \
  --public-ip-addresses $PIP_NAME \
  --idle-timeout 4

az network vnet subnet update \
  --resource-group $RG \
  --vnet-name $VNET \
  --name $SUBNET \
  --nat-gateway $NATGW_NAME
```

Inside the Windows `10` VM (via Bastion), run:

```powershell
nslookup ai.azure.com
Test-NetConnection ai.azure.com -Port 443
```

Expected result: outbound port `443` to `ai.azure.com` succeeds through NAT Gateway, Agents and `gpt-4o` answer in Foundry Portal, and inbound `Test-NetConnection -Port 3389` from the Internet fails.

### If a step stops

| You see | Do |
|---|---|
| `ERROR: --resource-group is required` or `ERROR: --template-dir is required` | pass both `--resource-group <rg>` and `--template-dir <path-to-template-15>` to `./scripts/deploy.sh` |
| `ERROR: --name must be lowercase, no hyphens, max 10 characters` or `not a valid storage account name` | shorten `--name` to at most `10` lowercase letters/digits with no hyphens |
| `WARNING: Need <cap> but only <avail> available!` or silent model deployment failure | check quota with `az cognitiveservices usage list --location <region>`, lower `--capacity`, or switch model/SKU (for example `--model gpt-4o-mini --sku GlobalStandard`) |
| `Provided subnet must be of the proper address space. Please provide a subnet which has address space in the range of 172 or 192.` | use Class B (`172.16.0.0/24`) or Class C (`192.168.0.0/24`), or peer a dedicated `172.16.x.x` VNet with your `10.x.x.x` hub |
| `CapabilityHost` fails due to unregistered providers | run `./scripts/deploy.sh --register-providers` first |
| `Invalid vnet resource ID` or subnet already in use on redeployment | list deleted accounts with `az cognitiveservices account list-deleted -o table` and purge them with `az cognitiveservices account purge --name <name> --resource-group <rg> --location <region>` |
| `401 PermissionDenied` during Agent creation in `verify.sh` | assign `Cognitive Services OpenAI Contributor` at the Foundry account scope (and replace the `--role "<resource-id>"` placeholder on `scripts/verify.sh` line `77` before live runs) |
| `Cannot proceed without token. Check Managed Identity setup.` | confirm system-assigned Managed Identity is enabled on the jumpbox VM and wait for RBAC propagation |
| `InternalServerError` on Project connections with Managed VNET (`18-managed-virtual-network-preview`) | switch to GA BYO VNET official template `15-private-network-standard-agent-setup` |
| HTTP `429` with `Retry-After: 59s` when polling `LIST Agents` | reduce client polling frequency, spread workloads across multiple Projects, and add exponential backoff with jitter |

