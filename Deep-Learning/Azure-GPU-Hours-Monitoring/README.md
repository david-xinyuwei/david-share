# Measure Azure GPU Hours with DCGM and Azure Monitor

[![GPU metrics](https://img.shields.io/badge/NVIDIA%20DCGM-3.3.9-76B900)](#purpose)
[![Tested on](https://img.shields.io/badge/tested-NC40ads%20H100%20v5-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-126%20passed-0078D4)](docs/TESTING.md)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/azure-gpu-hours-monitoring-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/azure-gpu-hours-monitoring-ci.yml)

Author: Xinyu Wei — Microsoft AI Lead Senior System Engineer · [中文](README_CN.md)

## Purpose

Of the GPU hours you pay for on Azure GPU VMs, how many ran real work, and whose work was it? Azure's built-in VM metrics cannot answer this, because they have no GPU metric:

| Question | Azure built-in only (VM metrics, billing) | With this repository |
|---|---|---|
| Is each GPU computing? | Not visible: VM platform metrics cover CPU, memory, disk and network only ([official metric list](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-compute-virtualmachines-metrics)) | GPU Util, SM Active, memory and power per GPU per minute |
| How many paid GPU hours ran real work? | Only how long each VM ran | Allocated, busy and effective GPU-hours by VM, hour and day |
| Whose work was it? | Not visible: with no GPU metric there is no split by user or job | By Linux user, AML job and submitter |

This repository collects NVIDIA DCGM metrics on each GPU VM and leaves everything else to Azure Monitor: view the results in a workbook in the Azure portal, or read them from your platform through the Log Analytics query API. No custom storage, service or user interface is needed.

Five questions this repository tests and answers:

1. Does each GPU-minute of a known load land in the scheduled class, and do the KQL views match an independent Python recomputation?
2. When 2 Linux users share 1 GPU, do the step scripts work against a new resource group and split shared minutes half and half?
3. Does `scripts/configure.sh` configure Azure Monitor, onboard a VM and verify fresh GPU rows in one command and rerun cleanly?
4. When 3 AML jobs run as 1 Linux user, do `per_job` and `per_submitter` split GPU-hours by job and name the Entra submitter?
5. Can a platform outside Azure sign in as an app registration to query all 8 views while wrong secrets and missing roles are rejected?

Jump to [Results](#results) for the measured numbers, [Steps](#steps) to deploy, [VALIDATION.md](VALIDATION.md) for the run records, or [docs/TESTING.md](docs/TESTING.md) for the offline checks.

<img src="images/architecture-en.png" width="900" alt="Data path: DCGM, the gpumon collector and the Azure Monitor Agent on each GPU VM; the data collection endpoint, rule and Log Analytics workspace in Azure Monitor; your platform reads through the query API">

What the figure shows: the data path from the GPU VMs on the left to the consumers on the right. On each GPU VM, NVIDIA DCGM reads SM, memory and power counters per GPU every 10 s; the `gpumon` collector turns them into one row per GPU per minute, with the process owner and the AML job ID, in local JSON; the Azure Monitor Agent uploads the rows over HTTPS and sends a `Heartbeat` every minute. In Azure Monitor, the data collection endpoint receives the upload, the data collection rule writes `GpuMetrics_CL`, and the Log Analytics workspace keeps the GPU rows, the `Heartbeat` rows and the AML submitter and status. Read-only queries serve the Azure Workbook (GPU-hour tables and trends), your platform through the Log Analytics query API with the 8 views in `kql/`, and operators with the Azure CLI or Cloud Shell. Only DCGM and one collector run on the VM; everything else is a managed Azure service. It is an original explanatory diagram, drawn by [`tools/draw_diagrams.py`](tools/draw_diagrams.py) with the official [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/).

Metrics:

| Metric | Definition |
|---|---|
| Allocated GPU-hours | VM running minutes × GPUs ÷ 60, from the Azure Monitor Agent `Heartbeat` |
| Observed / unknown GPU-hours | GPU-minutes with / without GPU rows; unknown is not counted as idle |
| Busy GPU-hours | GPU-minutes with a compute process or GPU Util ≥ 5 % |
| Effective GPU-hours | Sum of SM Active, how much the GPU actually computed |

4 things to know before you start:

- Measured hardware and stack: 1 `Standard_NC40ads_H100_v5` (1 NVIDIA H100 NVL) in Spain Central running Ubuntu 24.04.5, NVIDIA driver 615.71.09, DCGM 3.3.9 and Azure Monitor Agent 1.45; multi-GPU VMs and scale-set rollouts were not live-tested on Azure.
- Sampling precision: process owners and `AZUREML_RUN_ID` are read once at the end of each minute, so a job exiting mid-minute can leave that minute busy without an owner.
- Submitter delay: AML submitters come from Azure Activity logs; in `jobs-1` they reached the workspace a median of 363 s and at most 538 s after submission, against a median ingestion delay of 83 s for GPU rows.
- Billing boundary: allocated GPU-hours come from agent `Heartbeat`, not your bill, and telemetry adds about 4.7 MB per day for an 8-GPU VM in Log Analytics; reconcile billing with Cost Management.

## Steps

Run the offline tests locally, then configure Azure Monitor and onboard GPU VMs from Azure Cloud Shell:

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Local workstation | Download scripts and run all 126 offline tests | `python -m unittest discover -s tests -v` | tests under 45 s; download not recorded |
| 2 | Azure Cloud Shell (Bash) | Read-only preflight on target GPU VMs | `./scripts/configure.sh -c gpu-hours.env -p` | ~1 min (52 s on 1 VM in `configure-2`) |
| 3 | Azure Cloud Shell (Bash) | Deploy Azure Monitor, onboard VMs and wait for GPU rows | `./scripts/configure.sh -c gpu-hours.env` | ~10 min (588 s; rerun 441 s in `configure-2`) |
| 4 | Azure Cloud Shell (Bash) | Deploy the Azure portal workbook | `./scripts/deploy-workbook.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"` | not recorded |
| 5 | Azure Cloud Shell (Bash) | Create a read-only query identity and verify one query | `./scripts/create-query-identity.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"` | ~2 min (126 s; rerun 40 s; query ~7 s in `auth-1`) |

**Prerequisites.**
- Work in Azure Cloud Shell (Bash); no SSH to any VM;
- Contributor on the VM resource group; AML job attribution also needs subscription diagnostic settings; granting your platform access needs Owner or User Access Administrator;
- GPU VMs with the NVIDIA driver and DCGM ([Azure HPC images](https://learn.microsoft.com/azure/virtual-machines/azure-hpc-vm-images) include both); standalone VMs or a Flexible scale set;
- Outbound HTTPS from the VMs to Azure Monitor.

**1. Download the scripts and run the offline tests.**

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share && git sparse-checkout set Deep-Learning/Azure-GPU-Hours-Monitoring
cd Deep-Learning/Azure-GPU-Hours-Monitoring && chmod +x scripts/*.sh
```

Verify the collector, queries, scripts and evidence locally before touching Azure (details in [docs/TESTING.md](docs/TESTING.md)):

```bash
pip install -r examples/requirements.txt
python -m unittest discover -s tests -v
```

Expected end of output:

```text
Ran 126 tests in ...

OK
```

**2. Fill in the settings file.** The subscription, resource groups and IDs are typed once, here; later commands read variables from this file and from the `gpu-hours.outputs.env` it produces:

```bash
cp scripts/gpu-hours.env.example gpu-hours.env
```

| Setting | Value |
|---|---|
| `SUBSCRIPTION_ID` | Subscription of the GPU VMs; empty uses the current one |
| `WORKSPACE_RG`, `LOCATION`, `WORKSPACE_NAME` | New monitoring resource group, region (same as the VMs), workspace name; defaults `rg-gpu-hours`, `law-gpu-hours` |
| `RETENTION_DAYS` | Days to keep the data, default 90 |
| `VM_RG`, `VMSS_NAME`, `VM_NAMES` | Resource group of the VMs; a Flexible scale set (all instances are listed) or space-separated VM names |
| `AML_WORKSPACE_ID` | AML workspace resource ID; turns on the per-job and per-submitter views |
| `READER_OBJECT_ID`, `READER_PRINCIPAL_TYPE` | Object ID and type of your platform's query identity; may stay empty until step 7 |
| `SKIP_NOT_READY_VMS`, `PARALLEL`, `WAIT_MINUTES` | Skip VMs that are not ready (0/1); VMs onboarded at a time; minutes to wait for rows |

**3. Preflight (read-only, changes nothing).**

```bash
./scripts/configure.sh -c gpu-hours.env -p
```

Each VM prints `OK gpus: <n> dcgm: <version>`. A `NOT_READY` line names what is missing: the VM is stopped, or `dcgmi`, `nvidia-smi` or `python3` is absent.

**4. Configure with one command.**

```bash
./scripts/configure.sh -c gpu-hours.env
```

It runs the four deployment stages below in order, does not reboot VMs or touch running training, and is safe to rerun. At the end it writes `WORKSPACE_GUID`, `WORKSPACE_RESOURCE_ID`, `DCR_ID` and `DCE_ID` to `gpu-hours.outputs.env`.

| Stage | Where | What | Script |
|---|---|---|---|
| 1 | Azure subscription | Deploy Azure Monitor: Log Analytics workspace, `GpuMetrics_CL` table, data collection endpoint and rule | [`scripts/setup-workspace.sh`](scripts/setup-workspace.sh) |
| 2 | Each GPU VM, Azure side | Managed identity, Azure Monitor Agent, association with the rule and endpoint | [`scripts/onboard-vm.sh`](scripts/onboard-vm.sh) |
| 3 | Each GPU VM, inside through Run Command | Start DCGM (`systemctl enable --now nvidia-dcgm`), install and start the `gpumon` collector | [`vm/gpu_collector.py`](vm/gpu_collector.py) |
| 4 | Log Analytics | Wait for every VM's rows | [`scripts/configure.sh`](scripts/configure.sh) |

| Exit | Meaning | What to do |
|---|---|---|
| 0 | Every VM is sending rows | Go to step 5 |
| 1 | A command failed | Read the last printed step and the logs under `gpu-hours-logs/`, fix, rerun |
| 2 | Some VMs failed to onboard | Read `gpu-hours-logs/<time>/onboard.<vm>.log`, fix, rerun |
| 3 | Timed out, some VMs have no rows yet | `./scripts/configure.sh -c gpu-hours.env -v` waits again |

**5. AML jobs: pass the job ID to the GPU processes (only for per-job views).** Nothing changes when the GPU processes run inside the AML job container. When your launcher starts them on the hosts, pass `AZUREML_RUN_ID` on:

```bash
ssh "$HOST" "env AZUREML_RUN_ID=$AZUREML_RUN_ID torchrun ..."   # over SSH
mpirun -x AZUREML_RUN_ID ...                                      # across hosts
docker run -e AZUREML_RUN_ID ...                                  # a container on the host
```

To confirm the running GPU processes on one VM carry the job ID (read-only):

```bash
cat > check-runid.sh <<'EOF'
for p in $(nvidia-smi --query-compute-apps=pid --format=csv,noheader); do
  echo "pid $p: $(tr '\0' '\n' < /proc/$p/environ | grep '^AZUREML_RUN_ID=' || echo 'no AZUREML_RUN_ID')"
done
EOF
az vm run-command invoke -g "$VM_RG" -n "$VM_NAME" --command-id RunShellScript --scripts @check-runid.sh --query "value[0].message" -o tsv
```

Each GPU process prints one line: `pid <PID>: AZUREML_RUN_ID=<job ID>` means its GPU time is counted to that job; `pid <PID>: no AZUREML_RUN_ID` means it is counted to no job, so pass the ID as above the next time it starts; no line means no GPU process is running on that VM.

**6. Deploy the workbook.**

```bash
source gpu-hours.outputs.env
./scripts/deploy-workbook.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"   # prints the portal link
```

**7. Create a read-only sign-in identity for your platform.** When the platform runs on Azure, use its managed identity: put its principal ID in `READER_OBJECT_ID` and rerun step 4. Outside Azure, use an app registration:

```bash
./scripts/create-query-identity.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"
./scripts/query-gpu-hours.sh -c gpu-hours.query.env -q kql/summary.kql -t P1D   # check sign-in and query
```

`create-query-identity.sh` grants only Log Analytics Reader on the workspace and writes the tenant ID, client ID, secret and workspace GUID to `gpu-hours.query.env`. The file is mode 600 and git-ignored, and the secret is never printed. `query-gpu-hours.sh` needs only `curl` and `jq`. On success it exits 0, prints `signed in as client <client ID> …` and `query summary.kql over P1D: HTTP 200`, then the result as JSON (`summary` is one row with `AllocatedGpuHours`, `BusyGpuHours`, `EffectiveGpuHours` and more); exit 4 means the sign-in was refused, 5 that the identity cannot query.

**8. Call the query API from your platform.** Exchange the client credentials for a token, then query with it; the query is the full text of one file in [`kql/`](kql/):

```http
POST https://login.microsoftonline.com/<AZURE_TENANT_ID>/oauth2/v2.0/token
grant_type=client_credentials&client_id=<AZURE_CLIENT_ID>&client_secret=<AZURE_CLIENT_SECRET>&scope=https://api.loganalytics.io/.default

POST https://api.loganalytics.azure.com/v1/workspaces/<WORKSPACE_GUID>/query
Authorization: Bearer <access_token>
{"query": "<full text of kql/per_job.kql>", "timespan": "<start>/<end>"}
```

A successful call returns HTTP 200 with `{"tables":[{"columns":[…],"rows":[[…]]}]}`: `columns` holds the column names and types, and each entry in `rows` is one of the objects named in the "One row per" column below.

From Python, use the reference client: `python examples/gpu_hours_client.py --credentials gpu-hours.query.env --view per_job --start <start> --end <end>`.

| View | One row per |
|---|---|
| [`summary`](kql/summary.kql), [`per_vm`](kql/per_vm.kql) | all VMs together; VM |
| [`per_hour`](kql/per_hour.kql), [`per_day`](kql/per_day.kql) | hour; day (Beijing time by default) |
| [`per_user`](kql/per_user.kql) | Linux user |
| [`per_job`](kql/per_job.kql), [`per_submitter`](kql/per_submitter.kql) | AML job, with submitter and status; submitter |
| [`live`](kql/live.kql) | latest row for each job on each GPU |

### If a step stops

| You see | Do |
|---|---|
| `AuthorizationFailed` in step 4 | Get Contributor on the resource groups; without subscription diagnostic-settings rights, leave `AML_WORKSPACE_ID` empty for now |
| Exit 3, one VM never sends rows | Allow the `AzureMonitor` service tag in the NSG; check the agent and collector: `az vm run-command invoke -g "$VM_RG" -n "$VM_NAME" --command-id RunShellScript --scripts "systemctl is-active gpumon nvidia-dcgm"` |
| A job is missing from `per_job` | Its GPU processes lack `AZUREML_RUN_ID`; check with the step 5 command |
| `per_job` shows no submitter | The activity log reached the workspace up to 538 s (about 9 minutes) after submission in `jobs-1`; the window must include the submission time |
| The scale set grew or a VM was added | Rerun step 4; onboarded VMs are refreshed in place |

**Offboard and remove.** Offboard one VM (the Azure Monitor Agent and DCGM stay), or remove the monitoring resources (dry run by default; `-y` removes; the resource group is never deleted):

```bash
source gpu-hours.outputs.env
./scripts/offboard-vm.sh -g "$VM_RG" -n "$VM_NAME" -d "$DCR_ID" -e "$DCE_ID"
./scripts/remove-workspace.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME" -a "$AML_WORKSPACE_ID"
```

## Results

5 results, in the order of the runs:

1. [Result 1: Known-load minute classification and KQL parity](#result-1-known-load-minute-classification-and-kql-parity): 8 full, 3 held and 5 partial minutes as scheduled; KQL equals Python on 13 compared values (`validation-1`, 99.39 % telemetry coverage).
2. [Result 2: Two-user GPU sharing and clean-copy replay](#result-2-two-user-gpu-sharing-and-clean-copy-replay): 0.042 busy GPU-hours each for `user-1` and `user-2`, splitting 3 shared minutes half and half, with 15 compared values matching (`replay-1`).
3. [Result 3: One-command setup, rerun and workbook visibility](#result-3-one-command-setup-rerun-and-workbook-visibility): 588 s end to end (exit 0), 441 s idempotent rerun and 91.7 % coverage (`configure-2`); the portal workbook displays 13.28 allocated and 13.07 observed GPU-hours (98.4 % coverage).
4. [Result 4: Per-job and per-submitter AML attribution](#result-4-per-job-and-per-submitter-aml-attribution): 3 AML jobs under 1 Linux user split into 0.150 total busy GPU-hours (3 shared minutes split half and half), with 11 values and 28 fields matching Python (`jobs-1`).
5. [Result 5: App-registration sign-in and access rejection](#result-5-app-registration-sign-in-and-access-rejection): 8 views returned HTTP 200, wrong secret returned HTTP 401 (exit 4) and a workspace without the role returned HTTP 403 (exit 5) (`auth-1`).

Where they come from: four GPU runs (`validation-1`, `replay-1`, `configure-2`, `jobs-1`) on one `Standard_NC40ads_H100_v5` (one H100 NVL, DCGM 3.3.9) in Spain Central and one sign-in run (`auth-1`) in Sweden Central. Full inputs, procedures, boundaries and offline recomputation are in [VALIDATION.md](VALIDATION.md), raw projected records in [`evidence/`](evidence/) (summarized in [`evidence/measurements.json`](evidence/measurements.json)), and the 126 offline checks in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Known-load minute classification and KQL parity

In `validation-1`, a synthetic load scheduled 8 full, 3 held and 5 partial minutes on one GPU. The pipeline recorded the same 8 full, 3 held and 5 partial minutes plus 1 startup held minute, with 99.39 % telemetry coverage (163 `Heartbeat` minutes, 162 GPU rows) and 0.0 difference across all 13 KQL values recomputed in Python; details are in [VALIDATION.md](VALIDATION.md).

### Result 2: Two-user GPU sharing and clean-copy replay

In `replay-1`, the step scripts ran verbatim against a new resource group and two Linux users overlapped on one GPU: `user-1` and `user-2` each received 0.042 busy GPU-hours (3 shared minutes split half and half), KQL matched Python on all 15 compared values, and the test resource group was removed cleanly.

### Result 3: One-command setup, rerun and workbook visibility

In `configure-2`, `./scripts/configure.sh -c gpu-hours.env` went from one settings file to fresh GPU rows in 588 s (exit 0), reran idempotently in 441 s reusing the same workspace, DCR, DCE and Reader assignment, reported 91.7 % telemetry coverage without counting unknown time as idle, and left the test resource group deleted after cleanup.

**The workbook in the portal.** Screenshots from the test subscription; VM and Linux user names replaced with `gpu-vm-1` and `user-N`:

<img src="images/workbook-summary.png" width="900" alt="Workbook in the Azure portal: metric definitions, time range and the summary view, 13.28 allocated, 13.07 observed and 0.22 unknown GPU-hours, 98.4 % coverage">

<img src="images/workbook-per-hour-day.png" width="900" alt="Workbook in the Azure portal: per-hour GPU-hours chart and the per-day view">

<img src="images/workbook-trend-user.png" width="900" alt="Workbook in the Azure portal: per-minute SM Active chart and the per-user view">

Time range, VMs and busy threshold are selectable at the top. Besides these panels the workbook shows sampling status, memory, power, the last 15 minutes of samples and GPUs without load for an hour. The per-job and per-submitter views appear only when job tracking is on.

### Result 4: Per-job and per-submitter AML attribution

**What each AML job used and who submitted it.** Three AML jobs ran as one Linux user; `per_job` returned (job and account names replaced):

<!-- BEGIN GENERATED: jobs-table -->
| Job | Submitter | Busy GPU-h | Effective GPU-h |
|---|---|---:|---:|
| `job-1` | `submitter-1` | 0.067 | 0.047 |
| `job-2` | `submitter-1` | 0.042 | 0.032 |
| `job-3` | `submitter-1` | 0.042 | 0.029 |

The three jobs add up to 0.150 busy GPU-hours, the Linux user's total; the 3 minutes two jobs shared count half for each.
<!-- END GENERATED: jobs-table -->

### Result 5: App-registration sign-in and access rejection

In `auth-1`, `create-query-identity.sh` created a workspace-only `Log Analytics Reader` app registration (126 s; idempotent rerun 40 s). `query-gpu-hours.sh` and `examples/gpu_hours_client.py` returned HTTP 200 on all 8 views, while a wrong client secret stopped with HTTP 401 (exit 4) and a workspace without the role stopped with HTTP 403 (exit 5).

**Measured runs.** Four of them on one `Standard_NC40ads_H100_v5` (one H100 NVL, DCGM 3.3.9); `auth-1` in Sweden Central, with no GPU VM attached. The input, procedure, result and boundary of each run, and how to recompute them offline, are in [VALIDATION.md](VALIDATION.md):

<!-- BEGIN GENERATED: results -->
| Run | Scenario | Result |
|---|---|---|
| `validation-1` | known load, 1 owner | 8 full, 3 held, 5 partial minutes, as scheduled; KQL equals an independent recomputation on 13 values |
| `replay-1` | 2 Linux users share 1 GPU | 0.042 busy GPU-hours each; the 3 shared minutes count half for each |
| `configure-2` | one-command setup | 588 s, exit 0; rerun 441 s; coverage 91.7 %; test resource group deleted |
| `jobs-1` | 3 AML jobs, 1 Linux user | split by job into 0.067, 0.042, 0.042 GPU-hours with the submitter; 11 values equal the recomputation |
| `auth-1` | platform signs in as an app registration | 8 views HTTP 200; wrong secret HTTP 401; no role HTTP 403 |
<!-- END GENERATED: results -->

**Limits.**
- Only a one-GPU VM was measured; your 8-GPU VMs and a multi-VM rollout were not. Scale-set listing and parallel onboarding ran only against a stand-in `az`. Run the step 3 preflight first.
- Process owners and job IDs are read once per minute: a job that exits mid-minute leaves that minute busy but possibly unattributed.
- The AML submitter comes from the Azure Activity log: in `jobs-1` it reached the workspace a median of 363 s and at most 538 s after submission, against a median ingestion delay of 83 s for GPU rows.
- Allocated hours come from the agent heartbeat, not your bill; reconcile with Cost Management.
- Data volume: about 4.7 MB per day for one 8-GPU VM, billed at your region's Log Analytics price.

**Repository.** [`scripts/`](scripts/) setup scripts · [`vm/`](vm/) collector · [`azure/`](azure/) data collection rule and workbook template · [`kql/`](kql/) eight views · [`examples/`](examples/) reference client · [`evidence/`](evidence/) measured data · [`images/`](images/) figures · [`docs/`](docs/) test guide ([`docs/TESTING.md`](docs/TESTING.md)) · [`tests/`](tests/) and [`tools/`](tools/) offline checks (`python -m unittest discover -s tests`, run by CI on every commit).

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, `python -m unittest discover -s tests` | Windows with Python 3.13; no Azure resource | 126 tests in under 45 seconds (43.2 s) | no Azure charge |
| Login, VM list and read-only preflight, the first steps of `configure.sh` (`configure-2`) | Git Bash on Windows with Azure CLI 2.88.0, against 1 × `Standard_NC40ads_H100_v5` (1 × H100 NVL) in Spain Central | 52 s, part of the 588 s in the next row | 0.13 USD of VM time, part of the next row |
| One-command setup, `configure.sh` (`configure-2`) | the same | 588 s, [time of each step](VALIDATION.md#configure-2-one-settings-file-one-command-and-an-idempotent-rerun); idempotent rerun 441 s | 1.48 USD; rerun 1.11 USD |
| Workbook deployment, `deploy-workbook.sh` | not recorded | not recorded | not priced: no time recorded |
| Query identity and one query, `create-query-identity.sh` and `query-gpu-hours.sh` (`auth-1`) | Git Bash on Windows with Azure CLI 2.88.0, curl 8.21.0 and jq, against a new workspace in Sweden Central with no GPU VM | 126 s; rerun 40 s; one query 7 s | no VM charge |
| Known load (`validation-1`) | 1 × `Standard_NC40ads_H100_v5` (1 × H100 NVL) in Spain Central | 163 minutes with a `Heartbeat` in a 190-minute window | 24.65 USD of VM time for the 163 minutes |
| Two users, step scripts run one by one (`replay-1`) | the same VM | 21 minutes with a `Heartbeat` in a 32-minute window; [time of each step](VALIDATION.md#replay-1-the-published-steps-on-a-new-resource-group-two-owners) | 3.18 USD of VM time for the 21 minutes |
| Three AML jobs (`jobs-1`) | the same VM, attached to an AML workspace in the same region | 25 minutes with a `Heartbeat` in a 25-minute window; [time of each step](VALIDATION.md#jobs-1-aml-jobs-and-their-submitter-one-linux-user) | 3.78 USD of VM time for the 25 minutes |

Where these come from: the step times of `configure-2` and `auth-1` are in [`evidence/runs.json`](evidence/runs.json), the minutes with a `Heartbeat` and the window lengths in [`evidence/measurements.json`](evidence/measurements.json), and the offline-test time comes from running the command of the first row with Python 3.13 on Windows. Each cost is the measured time × 9.074 USD per hour, the list price of `Standard_NC40ads_H100_v5` in Spain Central from the Azure Retail Prices API (Linux, pay-as-you-go), read when this section was written; the VM has one GPU, so a minute with a `Heartbeat` is a minute of VM time. The costs do not include the OS disk or other storage, network, Log Analytics ingestion and retention, the AML workspace, or VM time that no record covers, such as the minutes before the agent's first `Heartbeat` and the time between runs.
