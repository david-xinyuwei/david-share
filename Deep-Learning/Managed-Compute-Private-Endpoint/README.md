# Microsoft Foundry Managed Compute: Private Endpoint Validation

[![Foundry](https://img.shields.io/badge/Microsoft%20Foundry-Managed%20Compute-0067b8)](#purpose)
[![Private Link](https://img.shields.io/badge/Azure-Private%20Link-0078d4)](#steps)
[![Measured](https://img.shields.io/badge/connectivity-public%20403%20%7C%20private%20200-2ea44f)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-94%20unittest-0078d4)](docs/TESTING.md)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/managed-compute-private-endpoint-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/managed-compute-private-endpoint-ci.yml)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Can an open model hosted on Microsoft Foundry Managed Compute be isolated so that it is unreachable from the public internet, callable only from the customer's own network, and usable by production workloads? The network control Microsoft provides for this is the parent Foundry resource's public network access setting plus a Private Endpoint. This repository measures the inbound path from a client to a `GlobalManagedCompute` inference endpoint, while documenting the hosting boundary: the model containers run on Microsoft-hosted compute, not in the customer VNet. Throughout the validation, the customer resource group held only the Foundry account, the VNet, the Private Endpoint and its NIC, 3 Private DNS zones, and the disposable Azure Container Instances (ACI) runners ([inventory](evidence/perf/resource-inventory.json)), so pod placement sits on Microsoft's side of the Private Endpoint and is not observable from the customer network; the serving container only answers requests and does not initiate outbound connections of its own.

5 questions this repository tests and answers:

1. Before public network access is disabled, do both an outside public client and an in-VNet private client reach the `GlobalManagedCompute` deployment (`qwen--qwen3-32b`, 1× `H100_80GB`) with HTTP `200`?
2. After `publicNetworkAccess` is set to `Disabled` on the parent Foundry resource, does an authenticated outside request fail with HTTP `403` (`Public access is disabled`) while an in-VNet private-IP ACI request still returns HTTP `200`?
3. After the saved `publicNetworkAccess` setting is restored, does the outside client return to HTTP `200`, and what temporary resources and billing remain?
4. Across concurrencies `1` to `64`, does routing streaming Chat Completions through the Private Endpoint slow down inference compared with the public path?
5. What resources exist inside the customer resource group during and after validation, and where do the Managed Compute model containers run?

Jump to [Results](#results) for the measured numbers, [Architecture, boundary, and production access](#architecture-boundary-and-production-access) for the topology and production layout, [Steps](#steps) to reproduce locally and in Azure, [`docs/reproduction.md`](docs/reproduction.md) for the full ACI procedure and manual restore, [`docs/TESTING.md`](docs/TESTING.md) for the 94 offline checks, or [`docs/exemplar-alignment.md`](docs/exemplar-alignment.md) for the Level 5 audit record.

![Microsoft Foundry Deploy dialog: Deployment type Global Managed Compute, Deployment template dropdown listing GPU SKU templates](images/product-ui/deploy-dialog-managed-compute.png)

What the figure shows: an uncropped screenshot of the Microsoft Foundry model catalog Deploy dialog captured on `2026-09-04` (only a red box around `Deployment template` was added). Deployment type is `Global Managed Compute`, and `Deployment template` fixes the GPU SKU (`NVIDIA A100`, `H100`, `2xA100`, `2xH100`, `AMD MI300X`, `2xMI300X`). The `2026-08-31` run's own deployment identity (`qwen--qwen3-32b`, `H100_80GB`, `Succeeded`) is recorded in [control-plane readback](evidence/raw/control-plane.json); [UI evidence](evidence/ui-evidence.json) carries the image SHA-256 and claim boundary.

5 things to know before you start:

- **Dates, hardware, and runtime:** the connectivity differential ran on `2026-08-31` (`managed-compute-private-link-dedicated-20260831`), and the streaming load test ran on `2026-09-04` (`mcpe-perf-20260904`), both in Azure commercial cloud (`japaneast`) against one `GlobalManagedCompute` deployment (`qwen--qwen3-32b`, 1× `H100_80GB`). Runtime scripts require Python 3.11+ and use only the Python standard library; live runs also require Azure CLI and either an API key or an Entra credential.
- **Classic-only public documentation as of `2026-09-04`:** the public Managed Compute deployment how-to remained classic-only. The `GlobalManagedCompute` behavior here comes from the `2026-08-31` and `2026-09-04` live runs, not from extrapolating classic managed online endpoints.
- **Authentication scope:** the test resource had `disableLocalAuth=true`, so only the Entra bearer-token path was live-measured; API key (`api-key` header) support is implemented in the scripts and unit-tested.
- **Post-run hardening scope:** ETag `If-Match` preconditions in `scripts/set_public_network_access.py` and in-container source SHA-256 hashing in `scripts/submit_private_aci_probe.py` were added after the `2026-08-31` run (`762b6978`) and are unit-tested only (`LIVE_STATUS=NOT_RUN`).
- **Billing and cleanup boundary:** on `2026-08-31`, temporary resources remained (`cleanupStatus=AWAITING_USER`, billing continues); on `2026-09-04`, the Managed Compute deployment was deleted immediately after load-test collection.

## Results

5 results, in the order of the work:

1. [Baseline public access and private preflight both return HTTP 200](#result-1-baseline-public-access-and-private-preflight-both-return-http-200): `qwen--qwen3-32b` (`GlobalManagedCompute`, 1× `H100_80GB`) returned HTTP `200` (`17` total tokens) on both public DNS and private RFC `1918` DNS.
2. [Disabling public network access blocks outside calls with HTTP 403 while private calls stay at HTTP 200](#result-2-disabling-public-network-access-blocks-outside-calls-with-http-403-while-private-calls-stay-at-http-200): the outside request returned HTTP `403` (`Public access is disabled`), while private-IP ACI returned HTTP `200` (`17` total tokens, exit code `0`).
3. [Restoring the saved setting returns outside access to HTTP 200 and records retained resources](#result-3-restoring-the-saved-setting-returns-outside-access-to-http-200-and-records-retained-resources): outside inference returned HTTP `200`, `1` approved Private Endpoint remained, and both ACI runners terminated with exit code `0`.
4. [Private Endpoint streaming load test matches or beats the public path across 1 to 64 concurrent streams](#result-4-private-endpoint-streaming-load-test-matches-or-beats-the-public-path-across-1-to-64-concurrent-streams): across `256` requests per path (`0` failures), private TTFT p50 was `0.21`–`0.39` s vs `0.53`–`0.78` s public, and concurrency `64` reached `2003` vs `1608` tok/s.
5. [Customer resource group holds only Foundry, VNet, Private Endpoint, Private DNS, and disposable ACI runners](#result-5-customer-resource-group-holds-only-foundry-vnet-private-endpoint-private-dns-and-disposable-aci-runners): `1` Foundry account, `1` VNet, `1` Private Endpoint and NIC, and `3` Private DNS zones existed in the customer group, with `0` customer-side model-serving VMs or AKS nodes.

Where they come from: results 1 to 3 come from the dedicated `2026-08-31` five-stage connectivity differential (`managed-compute-private-link-dedicated-20260831`) recorded in [`evidence/connectivity-run.json`](evidence/connectivity-run.json), [`evidence/raw/`](evidence/raw/), [Generated transcript](evidence/cli-transcript.txt), [`evidence/run-contract.json`](evidence/run-contract.json), and [`evidence/provenance.json`](evidence/provenance.json). Result 4 comes from the `2026-09-04` streaming load test (`mcpe-perf-20260904`) on the same deployment in `japaneast`, recorded in [`evidence/perf/load-public.json`](evidence/perf/load-public.json), [`evidence/perf/load-private.json`](evidence/perf/load-private.json), [`evidence/perf/private-submit.json`](evidence/perf/private-submit.json), [`evidence/perf/deployment-before-delete.json`](evidence/perf/deployment-before-delete.json), and [`evidence/perf/deployment-after-delete.json`](evidence/perf/deployment-after-delete.json). Result 5 comes from the `2026-09-04` resource inventory in [`evidence/perf/resource-inventory.json`](evidence/perf/resource-inventory.json). Full ACI commands and manual restore live in [`docs/reproduction.md`](docs/reproduction.md); offline test details live in [`docs/TESTING.md`](docs/TESTING.md); Level 5 exemplar alignment lives in [`docs/exemplar-alignment.md`](docs/exemplar-alignment.md).

### Result 1: Baseline public access and private preflight both return HTTP 200

The five-stage acceptance path is ordered so a broken private path cannot lock out the operator:

| Stage | Client location | Public network access | Required observation |
|---:|---|---|---|
| 1 | Outside the linked VNet | Enabled | Chat Completions `200` |
| 2 | Inside the linked VNet | Enabled | Private DNS plus `200` |
| 3 | Outside the linked VNet | Disabled | `403` with `Public access is disabled` |
| 4 | Inside the linked VNet | Disabled | Private DNS plus `200` |
| 5 | Outside the linked VNet | Restored | `200` when the saved state was `Enabled` |

On `2026-08-31`, stages 1 and 2 verified that the `GlobalManagedCompute` deployment (`qwen--qwen3-32b`, `H100_80GB`, `Succeeded`) answered `POST /openai/v1/chat/completions` with HTTP `200`, `object=chat.completion`, `1` choice, and `17` total tokens (`13` prompt + `4` completion) from outside the VNet (`05:52:07Z`) and from private-IP ACI inside the linked VNet (`05:53:43Z`, RFC `1918` DNS, exit code `0`).

| Capability | Measured observation | Evidence |
|---|---|---|
| Global Managed Compute was the tested deployment type | The control-plane readback recorded `qwen--qwen3-32b`, `GlobalManagedCompute`, `Succeeded`, and `H100_80GB` | [Control-plane readback](evidence/raw/control-plane.json) |
| Public access enforcement applied to a request addressed to the Managed Compute deployment | Authenticated request outside the VNet returned `403` with `Public access is disabled`; the rejection is an account-boundary result, not proof of where inside the route it was produced | [Run evidence](evidence/connectivity-run.json) |
| Private Endpoint carried a real inference request | The same probe source ran in private-IP ACI, resolved to a private (RFC 1918) address, and returned Chat Completions `200` before and after public network access was disabled; Private Endpoint use is inferred from the private DNS class, not from an address match against the Private Endpoint NIC | [Generated code transcript](evidence/cli-transcript.txt) |
| Safe post-test network state | Public access was restored, public inference returned `200`, and both private ACI probes terminated with exit code `0` | [Post-test record](evidence/raw/post-test-state.json) |
| Resource and billing boundary | Temporary resources remain because cleanup was not authorized; billing continues while Managed Compute remains deployed | [Post-test record](evidence/raw/post-test-state.json) |

Only the parent Foundry resource's `*.services.ai.azure.com` route was tested. The `2026-08-31` run does not show whether the Managed Compute deployment exposes any other inbound hostname. A `403` proves rejection at the account boundary; it does not locate the rejection inside the Managed Compute route.

### Result 2: Disabling public network access blocks outside calls with HTTP 403 while private calls stay at HTTP 200

The `2026-08-31` test kept the Foundry account, deployment, endpoint, credential, and request payload fixed (`prompt="Reply with exactly OK."`, `max_tokens=4`, `temperature=0`). Only the caller network path and the parent account's public-network-access setting changed. Authentication in the `2026-08-31` run used an Entra bearer token because the test resource had key access disabled (`disableLocalAuth=true`). Foundry resources accept either an API key in the `api-key` header or an Entra token; the scripts support both, and public network access is a resource-level network setting that does not depend on which credential the client presents. Only the Entra path was live-measured.

Run ID: `managed-compute-private-link-dedicated-20260831` · Date: `2026-08-31` · Scope: single-run inbound connectivity differential.

| Scenario | DNS | Authenticated HTTP result | Status | Evidence |
|---|---|---:|---|---|
| Client outside VNet, public access enabled | Public address | `200` — real Chat Completions response | PASS | [`public-baseline.json`](evidence/raw/public-baseline.json) |
| Private-IP ACI in linked VNet, public access enabled | Private address | `200` — pre-disable safety check | PASS | [`private-preflight.json`](evidence/raw/private-preflight.json) |
| Client outside VNet, public access disabled | Public address | `403` — public access disabled | PASS | [`public-blocked.json`](evidence/raw/public-blocked.json) |
| Private-IP ACI in linked VNet, public access disabled | Private address | `200` — real Chat Completions response | PASS | [`private-success.json`](evidence/raw/private-success.json) |
| Client outside VNet, public access restored | Public address | `200` — same model endpoint responded; choice content was not retained | PASS | [`public-restored.json`](evidence/raw/public-restored.json) |

Excerpt from [Generated transcript](evidence/cli-transcript.txt) (stages 3 and 4):

```text
[3/5] OUTSIDE_VNET_PNA_DISABLED
OBSERVED_AT_UTC=2026-08-31T06:06:03.530809+00:00
DNS_CLASS=public
HTTP_STATUS=403
ERROR_CATEGORY=public-access-disabled
NETWORK_POLICY_BLOCKED=true
RESULT=PASS

[4/5] INSIDE_LINKED_VNET_PNA_DISABLED
OBSERVED_AT_UTC=2026-08-31T06:07:39.938843+00:00
DNS_CLASS=private
HTTP_STATUS=200
RESPONSE_OBJECT=chat.completion
RESPONSE_MODEL=qwen--qwen3-32b
TOKENS=prompt:13 completion:4 total:17
RUNNER_EXIT_CODE=0
RESULT=PASS
```

The private runner was Azure Container Instances (ACI) with a private IP in a linked VNet workload subnet. It sent HTTPS to the privately resolved address; it was **not Azure Bastion**. Both ACI probes ran the same `probe_endpoint.py` source hash (`d2d99524…`) and exited with code `0`. Generated content and resolved addresses are omitted; request IDs are represented only as SHA-256 digests. Probe timestamps establish order, not a latency distribution.

### Result 3: Restoring the saved setting returns outside access to HTTP 200 and records retained resources

At `06:12:14Z` on `2026-08-31`, restoring `publicNetworkAccess` to its saved `Enabled` state returned the outside client to HTTP `200` (`qwen--qwen3-32b`, `17` total tokens, [`public-restored.json`](evidence/raw/public-restored.json)). At `06:19:54Z`, the post-test management read ([`post-test-state.json`](evidence/raw/post-test-state.json)) confirmed:

- `parentProvisioningState=Succeeded`, `parentPublicNetworkAccess=Enabled`, `approvedAccountPrivateEndpointConnectionCount=1`.
- `managedComputeProvisioningState=Succeeded`, `managedComputeSku=GlobalManagedCompute`, `managedComputeCapacity=1`, `acceleratorType=H100_80GB`.
- Both ACI container groups reached `Terminated` with exit code `0`.
- `temporaryResourcesRetained=true`, `cleanupStatus=AWAITING_USER`, and `billingContinues=true`: temporary resources remain until cleanup is explicitly authorized, and billing continues while Managed Compute stays deployed.

### Result 4: Private Endpoint streaming load test matches or beats the public path across 1 to 64 concurrent streams

Run ID: `mcpe-perf-20260904` · Date: `2026-09-04` · Same deployment (`GlobalManagedCompute`, 1× `H100_80GB`, `Qwen3-32B`), same fixed prompt (`332` prompt tokens), `max_tokens=256`, `stream=true`, `temperature=0`, one Entra token. Only the client location changed: the public run came from a workstation outside the VNet; the private run came from a private-IP ACI in the linked VNet. Both ran the same `load_test_endpoint.py` bytes (SHA-256 `479d03d4…`). `256` requests per path, `0` failures on either path.

| Concurrency | TTFT p50 public → private (s) | TTFT p95 public → private (s) | E2E p50 public → private (s) | Aggregate output tok/s public → private |
|---:|---|---|---|---|
| 1 | 0.53 → 0.39 | 0.70 → 0.41 | 6.80 → 6.66 | 37 → 39 |
| 4 | 0.55 → 0.21 | 0.88 → 0.43 | 6.90 → 6.56 | 140 → 153 |
| 8 | 0.59 → 0.24 | 0.65 → 0.28 | 7.01 → 6.63 | 276 → 304 |
| 16 | 0.66 → 0.23 | 0.83 → 0.55 | 7.06 → 6.64 | 530 → 578 |
| 32 | 0.70 → 0.24 | 1.04 → 0.30 | 7.36 → 6.89 | 957 → 1126 |
| 64 | 0.78 → 0.26 | 1.06 → 0.36 | 7.86 → 7.43 | 1608 → 2003 |

What the `2026-09-04` load test does and does not show:

- The Private Endpoint path was **not slower**. TTFT p50 dropped from `0.53`–`0.78` s to `0.21`–`0.39` s and p95 tightened at every level; the difference is consistent with the ACI sitting in the same region as the deployment (`japaneast`) while the workstation crossed the public internet from another country. It is a same-region-vs-remote-client effect, not a Private Link speed-up.
- Per-request decode speed was identical on both paths (about `41` tok/s at concurrency `1`, about `36` tok/s at `64`): the model, not the network, sets that number.
- Aggregate throughput scaled almost linearly to `64` concurrent streams (about `2003` tok/s on 1 `H100`) with `0` `429` or `5xx` responses; the saturation point is above `64` and was not measured.
- Single run, one prompt shape, one credential. Treat the numbers as 1 measurement, not a distribution. Raw per-request records: [`load-public.json`](evidence/perf/load-public.json), [`load-private.json`](evidence/perf/load-private.json), and private runner submit receipt [`private-submit.json`](evidence/perf/private-submit.json) (the raw ACI stdout log was not checked into git; `load-private.json` holds the reassembled per-request records). The deployment was deleted immediately after collection ([before](evidence/perf/deployment-before-delete.json) / [after](evidence/perf/deployment-after-delete.json) readbacks).

### Result 5: Customer resource group holds only Foundry, VNet, Private Endpoint, Private DNS, and disposable ACI runners

The `2026-09-04T02:30Z` resource inventory ([`evidence/perf/resource-inventory.json`](evidence/perf/resource-inventory.json)) recorded `1` Foundry account, `1` Foundry project, `1` VNet, `1` Private Endpoint, `1` network interface (the Private Endpoint NIC), `3` Private DNS zones, and `3` Private DNS VNet links, plus during the runs `1` `managedComputeDeployments` resource and disposable ACI runners (`2` probe runners on `2026-08-31` and `2` load-test runners on `2026-09-04`). `0` customer VMs, AKS clusters, or model-pod network interfaces ever existed in the VNet: Managed Compute model containers run on Microsoft-hosted compute outside the customer subscription.

### Evidence and provenance

| Asset | Purpose |
|---|---|
| [`evidence/connectivity-run.json`](evidence/connectivity-run.json) | Sanitized control-plane and public/private data-plane observations |
| [Generated transcript](evidence/cli-transcript.txt) | Derived direct-reading view of the authenticated Python `200`/`200`/`403`/`200`/`200` observations |
| [`evidence/raw/`](evidence/raw/) | Sanitized source observations from which the connectivity result is generated; scenario files hold only probe- or launcher-emitted fields |
| [`evidence/run-contract.json`](evidence/run-contract.json) | Frozen question, acceptance conditions, and changed variable |
| [`evidence/provenance.json`](evidence/provenance.json) | Public/private evidence boundary, time basis, runner method, and retained-resource state |
| [`evidence/ui-evidence.json`](evidence/ui-evidence.json) | Image hashes, redactions, and per-image claim boundaries |
| [`evidence/translator-back-translation.json`](evidence/translator-back-translation.json) | Live `2026-09-04` Azure AI Translator Chinese-to-English back-translation, baseline snapshot hashes ([`evidence/translator-source/`](evidence/translator-source/)), metered usage, and numeric-drift result |
| [`evidence/source-lock.json`](evidence/source-lock.json) | Official URLs and immutable documentation commits |
| [`evidence/rule-results.json`](evidence/rule-results.json) | Generated Level 5 rule-by-rule result |

The files under `evidence/raw/` are the earliest public-safe sanitized observations, not byte-for-byte Azure logs. Their hashes and the repository validator detect drift inside this repository; they do not independently authenticate the withheld private source. Fingerprints marked `derived-post-run` were derived after the run; they are not probe output. [Provenance](evidence/provenance.json) records how to retrieve the exact `762b6978` probe bytes.

| Evidence class | Assets | What it can support |
|---|---|---|
| `LOCAL_MEASUREMENT` | `evidence/raw/*.json`, product UI image | The recorded five-stage behavior and tested object |
| `DERIVED` | `connectivity-run.json`, generated transcript, rule results | Internal consistency, lineage, and direct reading; not independent source authentication |
| `SOURCE_FACT` | `source-lock.json` | Official Private Endpoint, DNS, and Foundry configuration behavior at the pinned source commits |

Quality status: `ESSENCE_STATUS=PASS`; the `2026-08-31` recorded run has `REPRO_STATUS=PASS`. Post-run ETag and in-container hash hardening remain `LIVE_STATUS=NOT_RUN` and are claimed only as unit-tested code.

The Chinese README is native-authored and independently reviewed. Live Azure AI Translator back-translation was run on `2026-09-04` against the pre-refactor baseline preserved verbatim in [`evidence/translator-source/`](evidence/translator-source/) (`2` HTTP `200` calls, hashed request IDs, `177` units, `0` semantic numeric drift). The refactored `README.md` and `README-CN.md` were not re-sent to live Azure AI Translator; `scripts/azure_translator_backtranslate.py --check` verifies both the immutable `2026-09-04` baseline receipt and `0` numeric drift between the current `README.md` and `README-CN.md`.

### Official sources

- [Configure network isolation for Microsoft Foundry](https://learn.microsoft.com/azure/foundry/how-to/configure-private-link)
- [Azure Private Endpoint DNS integration scenarios](https://learn.microsoft.com/azure/private-link/private-endpoint-dns-integration)
- [Azure DNS Private Resolver overview](https://learn.microsoft.com/azure/dns/dns-private-resolver-overview)
- [Hub-spoke network topology in Azure](https://learn.microsoft.com/azure/architecture/networking/architecture/hub-spoke)
- [Azure OpenAI REST API reference: authentication](https://learn.microsoft.com/azure/foundry/openai/reference#authentication)
- [Disable local authentication in Foundry Tools](https://learn.microsoft.com/azure/ai-services/disable-local-auth)
- [Azure AI Translator Translate method](https://learn.microsoft.com/azure/ai-services/translator/text-translation/reference/v3/translate)
- [Azure AI Translator authentication](https://learn.microsoft.com/azure/ai-services/translator/text-translation/reference/authentication)
- [Microsoft Foundry Models overview](https://learn.microsoft.com/azure/foundry/concepts/foundry-models-overview)
- [Create a Private Endpoint with Azure CLI](https://learn.microsoft.com/azure/private-link/create-private-endpoint-cli)

As of `2026-09-04`, the public Managed Compute deployment how-to is marked classic-only. This repository therefore does not infer `GlobalManagedCompute` behavior from classic managed online endpoints; the central claim comes from the recorded `2026-08-31` live differential.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | Local workstation, Python 3.13 | under 7 seconds for the 94 tests | no Azure charge |
| Private Endpoint and 3 Private DNS zones (step 3) | Azure, customer resource group, deployed from the control runner | not recorded | not priced: the price list has no Private Endpoint or Private DNS prices |
| Managed Compute deployment (`qwen--qwen3-32b`), from creation to deletion | Microsoft-hosted `GlobalManagedCompute`, 1 × `H100_80GB`; VM size not recorded | 92.6 to 93.0 h: created at `2026-08-31T05:31:24Z`, still `Succeeded` at `2026-09-04T02:07Z`, gone in the `2026-09-04T02:30Z` inventory | no price: the records name the GPU (`H100_80GB`), not the VM size |
| Five-stage connectivity check (steps 4 to 8) on `2026-08-31` | Client outside the test VNet (stages 1, 3, 5) and private-IP ACI in the linked VNet (stages 2, 4) | 20 min 7 s from the stage 1 probe (`05:52:07Z`) to the stage 5 probe (`06:12:14Z`) | not priced: ACI is not in the price list, and the outside client is not recorded |
| Streaming load test, public path, on `2026-09-04` | Workstation outside the VNet | 2 min 43 s from the first request (`02:00:07Z`) to the end of the last level (`02:02:50Z`); the 6 concurrency levels took 137.8 s of it | no Azure charge for the workstation |
| Streaming load test, private path, on `2026-09-04` | Private-IP ACI (`mcr.microsoft.com/azure-cli:2.77.0`) in the linked VNet | 2 min 30 s from the first request (`02:03:33Z`) to the end of the last level (`02:06:03Z`); the 6 concurrency levels took 124.6 s of it | not priced: ACI is not in the price list |

Where these come from: the deployment row comes from `createdAt`, `readAtUtc` and `provisioningState` in [`evidence/perf/deployment-before-delete.json`](evidence/perf/deployment-before-delete.json) and from `capturedAtUtc` in [`evidence/perf/resource-inventory.json`](evidence/perf/resource-inventory.json), which was read after the deletion; the time from the deployment request to `Succeeded` is not recorded. The five-stage row comes from the `observedAtUtc` values in [`evidence/raw/`](evidence/raw/), also listed in the [Generated transcript](evidence/cli-transcript.txt). The load-test rows come from the first `startedAtUtc`, `capturedAtUtc` and the per-level `wallSeconds` in [`evidence/perf/load-public.json`](evidence/perf/load-public.json) and [`evidence/perf/load-private.json`](evidence/perf/load-private.json); the other 25 s in each row match the 5 pauses of 5 s that [`load_test_endpoint.py`](scripts/load_test_endpoint.py) makes between levels by default (`--cooldown-seconds`), and ACI start-up and log collection are not included. The offline-test row comes from one local run of `python -m unittest discover -s tests`, which printed `Ran 94 tests in 6.472s`. Billing continues while Managed Compute stays deployed ([post-test record](evidence/raw/post-test-state.json)), so the deployment row is the billed window. No row is priced: the price list used here (Azure Retail Prices API, Linux pay-as-you-go, read `2026-12-08`) holds GPU VM sizes only, the records give no VM size for the deployment, and Private Endpoint, Private DNS, ACI, storage and network charges are not in it. The Azure bill for these runs was not read.

## Architecture, boundary, and production access

### Responsibility boundary

| Microsoft Foundry and Azure provide | You provide and verify |
|---|---|
| A `GlobalManagedCompute` deployment and its parent Foundry resource | A dedicated non-production Foundry resource; all child projects must be disposable test assets |
| The parent resource's public network access setting | Contributor on the Foundry resource; save and read back the exact prior setting |
| Private Endpoint connection group `account` | A Private Endpoint subnet, Network Contributor, and an `Approved`/`Succeeded` connection |
| Private DNS zone integration | The required zones, VNet links or DNS forwarding, and a client that resolves the endpoint to a private address |
| Data-plane authentication: API key (`api-key` header) or Entra token (`Authorization: Bearer`) | One credential used for every stage; if the resource has `disableLocalAuth=true`, only Entra works |
| Azure Container Instances (ACI), when used as the probe runner | A delegated workload subnet, credential delivery through ARM `secureValue`, evidence capture, and an explicit cleanup owner |

**Benefit:** the model URL and deployment do not change when public access is disabled. **Trade-off:** every client needs both a route to the VNet and DNS that returns the Private Endpoint address. Networking belongs to the parent Foundry resource, not to the individual Managed Compute deployment dialog.

### Traffic paths

```mermaid
flowchart LR
    OUT[Client outside VNet] -->|Public DNS| PUB[Foundry public endpoint]
    PUB -->|publicNetworkAccess=Disabled| DENY[403 blocked]
    IN[Private-IP ACI, not Bastion] -->|Private DNS + HTTPS| PE[Private Endpoint]
    PE --> ACCOUNT[Foundry account boundary]
    ACCOUNT --> ROUTE[GlobalManagedCompute route]
    ROUTE --> OK[200 inference response]

    style DENY fill:#fde7e9,stroke:#a4262c
    style OK fill:#dff6dd,stroke:#107c10
```

*Original explanatory diagram based on the `2026-08-31` measured differential and [Microsoft's Foundry network-isolation documentation](https://learn.microsoft.com/azure/foundry/how-to/configure-private-link). It shows client ingress only. The `403` is placed at the account boundary because the evidence cannot locate it deeper in the route.*

### Test topology

```mermaid
flowchart LR
    subgraph VNET[Customer VNet]
        direction TB
        subgraph RUNNER[Workload subnet, delegated to ACI]
            ACI[ACI container group<br/>azure-cli image, python3<br/>probe / load-test script<br/>private IP only]
        end
        subgraph PESUB[Private Endpoint subnet]
            NIC[Private Endpoint NIC<br/>private IP]
        end
        DNS[3 linked Private DNS zones<br/>privatelink.cognitiveservices.azure.com<br/>privatelink.openai.azure.com<br/>privatelink.services.ai.azure.com]
    end
    subgraph MS[Microsoft-hosted, not visible to customer]
        ACCT[Foundry account<br/>publicNetworkAccess=Disabled]
        MC[Managed Compute deployment<br/>OpenAI-compatible Chat Completions API]
    end
    ACI -->|1 resolve account FQDN| DNS
    DNS -->|2 returns Private Endpoint IP| ACI
    ACI -->|3 HTTPS 443| NIC
    NIC -->|4 Private Link| ACCT
    ACCT -->|5 routes to deployment| MC
```

The ACI container group is the client, not the model. It runs `mcr.microsoft.com/azure-cli:2.77.0` (which ships `python3`), receives the probe or load-test source as a base64 argument, hashes the bytes it executes, and exits when the request finishes (`restartPolicy: Never`). It has only a private IP in a subnet delegated to `Microsoft.ContainerInstance/containerGroups`; the Private Endpoint lives in a separate, non-delegated subnet. Nothing joins the two except DNS: the linked zones resolve the account hostname to the Private Endpoint address, so the request never leaves the VNet. The model container receives requests and streams tokens back on the same connection; it does not open connections of its own.

### How the validation works

| Layer | Actual implementation | Pass condition | Evidence boundary |
|---|---|---|---|
| DNS | [`resolve_addresses`](scripts/probe_endpoint.py) resolves the endpoint; [`classify_addresses`](scripts/probe_endpoint.py) classifies every result as public, private, or mixed | The in-VNet client reports `dnsClass=private` | The retained `2026-08-31` run did not compare the resolved address with the Private Endpoint NIC |
| Data plane | [`run_probe`](scripts/probe_endpoint.py) sends 1 Chat Completions request with an API key or an Entra token | `200` requires `object=chat.completion` and at least 1 choice; `403` requires the public-access-disabled error category | A network `403` is not interchangeable with an RBAC `403` |
| Control plane | [`change_public_network_access`](scripts/set_public_network_access.py) saves, changes, reads back, and restores the parent resource setting | The requested setting and `Succeeded` state are read back | ETag guards were added after the `2026-08-31` run and have unit tests but no live measurement |

### How customers reach the Private Endpoint

The client type is not the deciding factor. A VM, container, Kubernetes pod, or on-premises application can call the same model URL when it has a route to the VNet and DNS resolves that URL to the Private Endpoint address.

| Client location | Network path | DNS requirement |
|---|---|---|
| VM, ACI, or Kubernetes workload in the same or a peered VNet | VNet routing or peering | Link the same Foundry Private DNS zones to every client VNet, or use the organization's DNS resolver |
| On-premises application | ExpressRoute or site-to-site VPN | Conditionally forward the Foundry service zone to an Azure DNS Private Resolver inbound endpoint or an Azure DNS forwarder |
| Developer workstation | Point-to-site VPN, or a VM reached through Azure Bastion | Use the VPN/resolver DNS path; a Bastion VM is a development option, not a requirement |

See [Azure Private Endpoint DNS integration scenarios](https://learn.microsoft.com/azure/private-link/private-endpoint-dns-integration) and [Azure DNS Private Resolver](https://learn.microsoft.com/azure/dns/dns-private-resolver-overview). The ACI in this repository is a disposable validation runner, not a prescribed production client.

### Recommended production access configuration

This recommendation is derived from the official documents linked below and from the `2026-08-31` measured differential; it was not itself measured live.

| Layer | Recommended configuration | Why |
|---|---|---|
| Foundry resource | Keep `publicNetworkAccess=Disabled`; do not rely on the selected-networks IP allowlist as the production path | The measured `403` is produced by this setting; an IP allowlist reintroduces a public path |
| Private Endpoint placement | 1 Private Endpoint per Foundry resource in the hub VNet (or a shared-services spoke) of a hub-spoke topology | Every peered spoke reaches it; no per-application Private Endpoint is needed unless segmentation policy requires one |
| Application VNets | Connect through VNet peering to the hub; production clients are the workloads that already live there (AKS, App Service with VNet integration, Functions, VMs) | Peering is the routing path; the client type does not matter |
| DNS inside Azure | Link the 3 Foundry Private DNS zones (`privatelink.cognitiveservices.azure.com`, `privatelink.openai.azure.com`, `privatelink.services.ai.azure.com`) to the hub; point spokes at central DNS (Azure DNS Private Resolver inbound endpoint or your DNS forwarder) or link the same zones to each spoke | The model URL must resolve to the Private Endpoint address from every client |
| On-premises | ExpressRoute private peering or site-to-site VPN into the hub; conditionally forward the 3 zones to the Private Resolver inbound endpoint | On-premises resolvers cannot see Azure Private DNS zones directly |
| Developers and operators | Point-to-site VPN into the hub, or a jump VM reached through Azure Bastion | Bastion is for people, not for application traffic |
| Credential | API key stored in Azure Key Vault and rotated, or a managed identity with the inference role; pick by your key-management policy | Both are supported by the endpoint; network isolation does not depend on the choice |
| Change control | Run [`probe_endpoint.py`](scripts/probe_endpoint.py) from a spoke before and after every network or DNS change | Stage 2 before Stage 3 is what prevents a lockout |

Azure Container Instances and Azure Bastion appear in this repository only as validation and operator tools; neither is the production data path. References: [Hub-spoke network topology](https://learn.microsoft.com/azure/architecture/networking/architecture/hub-spoke), [Private Endpoint DNS integration](https://learn.microsoft.com/azure/private-link/private-endpoint-dns-integration), [Azure DNS Private Resolver](https://learn.microsoft.com/azure/dns/dns-private-resolver-overview), [Azure OpenAI authentication](https://learn.microsoft.com/azure/foundry/openai/reference#authentication), [Disable local authentication](https://learn.microsoft.com/azure/ai-services/disable-local-auth).

### Common misunderstandings

| Misunderstanding | What the code and evidence show |
|---|---|
| “Private Endpoint creates a private copy of the model.” | The deployment and URL stay fixed; the parent Foundry resource changes which network path may reach it. |
| “Private DNS proves the Managed Compute pods are in my VNet.” | The probe proves only that the client resolved a private address and received a valid response. Pod placement is outside scope. |
| “ACI is required to use the model privately.” | ACI was the measured runner. Any client with private routing, private DNS, and a valid credential (API key or Entra identity) can use the endpoint. |

### Executable assets

| Path | Contract |
|---|---|
| [`infra/main.bicep`](infra/main.bicep) | Connects an existing PE subnet to group `account`; either creates and links all 3 Foundry Private DNS zones or consumes a complete customer-managed zone-ID object |
| [`scripts/probe_endpoint.py`](scripts/probe_endpoint.py) | Sends the same request with an API key or an Entra token and asserts DNS class plus HTTP status without printing the credential |
| [`scripts/submit_private_aci_probe.py`](scripts/submit_private_aci_probe.py) | Runs the exact probe source in a private-IP ACI; the container hashes the bytes it executes; the API key or Entra token is injected only as an ARM `secureValue`; an existing name is never updated |
| [`scripts/set_public_network_access.py`](scripts/set_public_network_access.py) | Fails closed unless an Approved PE exists before disabling public access; ETag preconditions reject concurrent account changes (added after the `2026-08-31` run; unit-tested, no live measurement) |
| [`scripts/load_test_endpoint.py`](scripts/load_test_endpoint.py) | Streaming load test at fixed concurrency levels: TTFT, end-to-end, per-request and aggregate output tok/s; generated text is discarded, results are emitted as short marker lines so ACI log retention keeps them |
| [`scripts/submit_private_aci_load_test.py`](scripts/submit_private_aci_load_test.py) | Runs the exact load-test bytes in a private-IP ACI; `--collect-log` reassembles a saved container log into the result JSON |
| [`scripts/azure_translator_backtranslate.py`](scripts/azure_translator_backtranslate.py) | Calls Azure AI Translator for Chinese-to-English back-translation; the key is read only from the process environment, while `--check` validates committed evidence and current README numeric parity without credentials |
| [`tests/`](tests/) | 94 offline tests covering CLI entry points, response semantics, zero-PATCH refusal matrix, saved-state restore, raw evidence mutations, and Rule Catalog mutations ([`docs/TESTING.md`](docs/TESTING.md)) |
| [`evidence/`](evidence/) | Sanitized run contract, measurements, source lock, UI hashes, Translator baseline snapshot, and Level 5 rule results |

## Steps

Run the offline checks locally first, then execute the live Private Endpoint and five-stage connectivity steps in **Bash** against a dedicated non-production Foundry resource:

| Order | Where | What | Command | Takes about |
|---:|---|---|---|---|
| 1 | Local workstation | Clone subtree and run all 94 offline tests and repo gates | `python -m unittest discover -s tests -v` | not recorded |
| 2 | Control runner (Bash + Azure CLI) | Lock the target Azure subscription | `az account set --subscription "<subscription-id>"` | not recorded |
| 3 | Control runner (Bash + Azure CLI) | Preview and deploy Private Endpoint plus 3 Private DNS zones | `az deployment group create --template-file infra/main.bicep ...` | not recorded |
| 4 | Inside linked VNet | Prove private DNS and HTTP `200` before disabling public access | `python scripts/probe_endpoint.py --expect-dns private --expect-http 200 ...` | not recorded |
| 5 | Control runner | Save prior state and disable parent `publicNetworkAccess` | `python scripts/set_public_network_access.py --state Disabled ...` | not recorded |
| 6 | Outside linked VNet | Prove authenticated public calls return HTTP `403` | `python scripts/probe_endpoint.py --expect-dns public --expect-http 403 ...` | not recorded |
| 7 | Inside linked VNet | Prove private-path calls still return HTTP `200` | `python scripts/probe_endpoint.py --expect-dns private --expect-http 200 ...` | not recorded |
| 8 | Control runner & outside VNet | Restore saved prior state and confirm public HTTP `200` | `python scripts/set_public_network_access.py --restore-state-from pna-before.json` | not recorded |

**Prerequisites.**

- **Software:** Python 3.11+ (runtime scripts use only the Python standard library), Bash, and Azure CLI on the control runner; make this repository available on every probe runner.
- **Azure environment:** a dedicated non-production Foundry resource in Azure commercial cloud whose child projects are all disposable test assets, with an existing `GlobalManagedCompute` deployment and an existing VNet with a Private Endpoint subnet (plus a separate subnet delegated to `Microsoft.ContainerInstance/containerGroups` if using ACI).
- **Permissions and credentials:** Contributor on the parent Foundry resource, Network Contributor on the target VNet/subnet, and Private DNS Zone Contributor (or equivalent) where DNS zones are created; one credential (`AZURE_AI_API_KEY` or `AZURE_ACCESS_TOKEN` / Azure CLI Entra token) held constant across every stage.

| Variable or parameter | Purpose |
|---|---|
| `AZURE_AI_API_KEY` | Optional Foundry resource API key (`api-key` header); takes precedence when set |
| `AZURE_ACCESS_TOKEN` | Optional Microsoft Entra bearer token for `https://cognitiveservices.azure.com/`; falls back to Azure CLI when unset |
| `FOUNDRY_ACCOUNT_ID` | Full ARM resource ID of the dedicated non-production Foundry account |
| `PE_SUBNET_ID` | Full ARM resource ID of the existing Private Endpoint subnet (VNet ID and region derive from this) |
| `EXISTING_DNS_ZONE_IDS` | Optional complete JSON object (`cognitiveservices`, `openai`, `servicesAi`) for enterprise central DNS mode |

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
git -C david-share sparse-checkout set Deep-Learning/Managed-Compute-Private-Endpoint
cd david-share/Deep-Learning/Managed-Compute-Private-Endpoint
```

No Azure credentials, GPU, or live endpoint are required for the 6 offline checks (see [`docs/TESTING.md`](docs/TESTING.md) for what each test class asserts):

```bash
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/build_evidence.py --check
python scripts/azure_translator_backtranslate.py --check
python scripts/validate_repo.py --public-content-only
python scripts/validate_repo.py
```

Expected end of output:

```text
Ran 94 tests in ...

OK
CONNECTIVITY_EVIDENCE_SYNC=PASS
CLI_EVIDENCE_SYNC=PASS
AZURE_TRANSLATOR_BACK_TRANSLATION=PASS
PUBLIC_CONTENT_AUDIT=PASS
REPO_VALIDATION=PASS
```

### 2. Confirm subscription and deploy the Private Endpoint

Confirm the intended Azure account (no resource side effects):

```bash
az account set --subscription "<subscription-id>"
az account show --query "{subscription:id,tenant:tenantId,user:user.name}" --output json
```

Set the parent account and existing Private Endpoint subnet IDs. The Bicep template derives the VNet from the subnet ID, preventing a PE/DNS-link VNet mismatch. Preview the change first:

```bash
FOUNDRY_ACCOUNT_ID="/subscriptions/<subscription-id>/resourceGroups/<resource-group>/providers/Microsoft.CognitiveServices/accounts/<foundry-account>"
PE_SUBNET_ID="/subscriptions/<subscription-id>/resourceGroups/<network-resource-group>/providers/Microsoft.Network/virtualNetworks/<vnet>/subnets/<private-endpoint-subnet>"
VNET_ID="${PE_SUBNET_ID%/subnets/*}"
CURRENT_SUBSCRIPTION_ID="$(az account show --query id --output tsv)"
PE_SUBSCRIPTION_ID="${PE_SUBNET_ID#/subscriptions/}"
PE_SUBSCRIPTION_ID="${PE_SUBSCRIPTION_ID%%/*}"
PRIVATE_ENDPOINT_LOCATION="$(az network vnet show --ids "$VNET_ID" --query location --output tsv)"
test "$PE_SUBSCRIPTION_ID" = "$CURRENT_SUBSCRIPTION_ID" || { echo "Private Endpoint and VNet must use the same subscription." >&2; exit 1; }
test -n "$PRIVATE_ENDPOINT_LOCATION" || { echo "Unable to read the VNet region." >&2; exit 1; }

az deployment group what-if \
  --resource-group "<resource-group>" \
  --template-file infra/main.bicep \
  --parameters \
      foundryAccountResourceId="$FOUNDRY_ACCOUNT_ID" \
      privateEndpointSubnetResourceId="$PE_SUBNET_ID" \
      privateEndpointLocation="$PRIVATE_ENDPOINT_LOCATION"
```

After reviewing the what-if output, deploy the Private Endpoint and 3 supported Foundry Private DNS zones. In the default mode below, the deployment owns the 3 zones and their VNet links:

```bash
az deployment group create \
  --resource-group "<resource-group>" \
  --template-file infra/main.bicep \
  --parameters \
      foundryAccountResourceId="$FOUNDRY_ACCOUNT_ID" \
      privateEndpointSubnetResourceId="$PE_SUBNET_ID" \
      privateEndpointLocation="$PRIVATE_ENDPOINT_LOCATION"
```

For enterprise central DNS, pass the complete typed `existingPrivateDnsZoneResourceIds` object with the 3 keys `cognitiveservices`, `openai`, and `servicesAi`. In that mode the template does not create zones or VNet links; the DNS owner must pre-link the zones or provide custom DNS forwarding, and the private probe is the acceptance check. See [central DNS mode](docs/reproduction.md#central-dns-mode).

### 3. Run the five-stage connectivity check

From a client inside the linked VNet, prove private DNS and inference before disabling public access (this pre-disable `200` is both a fail-closed safety gate and stage 2 of the five-stage run):

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns private \
  --expect-http 200 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output private-probe.json
```

Expected key fields in `private-probe.json`:

```text
"dnsClass": "private"
"httpStatus": 200
"object": "chat.completion"
"passed": true
```

Only after that passes, disable public access and save the exact prior state:

```bash
python scripts/set_public_network_access.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --account-name "<foundry-account>" \
  --state Disabled \
  --confirm-dedicated-test-account \
  --private-probe-evidence private-probe.json \
  --save-prior-state pna-before.json
```

Keep `pna-before.json` on the trusted control runner and do not commit or edit it. The current script marks the receipt `applied` only after Azure read-back confirms `Disabled`, records the account ETag before and after disable, sends both PATCH operations with `If-Match`, and refuses to restore from an incomplete receipt or after the account ETag has changed. The `2026-08-31` run executed the earlier `762b6978` version without ETag preconditions; ETag enforcement has unit tests but no live measurement here. If the receipt is stuck at `prepared` or an unrelated account change moved the ETag, use [manual restore](docs/reproduction.md#manual-restore). The receipt prevents accidental misuse; Azure RBAC remains authoritative.

From outside the linked VNet, prove that the authenticated public request is blocked specifically by the network policy:

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns public \
  --expect-http 403 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output public-blocked-probe.json
```

From the workload runner inside the linked VNet, repeat the same request after public network access is disabled:

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns private \
  --expect-http 200 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output private-after-disable-probe.json
```

Restore the value captured before the test; do not hard-code `Enabled`:

```bash
python scripts/set_public_network_access.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --account-name "<foundry-account>" \
  --restore-state-from pna-before.json
```

If `pna-before.json` records `priorState: Enabled`, prove the restored public path with the same request:

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns public \
  --expect-http 200 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output public-restored-probe.json
```

Done-when: the parent Foundry resource equals its saved prior public network access state; when that state was `Enabled`, the final public probe returns a valid Chat Completions `200`, and when it was `Disabled`, the private path remains `200` while the public route remains `403`. See [`docs/reproduction.md`](docs/reproduction.md) for the full ACI submission, log polling, and resource cleanup sequence.

### 4. Compatibility limits

- The `2026-08-31` and `2026-09-04` runs used Azure commercial cloud, Python 3.11+, 1 `GlobalManagedCompute` deployment, and the `*.services.ai.azure.com/openai/v1/chat/completions` route.
- The Private Endpoint must be in the same subscription and region as its VNet, and its connection must be `Approved` before traffic can pass.
- The default Bicep path manages the 3 Foundry Private DNS zones; central DNS mode requires pre-existing resolution from the workload network.
- The optional ACI runner requires a separate workload subnet delegated to `Microsoft.ContainerInstance/containerGroups`.
- As of `2026-09-04`, the public Managed Compute deployment how-to remains classic-only; the recorded `GlobalManagedCompute` behavior comes from the `2026-08-31` run, not from extrapolating classic documentation.

### If a step stops

| You see | Do |
|---|---|
| `Private Endpoint and VNet must use the same subscription.` | Switch with `az account set` to the VNet's subscription or pick a Private Endpoint subnet in the current subscription. |
| `Unable to read the VNet region.` | Verify `PE_SUBNET_ID` and your Network Contributor / Reader access on the VNet before re-running `what-if`. |
| `Endpoint hostname is not an allowed Azure AI service domain` or `Endpoint path must target /openai/v1/chat/completions` | Pass a plain `https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions` URL on port `443` with no query string, fragment, or userinfo. |
| `Refusing to disable public access: confirm a dedicated non-production Foundry account with --confirm-dedicated-test-account` | Verify the target Foundry resource has no production projects, then pass `--confirm-dedicated-test-account`. |
| `Refusing to disable public access: no usable Approved account-group private endpoint exists` | Complete `infra/main.bicep` deployment and confirm the Private Endpoint connection status is `Approved` and `Succeeded`. |
| `Private probe evidence does not match this account and a private HTTP 200` or `Private probe evidence is stale` | Re-run the in-VNet `probe_endpoint.py` check within `900` seconds and confirm DNS resolves to a private RFC `1918` IP for the same account. |
| `Refusing to update an existing container group; use a unique name` | Pick a new unique `--container-group-name`; the launcher sends `If-None-Match: *` and never overwrites an existing ACI. |
| `ACI probe did not terminate within 300 seconds` | Inspect `az container show` and `az container logs` for DNS or outbound TCP `443` blocks on the delegated workload subnet. |
| `Saved PNA state does not prove a completed disable operation` or `Refusing restore because the Foundry account changed after PNA was disabled` | Do not edit `pna-before.json`; inspect the account and follow [manual restore](docs/reproduction.md#manual-restore). |
| `HTTP 403` with `errorCategory=service-error` (`networkPolicyBlocked=false`), or `CONNECTIVITY_EVIDENCE_STALE` / `evidence/rule-results.json is stale` | For `403`, fix Entra RBAC or API-key authentication (`disableLocalAuth=true` rejects API keys); for stale local evidence after script edits, run `python scripts/build_evidence.py --write` and `python scripts/validate_repo.py --write-rule-results`. |
