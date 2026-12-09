# Microsoft AI Foundry Custom Code Training: Hello World, SFT, and GRPO

[![Foundry Preview](https://img.shields.io/badge/Microsoft%20Foundry-Preview-0067b8)](#purpose)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/ai-foundry-custom-code-training-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/ai-foundry-custom-code-training-ci.yml)
[![verl](https://img.shields.io/badge/verl-0.7.1-blue)](#results)
[![GPU](https://img.shields.io/badge/GPU-4%C3%97A100%2080GB%20PCIe-green)](#result-2-one-nc96ads-a100-node-needs-96-dedicated-vcpus-under-azure-ml-quota)
[![Offline tests](https://img.shields.io/badge/offline%20tests-8%20unittest%20%2B%2090%20pytest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei (魏新宇) · [中文](README-CN.md)

## Purpose

Custom Code Training is the Microsoft Foundry path for code-driven training beyond managed fine-tuning defaults: you bring the training script, dataset and container image, while the platform provides managed GPU compute, job orchestration, Ray distribution, observability and versioned model outputs. This repository validates that product path on 11–12 August 2026 in three stages — `hello-world`, LoRA SFT on `Qwen/Qwen3-14B`, and a completed 14-step VERL GRPO job on one 4×A100 80GB PCIe node — and also incorporates the Build 2026 agent post-training chapter merged on 7 December 2026 ([`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/)). Together they answer six questions:

1. What does Microsoft Foundry Custom Code Training provide across the portal workbench, job contract and three SDK paths (`hello-world`, `quickstart-sft`, `rft-with-verl`)?
2. Which full-node GPU SKUs and Azure Machine Learning VM-family quotas are required before running on Foundry Compute?
3. Can `Qwen/Qwen3-14B` complete all 14 GRPO optimizer steps with live vLLM rollouts on a single 4×A100 80GB PCIe node, and what are the per-step timings and validation scores?
4. Which container image, package pins, source patches and runtime overrides resolve the nine pre-loop compatibility failures on this PCIe A100 topology?
5. Do the offline preflight, isolated run snapshot and test suite enforce fail-closed reproducibility without Azure credentials?
6. How does Microsoft Build 2026 organize Foundry agent post-training across distillation/SFT, RFT and the Low-Level Training API in the merged chapter?

The measured answers are under [Results](#results), the single-node memory and interconnect design is under [Architecture, memory budget and interconnect](#architecture-memory-budget-and-interconnect), and the runnable workflow is under [Steps](#steps). Supporting detail pages cover [method and lineage](docs/method-and-lineage.md), [reproduction commands](docs/reproduction.md), [compatibility troubleshooting](docs/troubleshooting.md), [automated testing](docs/TESTING.md), the merged [Build 2026 agent post-training deep dive](Foundry-Agent-Post-Training-Deep-Dive/), the access-controlled [product source repository](https://github.com/microsoft-foundry/custom-code-training), and the [MIT license](LICENSE).

<img src="images/portal-code-workbench-overview.png" width="900" alt="Microsoft Foundry portal Train page (Preview) on the Code workbench tab: the Workbenches sub-tab is empty and offers Create quickstart workbench and Create empty workbench, with the VERL and SLIME reinforcement-learning template cards and Browse all templates below; Training and Managed compute clusters are the other tabs.">

What the figure shows: the author's portal screenshot of **Train → Code workbench** in Microsoft Foundry, where persistent workbenches, reusable templates (`Quickstart`, `VERL`, `SLIME`) and managed compute clusters sit in one place. The Workbenches tab is the starting point for developing and running custom training code.

Four things to know before you start: Microsoft Foundry Custom Code Training is in Preview as of August 2026; the measured `Qwen/Qwen3-14B` run from 11–12 August 2026 in `polandcentral` is one validated 4×A100 PCIe deployment, not a cross-SKU benchmark or convergence proof; running `plan`, `validate` or `submit` requires authorized GitHub access to the preview sample repository `microsoft-foundry/custom-code-training` at commit `018d095f508280efce9e79c4b19fc941d7361b30`; and the merged chapter [`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/) keeps its original Build 2026 dates, slides and reported numbers separate from the August 2026 single-node test.

### What the platform gives you and what you bring

| Platform provides | You bring |
|---|---|
| Managed GPU cluster, provisioned and released as a Foundry resource | Container image with your framework and CUDA build |
| Job submission, queueing, retry and status | Entry-point script and its command line |
| **Ray** distribution across the node, no cluster wiring | Training code, dataset, reward function |
| Inputs mounted read-only, outputs collected and versioned | Model weights, registered as a Foundry dataset |
| Code, logs, metrics and models browsable per job in the portal | Anything your framework needs that the image does not ship |

The trade is explicit: you keep full control of the training loop, and you own every dependency inside the image. Most of the work in this repository is on the second half.

### What this repo validates

| Product capability | What was validated | Evidence |
|---|---|---|
| Managed compute and job lifecycle | Compute provisioning, queueing, node registration, execution, completion and cleanup | [Portal screenshots](images/portal-training-job-list.png) and three completed SDK demos below |
| Versioned data and model assets | Read-only input mounts plus versioned SFT adapter, GRPO model and checkpoint outputs | [Job outputs](images/portal-job-model-output.png) and [Models](images/portal-models-deploy.png) |
| Custom distributed runtime | Ray, FSDP2, vLLM rollout and GRPO updates on one managed 4×A100 node | [Completed job details](images/portal-job-details.png) and [runtime settings](images/portal-job-outputs-and-env.png) |
| Measured observability | Four validation passes and roughly 80 metrics for each of 14 optimizer steps | [`evidence/`](evidence/) and the generated tables below |
| Reproducible engineering controls | Pinned SDKs, schema validation, fail-closed config, patch tests and CI on Python 3.11/3.12 | [`scripts/`](scripts/), [`tests/`](tests/) and the CI badge above |

## Results

Six results, in the order of the work:

1. [Three SDK demos and the Foundry workbench contract](#result-1-three-sdk-demos-and-the-foundry-workbench-contract): `hello-world` completed in 7m 38s, `quickstart-sft` in 2h 09m 52s, and `rft-with-verl` in 5h 41m on one 4×A100 80GB node, registering `retail-sft-lora-c78047` and `model_output_dfead6`.
2. [One NC96ads A100 node needs 96 dedicated vCPUs under Azure ML quota](#result-2-one-nc96ads-a100-node-needs-96-dedicated-vcpus-under-azure-ml-quota): live preflight in `polandcentral` read `100` limit / `96` used for `standardNCADSA100v4Family` and `200` / `96` for `TotalDedicatedCores`, capping the project at 1 node (0 additional nodes).
3. [Qwen3-14B completes 14 GRPO steps in 5 h 41 m with stable step cost](#result-3-qwen3-14b-completes-14-grpo-steps-in-5-h-41-m-with-stable-step-cost): steps 1–13 averaged 1399.53 s with 3.34% spread (~148 K tokens per rank per step, 2.27% max rank imbalance), step 14 took 1575.99 s with the final checkpoint save and validation pass, and validation accuracy stayed between `0.05242` and `0.05726`.
4. [Four compatibility image layers, two patches and six overrides resolve nine pre-loop failures](#result-4-four-compatibility-image-layers-two-patches-and-six-overrides-resolve-nine-pre-loop-failures): keeping `acft-rft-training:15` (CUDA 12.8 on driver `570.195.03`), pinning `verl 0.7.1` and `accelerate 1.14.0`, applying 2 source patches and setting 6 verified overrides (`0.6` vLLM fraction, `4096` MB weight bucket) reached the optimizer loop.
5. [Offline preflight, isolated run snapshot and tests verify the job contract](#result-5-offline-preflight-isolated-run-snapshot-and-tests-verify-the-job-contract): `preflight.py` validates 12 upstream file hashes and `270` train / `62` validation records with zero cloud calls; 8 `unittest` checks, 90 `pytest` checks and `validate_repo.py` pass offline.
6. [Build 2026 agent post-training deep dive covers the three-layer Foundry stack](#result-6-build-2026-agent-post-training-deep-dive-covers-the-three-layer-foundry-stack): the merged BRK231 and BRK232 chapter documents distillation/SFT, RFT and the Low-Level Training API, reporting `Qwen3-32B` at `86.9%` `retail_quality` (~$0.50/M tokens) versus `GPT-5.4` at `65%` ($15/M tokens) and ~$419 demo compute cost.

Where they come from: results 1 to 5 come from live Microsoft Foundry Custom Code Training runs on 11–12 August 2026 in `polandcentral` using upstream commit `018d095f508280efce9e79c4b19fc941d7361b30`, recorded verbatim in [`evidence/sdk-demo-runs.jsonl`](evidence/sdk-demo-runs.jsonl), [`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl), [`evidence/training-metrics.jsonl`](evidence/training-metrics.jsonl), [`evidence/validation-baseline.json`](evidence/validation-baseline.json), [`evidence/image-build.json`](evidence/image-build.json), [`evidence/input-manifest.jsonl`](evidence/input-manifest.jsonl) and [`evidence/run-manifest.json`](evidence/run-manifest.json), with audit lineage in [`docs/method-and-lineage.md`](docs/method-and-lineage.md) and test coverage in [`docs/TESTING.md`](docs/TESTING.md). Result 6 summarizes the merged chapter [`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/) based on Microsoft Build 2026 sessions BRK231 and BRK232.

### Result 1: Three SDK demos and the Foundry workbench contract

The same Foundry project and managed A100 compute validated three progressively deeper product paths on 11–12 August 2026. Each row reached the terminal `Complete` state; these are three different workflows, not three repetitions of one benchmark.

| SDK demo | Product path validated | Actual run | Output / evidence |
|---|---|---|---|
| `hello-world` | Compute provisioning, queueing, node registration and command execution | `sdk-hello-world-a5b1` — **Complete**, 7m 38s | No dataset required; [structured run evidence](evidence/sdk-demo-runs.jsonl) |
| `quickstart-sft` | Dataset upload and mount, LoRA SFT on `Qwen/Qwen3-14B`, versioned output collection | `sft-lora-862f` — **Complete**, 2h 09m 52s | `retail-sft-lora-c78047` adapter; [model list](images/portal-models-deploy.png) and [run evidence](evidence/sdk-demo-runs.jsonl) |
| `rft-with-verl` | Custom image, Ray, FSDP2, vLLM rollout, GRPO updates and four validation passes | `verl-rft-dpactor-f3e1` — **Complete**, 5h 41m, 14/14 steps | `model_output_dfead6`, checkpoints, [run evidence](evidence/sdk-demo-runs.jsonl) and [per-step metrics](evidence/training-metrics.jsonl) |

#### Code workbench templates and entry points

<div align="center"><img src="images/portal-code-workbench-templates.png" width="900" alt="Microsoft Foundry portal Code workbench Templates tab showing Quickstart, VERL and SLIME custom training templates."/></div>

The Templates tab exposes three first-class paths: **Quickstart**, **VERL** and **SLIME**. They establish the product context before the entry modes and job details shown below.

<div align="center"><img src="images/portal-start-training-entry-points.png" width="440" alt="Microsoft Foundry portal Start training menu offering Experiment and train on compute and Submit training from the browser."/></div>

**Experiment and train on compute** creates a persistent workbench you attach to — the path for iterating on code. **Submit training from the browser** opens VS Code for the Web against a job definition, for simple runs. Everything below uses the first.

<div align="center"><img src="images/portal-new-workbench-templates.png" width="720" alt="Foundry New workbench creation dialog listing Quickstart, VERL and SLIME template choices."/></div>

The workbench creation dialog exposes the same Quickstart, VERL and SLIME paths. The August 2026 validation takes the **VERL** template. The SLIME notebook targets a multi-node topology and is outside this single-node scope.

<div align="center"><img src="images/portal-new-workbench-idle-shutdown.png" width="720" alt="Foundry New workbench dialog showing the idle shutdown timer configuration defaulting to one hour."/></div>

A GPU workbench that stays up costs the same whether or not you are typing, so the create dialog carries an idle-shutdown timer, defaulted to one hour. Set it deliberately rather than leaving the default.

#### Managed compute cluster and job contract

<div align="center"><img src="images/portal-managed-compute-cluster.png" width="900" alt="Foundry portal managed compute cluster list showing one A100 cluster in Complete state with 0 of 4 GPUs available."/></div>

One A100 cluster, `Complete`, showing **0/4 GPUs available** because the job below is holding all four. Cluster state and job state are separate: a healthy cluster does not mean a running job.

<div align="center"><img src="images/portal-job-command-and-tags.png" width="900" alt="Foundry training job command and tags view displaying the verl_rft_startup.sh invocation with inputs and outputs mount placeholders."/></div>

The command is an ordinary shell line, and the platform binds your registered assets into it:

```bash
bash "${{inputs.code_dataset}}/verl_rft_startup.sh" \
  --model-path            "${{inputs.model}}" \
  --dataset-path          "${{inputs.train_data}}" \
  --code-path             "${{inputs.code_dataset}}" \
  --output-model-path     "${{outputs.model_output}}" \
  --output-intermediate-folder "${{outputs.intermediate_folder}}"
```

`${{inputs.*}}` and `${{outputs.*}}` resolve to mount paths at run time. Your script never hard-codes a storage account — it receives directories. Environment variables and tags are set alongside, which is where framework-level configuration such as `VERL_EXTRA_OVERRIDES` is injected.

<div align="center"><img src="images/portal-job-details.png" width="900" alt="Foundry training job Details tab for the completed 5h 41m VERL GRPO run showing Complete status, Singularity.NC96ad_A100_v4-n1 instance type, Distribution type Ray, and ReadOnlyMount inputs."/></div>

The Details tab is the reproducibility record: job ID, status and wall-clock duration, compute target, container image (redacted here), instance type `Singularity.NC96ad_A100_v4-n1`, shared memory size, and **Distribution type: Ray** — the platform starts the Ray cluster, your code uses it. Inputs appear as `URI folder / ReadOnlyMount`. This is the completed 12 August 2026 run: `Complete`, **5h 41m**.

#### Outputs, environment overrides, code browser and job history

<div align="center"><img src="images/portal-job-outputs-and-env.png" width="900" alt="Foundry job Details lower panel displaying registered outputs and recorded environment variables including NCCL_P2P_DISABLE, NCCL_SHM_DISABLE, ROLLOUT_GPU_MEMORY_UTILIZATION and VERL_EXTRA_OVERRIDES."/></div>

Below the inputs, the same tab lists what the job produced and every environment variable it ran with. The six values in [`configs/verified-overrides.json`](configs/verified-overrides.json) appear as recorded by the platform — `NCCL_P2P_DISABLE=1`, `NCCL_SHM_DISABLE=1`, `NCCL_DEBUG=INFO`, `ROLLOUT_GPU_MEMORY_UTILIZATION=0.6`, `TRAINER_LOGGER=["console"]` and `VERL_EXTRA_OVERRIDES`.

<div align="center"><img src="images/portal-job-code.png" width="900" alt="Foundry job Code tab listing the mounted startup script, trainer, dataset adapter, reward function and tool definitions."/></div>

The Code tab shows what the job ran, file by file — the startup script, the trainer, the dataset adapter, the reward function and the tool definitions — making the runtime payload inspectable during validation and troubleshooting.

<div align="center"><img src="images/portal-training-job-list.png" width="900" alt="Foundry training job history table on the Train Training tab with 8 visible rows: 6 node-probe compatibility jobs in Complete state, each under 2 m 30 s, and 2 verl-retail-grpo-1node-4gpu training jobs in Failed state; compute target Singularity.NC96ad_A100 n1, all created on 2026/8/11."/></div>

Status, duration and compute target per attempt. The short `Complete` rows are compatibility probes run before the full 14-step job; their image, memory and interconnect findings are collected in [`docs/troubleshooting.md`](docs/troubleshooting.md).

#### Versioned model outputs

<div align="center"><img src="images/portal-job-model-output.png" width="900" alt="Foundry job outputs pane listing versioned assets model_output_dfead6 as Custom model and intermediate_folder_dfead6 for checkpoints."/></div>

The outputs declared in the command come back as versioned assets rather than raw storage files. `model_output_dfead6` is typed `Custom model`; `intermediate_folder_dfead6` holds the checkpoints.

<div align="center"><img src="images/portal-models-deploy.png" width="900" alt="Foundry Deployments Models inventory listing model_output_dfead6 selected with the Deploy action alongside the earlier SFT adapter retail-sft-lora-c78047."/></div>

They then appear under **Deployments → Models**, alongside the LoRA adapter from the earlier SFT run. In the screenshot, the **Deploy** action belongs to the selected full model output `model_output_dfead6`; the SFT adapter is shown as a registered training artifact, not as a validated deployment target. Deleting the compute cluster does not touch these assets — they live in project storage, so the GPU cluster can be released as soon as the job finishes.

### Result 2: One NC96ads A100 node needs 96 dedicated vCPUs under Azure ML quota

Custom Code Training jobs run on **Foundry Compute**, a managed child resource under the Foundry account. You create a GPU pool by choosing an Azure VM SKU; the job then references that compute and uses the matching Singularity `instance_type`. It is not a bring-your-own IaaS VM, and the training samples accept **full-node SKUs**, not sub-node sizes such as `D4_v3` or `NC24ad_A100`.

| Workload | Documented compute requirement | Validated in this repo |
|---|---|---|
| Hello World | A project-attached GPU compute cluster; model fit is not exercised | 1 × `Standard_NC96ads_A100_v4` |
| Quickstart SFT | Single-node GPU compute; model and image determine the VRAM floor | Qwen3-14B LoRA SFT on 4 × A100 80GB |
| VERL GRPO | Single-node **A100/H100 or larger** | Qwen3-14B on 4 × A100 80GB; 14/14 steps |
| SLIME GRPO | Multi-node **A100 or larger**; the [BRK232 SLIME recipes](https://github.com/microsoft/Build26-BRK232-train-and-deploy-custom-oss-reasoning-models-with-foundry#prerequisites) default to 4 nodes of `ND96amsr_A100_v4` ([8 GPUs each](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/ndma100v4-series)) or `ND96r_H100_v5` | Outside the single-node validation scope |

The checked-in job mappings cover full-node A100, H100 and H200 families. A mapping means that Foundry can bind the compute SKU to a job `instance_type`; it does **not** prove that a particular model, image and sequence length fit on that SKU.

| GPU family | Compute cluster SKU examples | Job `instance_type` examples | Evidence status |
|---|---|---|---|
| A100 | `STANDARD_NC96ADS_A100_V4`, `STANDARD_ND96AMS_A100_V4`, `STANDARD_ND96AMSR_A100_V4` | `Singularity.NC96ad_A100_v4-n1`, `Singularity.ND96am_A100_v4-n1` | NC96ads tested; ND variants mapped but not benchmarked here |
| H100 | `STANDARD_ND96IS_H100_V5`, `STANDARD_ND96ISR_H100_V5`, `STANDARD_ND96ISRF_H100_V5` | `Singularity.ND96_H100_v5`, `Singularity.ND96r_H100_v5` | Mapped by the samples; not tested here |
| H200 | `STANDARD_ND96IS_H200_V5`, `STANDARD_ND96ISR_H200_V5`, `STANDARD_ND96ISRF_H200_V5` | `Singularity.ND96_H200_v5`, `Singularity.ND96r_H200_v5` | Mapped by the samples; not tested here |

Quota comes from **Azure Machine Learning VM-family quota**, not model/token quota and not the ordinary Microsoft.Compute core quota. It is scoped per subscription and region under `Microsoft.MachineLearningServices/locations/<region>`. Two limits must both have room:

1. the target VM-family dedicated-vCPU quota, for example `standardNCADSA100v4Family`;
2. `TotalDedicatedCores`, the total dedicated-vCPU quota for the region.

For `node_count` nodes, both limits need at least `node_count × vCPUs_per_full_node` available. The completed 11–12 August 2026 validation used one NC96ads node, so it required 96 vCPUs. The live preflight in `polandcentral` read `100 limit / 96 used` (4 remaining) for the family and `200 / 96` (104 remaining) regionally; the family quota therefore limited the project to one node (0 additional nodes). The sanitized observation is in [`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl).

```bash
az extension add --name quota --yes
SUBSCRIPTION_ID="<subscription-id>"
REGION="<region>"
SCOPE="/subscriptions/${SUBSCRIPTION_ID}/providers/Microsoft.MachineLearningServices/locations/${REGION}"

az quota show --scope "$SCOPE" --resource-name standardNCADSA100v4Family
az quota usage show --scope "$SCOPE" --resource-name standardNCADSA100v4Family
az quota show --scope "$SCOPE" --resource-name TotalDedicatedCores
az quota usage show --scope "$SCOPE" --resource-name TotalDedicatedCores
```

Request an increase from **Azure portal → Usage + quotas**, filtering to the target region and VM family. If automatic approval is unavailable, open **Service and subscription limits (quotas) → Machine Learning Service: Virtual Machine Quota**. Quota itself does not incur GPU charges and is not a capacity guarantee; backend capacity is checked when compute is created. See [Microsoft Learn: manage Azure Machine Learning quotas](https://learn.microsoft.com/azure/machine-learning/how-to-manage-quotas).

### Result 3: Qwen3-14B completes 14 GRPO steps in 5 h 41 m with stable step cost

RL post-training does not always require a multi-node cluster. On 12 August 2026, GRPO on `Qwen/Qwen3-14B` completed all 14 planned steps on one 4×A100 80GB PCIe node with a live vLLM rollout engine once the 80 GB memory budget and PCIe NCCL transport were configured explicitly.

| Dimension | Tested value |
|---|---|
| **Task** | Retail customer-service agent, tool-calling, graded by a custom reward function |
| **Model** | `Qwen/Qwen3-14B` — vocab 151936, hidden 5120, intermediate 17408 |
| **Algorithm** | GRPO, LoRA rank 64 on all linear layers, `kl_loss_coef=0.01` (low-variance KL) |
| **Rollout** | vLLM, `n=3` samples per prompt, tensor parallel = 1 (full 14B weights on each GPU, [docs/troubleshooting.md](docs/troubleshooting.md#4-vllm-has-no-room-left-for-its-kv-cache)) |
| **Sharding** | FSDP2, gradient checkpointing enabled |
| **Hardware** | 4× A100 80GB **PCIe**, no NVLink, driver `570.195.03`, CUDA 12.8 |
| **Sequence** | 2048 prompt + 2048 response |

#### Run stages and validation baseline

Measured stages from the 12 August 2026 live job, in order:

| Stage | Observed |
|---|---|
| Model load and FSDP2 wrap | full state dict broadcast across 4 ranks |
| vLLM engine start | CUDA graphs captured |
| Agent-loop servers | rollout servers registered |
| Validation pass | grader scored the eval set — `acc/mean@1 = 0.05565`, minimum 2 turns per episode |
| Rollout generation | 21.1 s for the first training batch (128 prompts × 3 samples), `timing_s/gen` of step 1 |
| Weight sync | bucketed broadcast, actor to vLLM |
| Optimizer step | GRPO update against the LoRA adapters |

That first validation is the **untrained policy's baseline** on the grader, captured before any optimizer step. The eval set ran again every 5 steps, and once more at the end:

| Validation pass | `val-core/retail_grader/acc/mean@1` |
|---|---|
| before training | 0.05565 |
| after step 5 | 0.05242 |
| after step 10 | 0.05565 |
| after step 14 (final) | 0.05726 |

**This is not evidence of learning, and not evidence of harm.** The series goes down, back to baseline, then up; the whole range spans 0.005 on a grader whose baseline is near the floor, and step 10 lands on the baseline value exactly. One job of 14 steps cannot separate that from noise. All four passes are in [`evidence/validation-baseline.json`](evidence/validation-baseline.json); drawing a direction from them requires repeat runs and many more steps.

#### Steady-state training metrics across all 14 steps

The 12 August 2026 job completed all 14 planned steps. The table is generated from [`evidence/training-metrics.jsonl`](evidence/training-metrics.jsonl) by [`tools/make_steps_table.py`](tools/make_steps_table.py) rather than transcribed, so it stays synced to the source log. `s/step` is verl's own `perf/time_per_step`:

| Step | s/step | `global_seqlen/mean` | rank imbalance | `actor/entropy` | `critic/score/mean` | `actor/kl_loss` | `actor/grad_norm` |
|---|---|---|---|---|---|---|---|
| 1 | 1381.62 | 147 628 | 1 885 | 5.6864 | 0.0577 | 0.0326 | 0.0313 |
| 2 | 1391.57 | 147 906 | 2 845 | 5.7761 | 0.0551 | 0.0669 | 0.0688 |
| 3 | 1411.82 | 148 133 | 837 | 5.7379 | 0.0566 | 0.0596 | 0.0412 |
| 4 | 1413.00 | 148 756 | 3 099 | 5.7788 | 0.0563 | 0.0534 | 0.0111 |
| 5 | 1403.31 | 149 836 | 3 397 | 6.1491 | 0.0552 | 0.0501 | 0.0261 |
| 6 | 1378.17 | 148 397 | 1 985 | 5.8183 | 0.0573 | 0.0748 | 0.0526 |
| 7 | 1380.81 | 148 623 | 600 | 5.7896 | 0.0557 | 0.0789 | 0.0291 |
| 8 | 1379.47 | 148 284 | 2 521 | 5.9270 | 0.0573 | 0.0888 | 0.0252 |
| 9 | 1424.94 | 148 536 | 1 582 | 5.9374 | 0.0564 | 0.1043 | 0.0371 |
| 10 | 1409.09 | 147 899 | 839 | 5.8163 | 0.0568 | 0.1378 | 0.0349 |
| 11 | 1400.95 | 149 339 | 2 547 | 6.1412 | 0.0573 | 0.1193 | 0.0228 |
| 12 | 1420.04 | 148 335 | 2 395 | 5.8874 | 0.0551 | 0.1616 | 0.0518 |
| 13 | 1399.12 | 147 989 | 2 168 | 5.9197 | 0.0557 | 0.1804 | 0.0239 |
| 14 | 1575.99 | 149 131 | 3 130 | 6.1207 | 0.0569 | 0.2023 | 0.0554 |

**Cost is stable and predictable.** Steps 1–13 average 1399.53 s — about 23 minutes per step — with a 3.34% spread between fastest and slowest, ~148 K tokens per rank per step (about 594 K per step across the 4 ranks, `perf/total_num_tokens`), and rank-to-rank sequence-length imbalance peaking at 2.27%. Step 14 costs 1575.99 s because it also saves the final checkpoint (167.64 s, `timing_s/save_checkpoint`) and runs the final validation pass (1.87 s, `timing_s/testing`); that single step is the only outlier in the sequence. End to end the training loop took **5 h 29 m 38 s**, inside a job whose total wall time was **5 h 41 m** — the difference is image pull, Ray startup, model load and artifact upload.

**Utilisation is low, and that is the design.** `perf/mfu/actor` sits between 6.08% and 6.37%. In each step the actor update takes 681–708 s (`timing_s/update_actor`) and the two log-prob passes take 326–350 s each (`timing_s/old_log_prob`, `timing_s/ref`), while vLLM samples the 128 prompts × 3 in 19–45 s (`timing_s/gen`). Reading 6% MFU as inefficiency misreads what an RL step does.

**Nothing converged, and 14 steps is far too few to expect convergence.** `critic/score/mean` stays inside 0.0551–0.0577 across all 14 steps with no trend. `actor/kl_loss` climbs from 0.033 to 0.202, with dips at steps 3–5 and 11 — the policy moving steadily away from the reference, expected, and still small against `kl_coef=0.01`. Entropy oscillates between 5.69 and 6.15 rather than collapsing: the policy is still exploring.

### Result 4: Four compatibility image layers, two patches and six overrides resolve nine pre-loop failures

Getting the VERL job onto the first optimizer step separated into two parts: registering the three Foundry assets on a driver-compatible base image, and configuring the container runtime for the PCIe A100 memory and interconnect envelope.

**On Foundry** — register three assets and point the VERL template at them:

| Asset | What it is | Appears in the command as |
|---|---|---|
| Model | Qwen3-14B weights, registered as a Foundry dataset | `${{inputs.model}}` |
| Code | The folder shown in the Code tab above, containing `verl_rft_startup.sh` | `${{inputs.code_dataset}}` |
| Data | Training and validation JSONL | `${{inputs.train_data}}` |

The NC96ads node driver `570.195.03` caps at CUDA 12.8. Among five tested `acft-rft-training` tags, `:15` (`torch 2.10.0+cu128`, `vllm 0.19.1`, `transformers 5.8.1`) is the one whose CUDA matches; four incremental compatibility layers (`verl==0.7.1`, `accelerate==1.14.0`, FSDP2 set guard, out-of-place `dp_actor` temperature scaling) were validated in [`evidence/image-build.json`](evidence/image-build.json), and every pre-loop attempt is logged in [`evidence/run-timeline.md`](evidence/run-timeline.md) and [`docs/troubleshooting.md`](docs/troubleshooting.md).

**In the container** — the verified keys already exist, so they are plain overrides with no Hydra `+` prefix:

```
actor_rollout_ref.rollout.gpu_memory_utilization=0.6
actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=4096
actor_rollout_ref.actor.entropy_from_logits_with_chunking=True
```

`entropy_from_logits_with_chunking` is critical on a wide-vocabulary model: without it the entropy term materialises as one `[tokens, 151936]` allocation (4.37 GiB) even when `entropy_coeff=0`. On `transformers 5.8.1` and PCIe hardware, two idempotent, fail-closed source patches are also required:

```bash
python patches/01-fsdp2-set-guard/verify.py        # inspect first; writes nothing
python patches/01-fsdp2-set-guard/apply.py
python patches/02-dp-actor-out-of-place/apply.py
```

### Result 5: Offline preflight, isolated run snapshot and tests verify the job contract

The repository is executable, not just a write-up. Every cloud action runs from an isolated run snapshot and records dataset transitions before touching Azure:

| Path | Contract |
|---|---|
| [`configs/`](configs/) | JSON Schema, fail-closed example config and the six measured runtime overrides |
| [`scripts/preflight.py`](scripts/preflight.py) | Offline schema/hash gate plus a complete `code/` and `data/` upload-tree inventory; no Azure import or side effects |
| [`scripts/submit_job.py`](scripts/submit_job.py) | Runs cloud actions from an isolated run snapshot and records every dataset transition before SDK `validate` or billable `submit` |
| [`scripts/job_status.py`](scripts/job_status.py) | One read-only job query; never opens a blocking log stream |
| [`docker/Dockerfile`](docker/Dockerfile) | Consolidated CUDA-compatible image recipe with build-time compatibility gates |
| [`patches/`](patches/) | Two idempotent, fail-closed source transforms plus read-back verification |
| [`evidence/`](evidence/) | Raw structured metrics, validation passes, input/log hashes and image-build differential |
| [`tests/`](tests/) | Patch, contract, JSONL, snapshot isolation, partial-upload recovery, credential, SKU, image-tag and Hydra refusal tests |

Offline checks require no GPU, CUDA or Azure credential: `tests/test_offline.py` runs 8 standard-library `unittest` checks covering contract validation, snapshot isolation, patch idempotency and README-to-evidence parity; `pytest tests -q` runs 98 checks total (90 existing refusal/fake-SDK tests plus the 8 `unittest` checks, with 1 OS-dependent symlink test skipped when unprivileged symlinks are unavailable); and `scripts/validate_repo.py` verifies all 23 required files, 12 pinned upstream hashes (`270` train / `62` validation records), bilingual structure parity and all 14 step rows. CI runs on Python 3.11 and 3.12 without submitting a job. Full test details: [`docs/TESTING.md`](docs/TESTING.md).

### Result 6: Build 2026 agent post-training deep dive covers the three-layer Foundry stack

On 7 December 2026, the separate Build 2026 study was merged as [`Foundry-Agent-Post-Training-Deep-Dive/`](Foundry-Agent-Post-Training-Deep-Dive/) with its original README pair and slide captures kept untouched. Based on Microsoft Build 2026 sessions BRK231 and BRK232, it breaks down why agents consume 20–30× more tokens per turn than single-turn chat, how fine-tuning achieves >10× cost efficiency, and how Foundry organizes customization into three layers: Layer 1 (distillation and Managed SFT), Layer 2 (Reinforcement Fine-Tuning with verifiable graders, runnable either managed or code-first via Ray/SLIME) and Layer 3 (the Foundry Low-Level Training API with `sample()`, `forward_backward()` and `sync_weights()` on Foundry-managed GPUs). In the reported BRK232 retail-return benchmark, `Qwen3-32B` trained with the Low-Level Training API reached **86.9%** `retail_quality` (+28.8 pp over its 58.1% base) at ~$0.50/M tokens versus `GPT-5.4` at 65% ($15/M tokens), with an on-stage demo Managed Compute bill of ~$419 ($256.28 H100 + $163.13 A100). Those Build 2026 figures come from the official session materials and BRK232 repository rather than the 11–12 August 2026 single-node NC96ads test above.

### Evidence files

| File | Contents |
|---|---|
| [`evidence/training-metrics.jsonl`](evidence/training-metrics.jsonl) | ~80 metrics per step, verbatim |
| [`evidence/validation-baseline.json`](evidence/validation-baseline.json) | Grader score from each validation pass |
| [`evidence/run-manifest.json`](evidence/run-manifest.json) | Source-log SHA-256, record count, which steps were captured |
| [`evidence/image-build.json`](evidence/image-build.json) | Base/package versions, compatibility probe before/after, four layer digests |
| [`evidence/sdk-demo-runs.jsonl`](evidence/sdk-demo-runs.jsonl) | Terminal state, duration, topology and outputs for Hello World, SFT and VERL GRPO |
| [`evidence/input-manifest.jsonl`](evidence/input-manifest.jsonl) | Bytes and SHA-256 for all 12 files in the uploaded sample tree; 270/62 dataset counts |
| [`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl) | Sanitized family/regional quota observation and node-capacity arithmetic |
| [`evidence/run-timeline.md`](evidence/run-timeline.md) | Per compatibility attempt: what changed and which runtime stage was reached |

The steady-state table and four validation numbers are generated from those files. Earlier compatibility attempts that ended before the optimizer loop emitted no metric rows; their diagnostic signatures are retained in [`docs/troubleshooting.md`](docs/troubleshooting.md). Environment identifiers are redacted; no numeric value is altered.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests of step 1 (`unittest`, `pytest`, `validate_repo.py`) | Your machine | under 5 seconds for the three commands | no Azure charge |
| Offline preflight and job plan (step 3) | Your machine | not recorded | no Azure charge |
| Compatibility image build, four layers on `acft-rft-training:15` (step 4) | Azure Container Registry quick builds | not recorded | not priced: no build time recorded |
| Dataset upload and SDK `validate` (step 4) | Foundry project storage | not recorded | not priced: `validate` creates no compute job |
| `hello-world` job `sdk-hello-world-a5b1` | Foundry Compute, 1 × `Standard_NC96ads_A100_v4` (4 × A100 80 GB PCIe), `polandcentral` | 7 m 38 s | 2.43 USD |
| `quickstart-sft` job `sft-lora-862f`, LoRA SFT on `Qwen/Qwen3-14B` | Same node size and region | 2 h 09 m 52 s (2 h 04 m 48 s running) | 41.34 USD |
| Probe jobs `node-probe-*` on the job history screenshot | Same node size and region | 1 m 25 s to 2 m 28 s each; 10 m 33 s for the 6 jobs shown | 3.36 USD |
| Compatibility attempts 1–9 of the GRPO job | Same node size and region | attempts 2–9: 2 m 13 s to 19 m 31 s of container running time each, 55 m 39 s together; attempt 1 not recorded | 17.72 USD for the 55 m 39 s |
| `rft-with-verl` job `verl-rft-dpactor-f3e1`, 14 GRPO steps on `Qwen/Qwen3-14B` | Same node size and region | 5 h 41 m (training loop 5 h 29 m 38 s) | 108.55 USD |
| Metric extraction and step table (step 6) | Your machine | not recorded | no Azure charge |

The priced rows add up to 9 h 04 m 42 s of node time and 173.40 USD at list price; the three SDK demo jobs alone are 7 h 58 m 30 s and 152.32 USD.

Where these come from: the job names and times of the three SDK demos are the `jobName`, `duration`, `runningDuration` and `trainingLoopDuration` fields of [`evidence/sdk-demo-runs.jsonl`](evidence/sdk-demo-runs.jsonl), and the 5 h 41 m of the GRPO job also shows on the [job Details screenshot](images/portal-job-details.png). The probe-job durations are read from the [job history screenshot](images/portal-training-job-list.png), which shows part of the history. The attempt times are the `Running` column of [`evidence/run-timeline.md`](evidence/run-timeline.md), counted from the running state to the terminal state, so queueing and image pull are not in them. The node size is `computeClusterSku` in that JSONL file and the instance type `Singularity.NC96ad_A100_v4-n1` on the job Details screenshot; the probe jobs show the same NC96ad A100 instance type, [`docs/troubleshooting.md`](docs/troubleshooting.md) records the attempts on one managed NC96ads A100 v4 node, and [`evidence/compute-quota.jsonl`](evidence/compute-quota.jsonl) records the region `polandcentral` with the tested compute. The offline-test time was measured on 9 December 2026 on a Windows machine with Python 3.13.17, 3 runs of each command: at most 0.5 s for `unittest`, 3.8 s for `pytest` and 0.1 s for `validate_repo.py`; `git clone` and `pip install` were not timed. The price is the Linux pay-as-you-go list price of `Standard_NC96ads_A100_v4` in `polandcentral`, 19.1 USD per hour, from the Azure Retail Prices API, read 8 December 2026; cost = hours × that price, rounded to cents. The figures do not include storage, network, container registry builds, node time outside the recorded job and container times, or discounts; the Azure bill was not read. The ~$419 in Result 6 is the Managed Compute cost Microsoft showed for its Build 2026 demo, not a cost of these runs.

## Architecture, memory budget and interconnect

Four roles share the same four GPUs. The actor trains, vLLM generates, the grader scores, and the reference policy anchors the KL term. After each optimizer step the updated actor weights are pushed into the running vLLM engine.

```mermaid
flowchart TB
    subgraph node["one node · 4 x A100 80GB PCIe"]
        direction LR
        subgraph train["training side · FSDP2"]
            ACT["actor<br/>Qwen3-14B + LoRA"]
            REF["reference policy<br/>KL anchor"]
        end
        subgraph infer["inference side · vLLM"]
            ROLL["rollout engine<br/>agent-loop servers"]
        end
        RM["reward model<br/>grader"]
    end

    ACT -->|"weight sync<br/>bucketed broadcast"| ROLL
    ROLL -->|"sampled episodes<br/>n=3 per prompt"| RM
    RM -->|"rewards"| ACT
    REF -.->|"log-prob for KL"| ACT

    style ACT fill:#e3f2fd,stroke:#1976d2
    style ROLL fill:#f3e5f5,stroke:#7b1fa2
    style RM fill:#fff3e0,stroke:#f57c00
    style node fill:#fafafa,stroke:#bbb
```

The two arrows that dominate engineering effort are the **weight sync** — actor to vLLM, which moves a 3.11 GB embedding tensor — and the **KL log-prob pass**, which materialises a `[tokens, 151936]` logits tensor.

### The memory budget

On an 80 GB card with tensor parallel = 1, vLLM loads a **full copy** of the 14B model on every GPU ([docs/troubleshooting.md](docs/troubleshooting.md#4-vllm-has-no-room-left-for-its-kv-cache)):

| Consumer | Size | Source |
|---|---|---|
| vLLM reservation at `gpu_memory_utilization=0.6` | not recorded | derived: fraction × usable VRAM |
| → KV cache remainder | not recorded | derived: reservation minus a full 14B weight copy |
| FSDP actor process | **26.7–27.8 GB** | **measured** — `perf/max_memory_reserved_gb`, 14 steps |
| Free headroom | ~4 GB | remainder; absorbs the transient logits tensor (~3.9 GiB in [docs/troubleshooting.md](docs/troubleshooting.md#6-entropy-is-computed-even-when-its-coefficient-is-zero)) |

Only the actor row is instrumented. The vLLM and KV-cache rows follow from the configured fraction and model size, and are marked derived rather than per-component telemetry.

Two sizing limits apply on this hardware:

**The fraction is not a free knob.** Lowering it starves the KV cache — at `0.4` the engine reports needing 6.25 GiB and finding 1.96 GiB. Raising it starves the actor, whose log-prob pass needs a 4.37 GiB transient at vocab 151936. The working value here is `0.6`, and the window is narrow.

**Wide vocabularies cost more than parameter count suggests.** At vocab 151936 the embedding tensor alone is `151936 × 5120 × 4 B ≈ 3.11 GB` in fp32, exceeding the default 2048 MB weight-transfer bucket; the entropy term over the same vocabulary creates the 4.37 GiB transient.

### Interconnect: what is actually available

On PCIe A100s under a hypervisor, `cudaDeviceEnablePeerAccess` fails with CUDA error 217. Both of NCCL's fast intra-node transports call it — peer-to-peer and the shared-memory transport in `shm.cc:590`. Collectives fall back to the socket transport:

```bash
export NCCL_P2P_DISABLE=1
export NCCL_SHM_DISABLE=1
export NCCL_DEBUG=INFO      # prints the transport actually selected
```

On this class of node, collective bandwidth is TCP-bound. Single-node GRPO stays viable because the dominant communication is periodic weight sync rather than per-step multi-node gradient all-reduce.

## Steps

These steps reproduce the offline checks locally and, with authorized access to the preview sample and Azure quota, validate and submit the VERL GRPO job.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code, install pinned packages, run offline `unittest`, `pytest` and repo gate | `git clone`, `pip install -r requirements-dev.txt`, `python -m unittest discover -s tests`, `python -m pytest tests -q`, `python scripts/validate_repo.py` | under 1 minute |
| 2 | your machine | fetch the pinned preview sample commit and create a local config | `git fetch --depth 1 origin 018d095f508280efce9e79c4b19fc941d7361b30`, `cp configs/foundry-job.example.json configs/foundry-job.local.json` | not recorded |
| 3 | your machine | run offline preflight and render the job plan (`sideEffects: []`) | `python scripts/preflight.py ...`, `python scripts/submit_job.py --action plan ...` | not recorded |
| 4 | Azure ACR and Foundry | build the CUDA 12.8 compatibility image, upload datasets and run SDK `validate` | `az acr build ...`, `python scripts/submit_job.py --action validate ...` | not recorded |
| 5 | Foundry Compute (billable GPU) | submit the job and query status non-blockingly | `python scripts/submit_job.py --action submit ...`, `python scripts/job_status.py ...` | 5h 41m for 14-step VERL GRPO (7m 38s Hello World; 2h 09m 52s SFT) |
| 6 | your machine | parse the captured console log and regenerate the step table | `python tools/extract_training_evidence.py ...`, `python tools/make_steps_table.py ...` | not recorded |

Step 5 shows recorded job durations ([evidence/sdk-demo-runs.jsonl](evidence/sdk-demo-runs.jsonl)); the step 1 time is an estimate for a first run, not a measurement.

Prerequisites:

- **Source access.** An authorized GitHub identity with access to `microsoft-foundry/custom-code-training` is required for steps 2–5. Public tests and evidence in step 1 work without it.
- **Quota and compute.** Azure Machine Learning dedicated vCPU quota (`standardNCADSA100v4Family` and `TotalDedicatedCores`) with at least 96 vCPUs free per `Standard_NC96ads_A100_v4` node, plus a provisioned Foundry Compute cluster (`provisioningState=Succeeded`).
- **Identity and RBAC.** A user-assigned managed identity (`uamiId`) and project identity with `AcrPull` on the target registry and write access through `storageConnectionName`.
- **Tools.** Python 3.11 or 3.12 (CI matrix), Git with Git LFS, Azure CLI with the `quota` extension for quota checks, and `requirements-dev.txt` (`azure-ai-projects==2.3.0a20260525001`, `azure-identity==1.26.0b2`, `pytest==9.1.1`).

### 1. Get the code and run the offline tests

```bash
git lfs version
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
git -C david-share sparse-checkout set Deep-Learning/AI-Foundry-Custom-Code-Training .github/workflows
git -C david-share lfs pull --include="Deep-Learning/AI-Foundry-Custom-Code-Training/**"
cd david-share/Deep-Learning/AI-Foundry-Custom-Code-Training
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --no-input -r requirements-dev.txt
python -m unittest discover -s tests
python -m pytest tests -q
python scripts/validate_repo.py
```

The last three commands need no GPU, CUDA or Azure credential and end with:

```text
Ran 8 tests in <n>s

OK
98 passed, 1 skipped
REPO_GATE=PASS
```

### 2. Fetch the pinned upstream sample and create a local config

The training adapter consumes source and datasets from the access-controlled preview repository; they are not redistributed here. A `404` while fetching means source access has not been granted; stop rather than substituting an unrelated implementation.

```bash
git init upstream-custom-code-training
git -C upstream-custom-code-training remote add origin https://github.com/microsoft-foundry/custom-code-training.git
git -C upstream-custom-code-training fetch --depth 1 origin 018d095f508280efce9e79c4b19fc941d7361b30
git -C upstream-custom-code-training checkout --detach FETCH_HEAD
cp configs/foundry-job.example.json configs/foundry-job.local.json
```

The measured lineage is fixed to commit `018d095f508280efce9e79c4b19fc941d7361b30`. If the preview repository no longer exposes that object, compare the 12 file hashes in [`docs/method-and-lineage.md`](docs/method-and-lineage.md) before treating a new run as the same lineage.

### 3. Run offline preflight and job plan

Replace every `<...>` in `configs/foundry-job.local.json`, then run the offline gate before authenticating or making any cloud call:

```bash
python scripts/preflight.py \
    --config configs/foundry-job.local.json \
    --overrides configs/verified-overrides.json \
    --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl \
    --write-plan run-output/preflight.json

python scripts/submit_job.py --action plan \
    --config configs/foundry-job.local.json \
    --overrides configs/verified-overrides.json \
    --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl
```

Expected output fields (`sideEffects: []`):

```text
"status": "PREFLIGHT_PASS"
"sideEffects": []
train records: 270, validation records: 62, input hashes: 12
```

### 4. Build the image, validate and submit

Build the consolidated CUDA 12.8 image in Azure Container Registry, then run `validate` and `submit` as separate gates:

```bash
# Build the CUDA 12.8 compatibility image from repository root.
az acr build --registry <your-registry-name> --image verl-rft:cu128-verified --file docker/Dockerfile .

# Upload versioned code/data assets and run validate().try_raise(); does not create a job.
python scripts/submit_job.py --action validate <same --config/--overrides/--sample-dir args>

# Request GPU execution. Check quota, capacity and idle-shutdown policy first.
python scripts/submit_job.py --action submit <same --config/--overrides/--sample-dir args>
```

For either cloud action, the adapter first copies the config, overrides, expected manifest and complete `code/` and `data/` trees into one isolated run snapshot. The second preflight and both uploads read only that snapshot. The evidence file is written before the first cloud call and after every dataset transition (`PENDING` → `UPLOADING` → `UPLOADED`). On failure it records every potentially created dataset version (and, on uncertain submit timeouts, the requested job name before RPC) so the operator inspects before retrying; automatic deletion is disabled to avoid removing assets referenced by another job. `--tenant-id` is accepted only with `--credential azure-cli`; `DefaultAzureCredential` remains available for managed identity, workload identity and service-principal environments. Complete build, RBAC and recovery instructions are in [`docs/reproduction.md`](docs/reproduction.md).

### 5. Monitor the job and extract metrics

Query status with a single read-only call rather than a blocking stream, then extract structured metrics once the console log is saved:

```bash
python scripts/job_status.py --config configs/foundry-job.local.json --job-name <job-name>
python tools/extract_training_evidence.py --log <captured-console-log> --out run-output/metrics
python tools/make_steps_table.py --metrics run-output/metrics/training-metrics.jsonl
```

### Tools and compatibility notes

| Tool | What it does |
|---|---|
| [`tools/extract_training_evidence.py`](tools/extract_training_evidence.py) | Parses a captured job log into the JSON under `evidence/`, redacting environment identifiers without touching any numeric value |
| [`tools/make_steps_table.py`](tools/make_steps_table.py) | Regenerates the steady-state table above from `evidence/training-metrics.jsonl` |
| [`tools/inspect_config_path.ps1`](tools/inspect_config_path.ps1) | Reconstructs a key's real dotted path from a runtime config dump |
| [`tools/scan_job_log.ps1`](tools/scan_job_log.ps1) | Filters multi-MB job logs; collapses repeated spam so the first exception is visible |

The two PowerShell tools read UTF-16LE because PowerShell 5.1 `*>` redirection writes UTF-16, where ordinary grep tooling silently reports zero matches. Compatibility notes for the tested stack are in [`docs/troubleshooting.md`](docs/troubleshooting.md) and per-attempt runtimes are in [`evidence/run-timeline.md`](evidence/run-timeline.md).

### If a step stops

| You see | Do |
|---|---|
| GitHub `404` when fetching `microsoft-foundry/custom-code-training` | Confirm your GitHub identity has preview access; do not substitute an unrelated sample |
| `PREFLIGHT_FAIL: placeholder remains at ...` | Replace every `<...>` value in `configs/foundry-job.local.json` |
| `PREFLIGHT_FAIL: environmentImage must not use the mutable :latest tag` | Pin `environmentImage` by an explicit tag or `@sha256:<64-hex>` digest |
| `PREFLIGHT_FAIL: verified Hydra overrides target existing keys and must not start with '+'` | Remove the `+` prefix and use `actor_rollout_ref.rollout.checkpoint_engine.update_weights_bucket_megabytes=4096` |
| `PREFLIGHT_FAIL: input drift from measured lineage` or `complete upload tree drift` | Verify the upstream checkout is at commit `018d095f508280efce9e79c4b19fc941d7361b30` and has no extra files under `code/` or `data/` |
| `SUBMIT_FAIL: --tenant-id requires --credential azure-cli` | Pass `--credential azure-cli` when specifying `--tenant-id`, or omit `--tenant-id` with `DefaultAzureCredential` |
| `SUBMIT_FAIL: Foundry SDK is not installed` | Activate `.venv` and run `python -m pip install --no-input -r requirements-dev.txt` |
| Submit timeout or failure after dataset upload | Inspect `recovery.potentiallyCreatedJobs` with `scripts/job_status.py` and `recovery.potentiallyCreatedDatasetVersions` before retrying |
| `CUDA driver too old (found version 12080)` | Use the `acft-rft-training:15` CUDA 12.8 base image pinned in `docker/Dockerfile` |
| `Parameter.__new__() got an unexpected keyword argument '_is_hf_initialized'` or `'set' object is not subscriptable` | Build with `accelerate==1.14.0` (`--no-deps`) and apply `patches/01-fsdp2-set-guard/apply.py` |
| `Cuda failure 217 'peer access is not supported'` | Set both `NCCL_P2P_DISABLE=1` and `NCCL_SHM_DISABLE=1` with `NCCL_DEBUG=INFO` |
| `KV cache is needed, but only ... available`, `too large for the 2048 MB bucket`, `OutOfMemoryError` in `entropy_from_logits`, or `SqueezeBackward1 ... modified inplace` | Apply all six overrides in `configs/verified-overrides.json` and `patches/02-dp-actor-out-of-place/apply.py`; see [`docs/troubleshooting.md`](docs/troubleshooting.md) |
