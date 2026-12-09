# Hyperlight and MXC on Windows 11: Native Sandbox Smoke Tests and Two AIPC Agent Execution Paths

[![Stack](https://img.shields.io/badge/stack-MXC%20%2B%20Hyperlight%20%2B%20MAF-0078D4)](#purpose)
[![Environment](https://img.shields.io/badge/Windows%2011-build%2026200%20%C2%B7%20WHP-0078D4)](#results)
[![Verified](https://img.shields.io/badge/verified-2026--06--08%20to%202026--07--06-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Running AI agents that execute tools and generated code on Windows requires containment without forcing every workstation onto WSL or Docker. This folder combines two sets of hands-on Windows tests based on Microsoft Build 2026 [BRK262](https://build.microsoft.com/en-US/sessions/BRK262): smoke tests of [Microsoft Execution Containers (MXC)](https://github.com/microsoft/mxc), [Hyperlight](https://github.com/hyperlight-dev/hyperlight), and [Hyperlight Sandbox](https://github.com/hyperlight-dev/hyperlight-sandbox) run on 8 June 2026, and the earlier [`AIPC-Hybrid-Agent-Framework-Evaluation/`](AIPC-Hybrid-Agent-Framework-Evaluation/README.md) chapter merged into this folder on 7 December 2026 (original files and 20 June to 6 July 2026 dates preserved intact). Together they answer five questions:

1. Can MXC `processcontainer` run a Windows command without WSL or Docker, and can it run host Python or Node.js on Windows 11 build 26200?
2. Can the MXC `hyperlight` backend run Python, `numpy`, and `pandas` inside a hardware-isolated micro-VM on Windows without WSL or Docker?
3. Does the standalone `hyperlight-sandbox` Python SDK (`wasm` backend) execute code on the same nested-virtualization Windows 11 VM?
4. In the merged AIPC evaluation, how does Path A (Microsoft Agent Framework with Hyperlight CodeAct) compare with LangChain and LangGraph, and does `hyperlight-unikraft` persist Python state across turns?
5. In the merged AIPC evaluation, which MXC `0.7.0` ProcessContainer policies actually enforce on stock Windows 11 (`appcontainer-dacl` fallback tier)?

The answers are under [Results](#results). Full Build 2026 BRK262 walkthrough slides, threat model, Hyperlight family table, and platform matrix are in [`docs/RESULTS.md`](docs/RESULTS.md); the AIPC two-path evaluation code, policies, and logs live in [`AIPC-Hybrid-Agent-Framework-Evaluation/README.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README.md); offline verification checks are in [`docs/TESTING.md`](docs/TESTING.md). To reproduce the checks on Windows, follow the [Steps](#steps).

<img src="images/brk262-mxc-architecture.png" width="900" alt="Microsoft Build 2026 BRK262 Slide 31, Microsoft Execution Containers (MXC). Left: MXC is a policy-driven execution layer that lets developers declare security requirements, match them to IT and system policies, and translate them into native OS primitives. Right: the agent Copilot CLI passes a SandboxPolicy to the SDK (Lifecycle, Discovery / Observability), the SDK passes a schema-validated ContainerConfig (JSON) to mxc-exec, mxc-exec dispatches by containment type to the Process, Container or VM backend, and the backend enforces through the OS primitives Principals, Resources, Devices, IPC and UI.">

What the figure shows: Microsoft's MXC architecture slide from Microsoft Build 2026 [BRK262](https://build.microsoft.com/en-US/sessions/BRK262) (Slide 31). An agent, here Copilot CLI, states its intent as a cross-platform SandboxPolicy; the MXC SDK turns it into a schema-validated ContainerConfig (JSON); the native binary `mxc-exec` dispatches it by containment type to a Process, Container or VM backend; and the backend enforces the boundary through OS API calls on Principals, Resources, Devices, IPC and UI. Results 1 and 2 below test two MXC backends, `processcontainer` and `hyperlight`.

Four things to know before you start: all results reflect software state as of 8 June to 6 July 2026 on Windows 11 build 26200; MXC is early preview and not a production security boundary, [`CreateProcessInSandbox`](https://learn.microsoft.com/en-us/windows/win32/secauthz/createprocessinsandbox) and the MXC `hyperlight` backend are experimental (x86_64 only, no guest network), and Hyperlight is pre-1.0; the root smoke runs are N=1 tests on an Azure `Standard_D8s_v5` VM with nested virtualization; and `AIPC-Hybrid-Agent-Framework-Evaluation/` preserves its original structure and evidence logs, while `.json` policy/config files in a clone without Git LFS smudge remain LFS pointers until pulled.

## Results

Five results, in the order of the work:

1. [MXC processcontainer runs echo in 29 ms](#result-1-mxc-processcontainer-runs-echo-in-29-ms): under schema `0.4.0-alpha`, `cmd.exe` echo finished in 29 ms (exit 0) without WSL or Docker; `0.6.0-alpha` BaseContainer returned `E_NOTIMPL` (missing velocity keys 61389575 and 61155944), and host Python (-1073741515) and Node.js (-1073741502) failed under `0.4.0-alpha`.
2. [MXC hyperlight runs Python and numpy in 221 ms](#result-2-mxc-hyperlight-runs-python-and-numpy-in-221-ms): `wxc-exec.exe --experimental` ran CPython `3.12.0` on a 656 MiB Unikraft micro-VM snapshot in 221 ms (`call=105.9ms`, exit 0) and computed `{'x': 10, 'y': 30}` with `numpy` and `pandas`.
3. [Hyperlight Sandbox Python SDK creates a sandbox in 63.6 ms but fails to run in nested virtualization](#result-3-hyperlight-sandbox-python-sdk-creates-a-sandbox-in-636-ms-but-fails-to-run-in-nested-virtualization): `hyperlight-sandbox` `0.4.0` created `Sandbox(backend="wasm")` in 63.6 ms, then all 5 execution tests failed with `Surrogate process creation failed`.
4. [AIPC Path A pairs MAF with Hyperlight CodeAct and 4-turn stateful Unikraft](#result-4-aipc-path-a-pairs-maf-with-hyperlight-codeact-and-4-turn-stateful-unikraft): Path A evaluates 3 frameworks across 7 scripts with 4 narrow host tools, and the `hyperlight-unikraft` prototype persisted variables and a `pandas` DataFrame across 4 turns (62 ms init, 36 ms Turn 1 with 152 ms restore, 3 ms Turn 2, 182 ms Turn 3, 11 ms Turn 4, `df_sum=252`).
5. [AIPC Path B enforces ui.disable and readwritePaths on appcontainer-dacl, not per-field UI toggles](#result-5-aipc-path-b-enforces-uidisable-and-readwritepaths-on-appcontainer-dacl-not-per-field-ui-toggles): on MXC `0.7.0` (`appcontainer-dacl`, 10 reported `canBlock*` flags), `ui.disable=true` blocked the process (-1073741502), `readwritePaths` allowed writes only to the declared directory, and all 7 single-variable UI runs yielded the same 4 passes and 5 failures across 9 Win32 probes.

Where they come from: results 1 to 3 come from the 8 June 2026 Windows 11 build 26200 smoke tests on an Azure `Standard_D8s_v5` VM (8 vCPU, 32 GB RAM, Hyper-V/WHP), recorded in [`docs/RESULTS.md`](docs/RESULTS.md), [`hyperlight-sandbox-direct-test.log`](hyperlight-sandbox-direct-test.log), and 40 logs in [`mxc-windows-smoke/`](mxc-windows-smoke/) (43 logs and 6 scripts total with root). Results 4 and 5 come from the 20 June to 6 July 2026 runs in [`AIPC-Hybrid-Agent-Framework-Evaluation/README.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README.md), [`AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fy27_hyperlight_unikraft_stateful_demo_20260629.log`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fy27_hyperlight_unikraft_stateful_demo_20260629.log), [`mxc_sdk_0_7_probe_raw.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/mxc_sdk_0_7_probe_raw.txt), [`task_rbac_policy_probe_summary.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/task_rbac_policy_probe_summary.txt), [`capability_catalog_summary.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/capability_catalog_summary.md), and [`singlevar_capability_matrix.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/singlevar_capability_matrix.md).

### Result 1: MXC processcontainer runs echo in 29 ms

On 8 June 2026, `wxc-exec.exe` launched `cmd.exe` inside an AppContainer with Win32k mitigation and UI Job Object under schema `0.4.0-alpha` (`mxc-windows-smoke/retest-02-processcontainer-echo.log`):

```text
AppContainerSID: S-1-15-2-765016552-963608011-301857611-2469397557-874068371-312889715-2281680143
No BFS paths to configure.
Win32k mitigation applied to child process
Process created successfully (PID: 24044)
UI Job Object assigned to child process
MXC_PROCESSCONTAINER_ECHO_ONLY_OK
Runner completed in 29ms
Exit code: 0 (0x00000000)
```

Limits observed on the same build 26200 host: schema `0.6.0-alpha` (`retest-03-processcontainer-basecontainer.log`) and the official Python sample (`retest-official-mxc-python-sample.log`) failed because `Experimental_CreateProcessInSandbox` returned `E_NOTIMPL` (velocity keys `61389575` and `61155944` disabled). Schema `0.4.0-alpha` with filesystem paths (`retest-official-mxc-python-sample-04.log`) failed because `bfscfg.exe` was absent; without filesystem paths (`retest-python-node-summary.log`, `retest-05-comprehensive.log`), host Python 3.12.6 exited `-1073741515` (`0xC0000135`) and Node.js v20.18.0 exited `-1073741502` (`0xC0000142`, relative) or `-1` (`0x80070005`, absolute).

### Result 2: MXC hyperlight runs Python and numpy in 221 ms

On 8 June 2026, `wxc-exec.exe --setup-hyperlight` pulled the Unikraft `v0.9.0` kernel and initrd via OCI registry API without Docker or Podman and created a 656 MiB sparsified snapshot (`mxc-windows-smoke/hyperlight-setup.log`). Executing `hyperlight_hello.json` (`retest-04-hyperlight.log`) and the comprehensive `numpy`/`pandas` check (`retest-05-comprehensive.log`) succeeded inside a Hyper-V/WHP micro-VM:

```text
MXC_HYPERLIGHT_OK
hyperlight: run ok (restore=0.0ms call=105.9ms exit=0)
Runner completed in 221ms
Exit code: 0 (0x00000000)
---
MXC_HYPERLIGHT_COMPREHENSIVE_OK Python 3.12.0 on Unikraft
{'x': 10, 'y': 30}
```

Limits: requires `--experimental` and Hyper-V/WHP on x86_64, has no guest network, and `createConfigFromPolicy` in `@microsoft/mxc-sdk` rejected `hyperlight` directly (`sdk-probe.log`), so the working entry point is `wxc-exec.exe --experimental`.

### Result 3: Hyperlight Sandbox Python SDK creates a sandbox in 63.6 ms but fails to run in nested virtualization

On 8 June 2026, `test_hyperlight_sandbox.py` tested `hyperlight-sandbox` `0.4.0` (`hyperlight-wasm` path, independent of MXC's `hyperlight-unikraft` path) on Python 3.12.6 (`hyperlight-pip-install.log`, `hyperlight-wasm-install.log`, `hyperlight-sandbox-direct-test.log`):

```text
=== TEST 1: Import & Create Sandbox ===
Import OK
Sandbox created in 63.6 ms
=== TEST 2: Simple print ===
FAIL: Failed to create sandbox: failed to load Wasm runtime: Internal Hyperlight VM error: Create VM error: VM operation error: Failed to create vm: Surrogate process creation failed: Failed to get SurrogateProcessManager
```

TEST 1 succeeded in 63.6 ms, while all 5 execution checks (TEST 2 print, TEST 3 math, TEST 4 tool dispatch, TEST 5 snapshot and restore, TEST 6 network block) hit the same surrogate-process failure under nested virtualization. Physical-host Windows execution was not tested in the root smoke run.

### Result 4: AIPC Path A pairs MAF with Hyperlight CodeAct and 4-turn stateful Unikraft

The merged [`AIPC-Hybrid-Agent-Framework-Evaluation/`](AIPC-Hybrid-Agent-Framework-Evaluation/README.md) chapter compares 3 frameworks (LangChain, LangGraph, and Microsoft Agent Framework) across 7 scripts in `scenarios/` and `portal/`, and registers 4 narrow host tools (`read_csv`, `list_host_files`, `host_system_info`, `capture_screenshot`) with `HyperlightCodeActProvider` in [`portal/sandbox_api.py`](AIPC-Hybrid-Agent-Framework-Evaluation/portal/sandbox_api.py). As of the 20 June 2026 source scan, MAF does not invoke MXC directly (`MXC_MATCH_COUNT=0`).

On 29 June 2026 on Windows build 26200 (`winvm2`, WHP enabled), reproducing [`hyperlight-dev/hyperlight-unikraft`](https://github.com/hyperlight-dev/hyperlight-unikraft/blob/proto/stateful-demo/host/src/bin/stateful_demo.rs) branch `proto/stateful-demo` (commit `ced2b301`) proved Python state persists across 4 turns when the micro-VM is not reset between calls (`fy27_hyperlight_unikraft_stateful_demo_20260629.log`):

| Turn | Action | Measured time | Output |
|---|---|---|---|
| Init | Create `pyhl::Runtime` | 62 ms | runtime created |
| Turn 1 | Define `x = 42`, `y = 'hello from turn 1'` | 36 ms (includes 152 ms restore) | `x = 42, y = 'hello from turn 1'` |
| Turn 2 | Compute `z = x * 2` and read `y` | 3 ms | `z = x * 2 = 84`, `y` preserved |
| Turn 3 | Import `pandas`, build DataFrame `[x, z, x+z]` | 182 ms | values `42`, `84`, `126` |
| Turn 4 | Sum DataFrame column `val` | 11 ms | `x=42, z=84, df_sum=252` |

Limits: stateful execution was verified on a prototype branch and is not yet integrated into MXC mainline.

### Result 5: AIPC Path B enforces ui.disable and readwritePaths on appcontainer-dacl, not per-field UI toggles

On 5 and 6 July 2026, `@microsoft/mxc-sdk@0.7.0` (`wxc-exec.exe --probe`) reported `tier: "appcontainer-dacl"`, `needsDaclAugmentation: true`, `bfscfgPresent: false`, `bfsCompiledIn: false`, and 10 `canBlock*` UI capability flags (`mxc_sdk_0_7_probe_raw.txt`). Native verification used [`win32_capability_probe.c`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/examples/win32_capability_probe.c) (9 Win32 API probes) and filesystem write policies:

| Policy test | Setting | Exit or outcome | Evidence |
|---|---|---|---|
| Task lockdown | `ui.disable=true` (`Task-Text-Lockdown`) | exit `-1073741502`, process blocked | [`task_rbac_policy_probe_summary.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/task_rbac_policy_probe_summary.txt) |
| Drawing UI | `ui.disable=false` (`drawing-ui`, `gdi-minimal`, `broad-ui`) | exit `0` for all three; `gdi-minimal` and `broad-ui` pass 4 of 9 probes (host baseline 7 of 9); `drawing-ui` recorded no probe result (0 pass, 0 fail) | [`capability_catalog_summary.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/capability_catalog_summary.md), [`task_rbac_policy_probe_summary.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/task_rbac_policy_probe_summary.txt) |
| Single-variable UI matrix | 7 runs: base locked plus 6 individual UI toggles | identical across all 7 runs (4 pass, 5 fail) | [`singlevar_capability_matrix.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/singlevar_capability_matrix.md) |
| Filesystem scope | `readwritePaths` vs baseline / `readonlyPaths` / other dir | `MXC_FS_WRITE_ALLOWED` only on declared dir; others `Access is denied` or DACL error | [`fs_policy_02_readwrite_allowed.log`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fs_policy_02_readwrite_allowed.log) |

Limits: on stock Windows 11 (`appcontainer-dacl`), per-field toggles (`ui.clipboard`, `ui.injection`, `isolation`, `desktopSystemControl`, `systemSettings`, `ime`) are schema-level declarations rather than runtime enforcement. Network policy results (`curl` returning `mxc_http:000` exit 6 under block vs `mxc_http:200` exit 0 under allow) are documented in [`AIPC-Hybrid-Agent-Framework-Evaluation/README.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README.md), but their two raw logs (`03_network_block.log`, `04_network_allow.log`) are not checked into `mxc/evidence/`; `pip` install failed earlier on BFS filesystem setup (`pip_policy_probe_summary.txt`).

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| MXC SDK install, 8 June 2026 (`npm install @microsoft/mxc-sdk`) | Azure `Standard_D8s_v5` VM (8 vCPU, 32 GB RAM), Windows 11 build 26200, nested virtualization | 3 s at the first install, 1 s at the retest | not computed: the price list used has no `Standard_D8s_v5` |
| Hyperlight snapshot setup, 8 June 2026 (`wxc-exec.exe --setup-hyperlight`, 656 MiB snapshot) | same `Standard_D8s_v5` VM | not recorded | not computed: the price list used has no `Standard_D8s_v5` |
| MXC smoke runs, 8 June 2026 (`processcontainer` echo, `hyperlight` hello, the 7 checks of `node test_mxc_comprehensive.mjs`; results 1 and 2) | same `Standard_D8s_v5` VM | 29 ms for the echo, 221 ms for the hyperlight hello, 1.23 s for the 7 checks | not computed: the price list used has no `Standard_D8s_v5` |
| Hyperlight Sandbox SDK check, 8 June 2026 (`pip install`, `python test_hyperlight_sandbox.py`; result 3) | same `Standard_D8s_v5` VM | 63.6 ms to create the sandbox; the installs and the whole script not recorded | not computed: the price list used has no `Standard_D8s_v5` |
| Stateful `hyperlight-unikraft` demo, 29 June 2026 (`stateful-demo.exe`; result 4) | `winvm2`, Windows build 26200, WHP enabled; machine size not recorded | 62 ms to create the runtime, then 36, 3, 182 and 11 ms for the 4 turns | not computed: machine size not recorded |
| MXC `0.7.0` policy probes, 5 and 6 July 2026 (`wxc-exec.exe`, `NativeWin32CapabilityProbe.exe`; result 5) | Windows 11 on the `appcontainer-dacl` tier; machine not recorded | not recorded; the summary files hold start times only | not computed: machine not recorded |
| Path A framework scripts and portal (7 scripts in `scenarios/` and `portal/`; result 4) | AIPC VM (Windows 11, NPU), a Linux D4s_v5 portal VM in East Asia, Azure OpenAI gpt-5.4 through APIM | not recorded | not computed: the price list used has no D4s_v5; token use not recorded |
| Offline tests (step 1, `python -m unittest discover -s tests`) | your machine; measured on Windows with Python 3.13.17 | under 1 second (20 tests) | no Azure charge |

Where these come from: the install times are the lines npm prints in [`mxc-npm-install.log`](mxc-windows-smoke/mxc-npm-install.log) ("added 4 packages in 3s") and [`retest-npm-install.log`](mxc-windows-smoke/retest-npm-install.log) ("in 1s"); 29 ms and 221 ms are the runner lines of [`retest-02-processcontainer-echo.log`](mxc-windows-smoke/retest-02-processcontainer-echo.log) and [`retest-04-hyperlight.log`](mxc-windows-smoke/retest-04-hyperlight.log); 1.23 s is the span between the first and the last timestamp of [`retest-05-comprehensive.log`](mxc-windows-smoke/retest-05-comprehensive.log) (11:13:44.943 to 11:13:46.173 UTC); 63.6 ms is TEST 1 of [`hyperlight-sandbox-direct-test.log`](hyperlight-sandbox-direct-test.log); the turn times are the output in [`fy27_hyperlight_unikraft_stateful_demo_20260629.log`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fy27_hyperlight_unikraft_stateful_demo_20260629.log); the offline tests were timed on 8 December 2026 (20 tests in 0.381 s, 0.54 s with Python start-up). [`hyperlight-setup.log`](mxc-windows-smoke/hyperlight-setup.log), [`hyperlight-pip-install.log`](hyperlight-pip-install.log) and [`hyperlight-wasm-install.log`](hyperlight-wasm-install.log) print no duration. The machines are those listed in [`docs/RESULTS.md`](docs/RESULTS.md#running-on-azure) and in the chapter's [Running on Azure](AIPC-Hybrid-Agent-Framework-Evaluation/README.md#running-on-azure) table. Prices come from the Azure Retail Prices API (Linux, pay-as-you-go, read 8 December 2026); that list covers GPU VM sizes only and has no row for `Standard_D8s_v5` or D4s_v5, the root runs name no region, and this folder records no price, so no cost is given. The figures leave out storage, network, idle time between runs, the hours each VM stayed on and the Azure OpenAI tokens of Path A; none of these is recorded.

## Isolation Levels and Path Selection

Use the comparison below to pick between the verified backends and the two AIPC implementation paths (full platform matrix and Build 2026 slides: [`docs/RESULTS.md`](docs/RESULTS.md); Path A vs Path B details: [`AIPC-Hybrid-Agent-Framework-Evaluation/README.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README.md)):

| Path or backend | Isolation layer | Observed startup | Best fit |
|---|---|---|---|
| MXC `processcontainer` (Path B default) | AppContainer + Job Object (Ring 0) | 29 ms (`0.4.0-alpha` echo) | Controlled Windows-native commands with `ui.disable`, network, or `readwritePaths` policy |
| MXC `hyperlight` (`hyperlight-unikraft`) | Hyper-V micro-VM (Ring -1) | 221 ms (656 MiB snapshot) | Hardware-isolated CPython + `numpy`/`pandas` without WSL or Docker |
| Hyperlight core (direct Rust) | Hyper-V micro-VM (Ring -1) | 1 to 2 ms ([upstream](https://opensource.microsoft.com/blog/2024/11/07/introducing-hyperlight-virtual-machine-based-security-for-functions-at-scale/)) | Native `no_std` Rust or C guests with minimal overhead |
| MAF + Hyperlight CodeAct (Path A) | Micro-VM for code + 4 narrow host tools | 62 ms stateful Unikraft init | Multi-step agent loop with HITL, workflow checkpoints, and cloud/local routing |

## Steps

Follow these steps to verify the saved evidence offline and optionally re-run the Windows smoke checks or AIPC demos on your own host.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run the 20 offline tests | `git sparse-checkout`, `python -m unittest discover -s tests` | under 1 second |
| 2 | Windows 11 x64 VM/PC | install `@microsoft/mxc-sdk` and run `processcontainer` and `hyperlight` smoke tests | `npm install @microsoft/mxc-sdk`, `wxc-exec.exe`, `node test_mxc_comprehensive.mjs` | 1 to 3 seconds for `npm install`; setup and run not recorded |
| 3 | Windows 11 x64 (WHP) | run the standalone `hyperlight-sandbox` Python SDK check | `pip install "hyperlight-sandbox[wasm,python_guest]"`, `python test_hyperlight_sandbox.py` | not recorded |
| 4 | Windows 11 x64 | run the merged AIPC Path A portal/sandbox or Path B MXC 0.7 demo harness | `python portal/sandbox_api.py` or `powershell -File mxc\scripts\Invoke-MXCDemo.ps1` | not recorded |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; tested on Python 3.13.17 on Windows on 9 December 2026 ([`docs/TESTING.md`](docs/TESTING.md#offline-tests)). No Azure subscription, network, or Hyper-V required.
- **MXC Windows smoke tests (Step 2).** Windows 11 24H2+ x64 (tested on build 26200), Node.js >= 18 (tested on v20.18.0), and Hyper-V / Windows Hypervisor Platform for the `hyperlight` backend. If `.json` files are Git LFS pointers in your checkout, run `git lfs pull` before passing them to `wxc-exec.exe`.
- **Hyperlight Sandbox Python SDK (Step 3).** Windows x64 with WHP enabled (physical host recommended; nested virtualization failed in the 8 June 2026 run) and Python 3.12+.
- **AIPC chapter (Step 4).** Path A requires `AIPC-Hybrid-Agent-Framework-Evaluation/requirements.txt`, an Azure OpenAI endpoint (`AOAI_ENDPOINT`, `AOAI_KEY`) or local Ollama, and WHP for `portal/sandbox_api.py`. Path B requires `@microsoft/mxc-sdk@0.7.0` and PowerShell on Windows 11.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Hyperlight-MXC-Sandbox-Landscape
cd Agents/Hyperlight-MXC-Sandbox-Landscape

python -m unittest discover -s tests
```

The offline test suite needs no network or hypervisor access and ends with:

```text
Ran 20 tests in <n>s

OK
```

### 2. Run the MXC processcontainer and hyperlight smoke tests

In `mxc-windows-smoke/` (with Git LFS objects pulled so the `.json` configs are materialized):

```powershell
cd mxc-windows-smoke
npm init -y
npm install @microsoft/mxc-sdk
.\node_modules\@microsoft\mxc-sdk\bin\x64\wxc-exec.exe processcontainer_hello_0_4_echo_only.json
.\node_modules\@microsoft\mxc-sdk\bin\x64\wxc-exec.exe --setup-hyperlight
.\node_modules\@microsoft\mxc-sdk\bin\x64\wxc-exec.exe --experimental hyperlight_hello.json
node test_mxc_comprehensive.mjs
```

Expected output lines (from `retest-02-processcontainer-echo.log`, `retest-04-hyperlight.log`, and `retest-05-comprehensive.log`):

```text
MXC_PROCESSCONTAINER_ECHO_ONLY_OK
MXC_HYPERLIGHT_OK
MXC_HYPERLIGHT_COMPREHENSIVE_OK Python 3.12.0 on Unikraft
{'x': 10, 'y': 30}
```

### 3. Run the standalone Hyperlight Sandbox Python SDK check

```powershell
pip install "hyperlight-sandbox[wasm,python_guest]"
python test_hyperlight_sandbox.py
```

Expected start of output (from `hyperlight-sandbox-direct-test.log`; TEST 2 through TEST 6 require a host where WHP surrogate process creation succeeds):

```text
=== TEST 1: Import & Create Sandbox ===
Import OK
Sandbox created in 63.6 ms
```

### 4. Run the AIPC two-path evaluation

Inside `AIPC-Hybrid-Agent-Framework-Evaluation/`, follow Path A or Path B (details and evidence index in [`AIPC-Hybrid-Agent-Framework-Evaluation/README.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README.md)):

```powershell
cd AIPC-Hybrid-Agent-Framework-Evaluation

# Path A: MAF comparison portal and Hyperlight sandbox API
pip install -r requirements.txt
python portal/server.py
python portal/sandbox_api.py

# Path B: MXC 0.7 probe and policy demo harness
npm install @microsoft/mxc-sdk@0.7.0
.\node_modules\.bin\wxc-exec.exe --probe
powershell -File mxc\scripts\Invoke-MXCDemo.ps1
```

### If a step stops

| You see | Do |
|---|---|
| `Experimental_CreateProcessInSandbox returned E_NOTIMPL. The following velocity keys are not enabled: 61389575, 61155944.` | Switch to schema `0.4.0-alpha` (`processcontainer_hello_0_4_echo_only.json`) on stock Windows 11, or enable the required Windows Insider BaseContainer velocity keys |
| `Filesystem policy error: bfscfg.exe` missing on this Windows build | Remove filesystem paths when using `0.4.0-alpha`, or use `@microsoft/mxc-sdk@0.7.0` with `readwritePaths` on the `appcontainer-dacl` tier for simple writes |
| `exit code: 3221225781` (`-1073741515`) or `3221225794` (`-1073741502`) running Python or Node.js in `processcontainer` | Use the MXC `hyperlight` backend (`--experimental`) for Python workloads on build 26200; `0.4.0-alpha` AppContainer blocks host runtime DLL access |
| `Error: Containment type 'hyperlight' is not yet supported.` | Invoke `wxc-exec.exe --experimental` directly instead of `createConfigFromPolicy` in `@microsoft/mxc-sdk` |
| `Surrogate process creation failed: Failed to get SurrogateProcessManager` | Run `test_hyperlight_sandbox.py` on a physical Windows host with WHP rather than nested virtualization, or use MXC's `hyperlight-unikraft` path |
| `error: BaseContainer is unavailable; DACL fallback requires write-DAC permission` | Create the target directory declared in `readwritePaths` first and ensure the current user owns write-DAC permission on it |
| `AppContainer processes may be unable to read metadata of the system-drive root` | Run elevated `wxc-host-prep prepare-system-drive` as noted in `mxc_sdk_0_7_probe_raw.txt` |
| `config_error: AOAI_KEY not set` | Copy `AIPC-Hybrid-Agent-Framework-Evaluation/.env.example` to `.env` and populate `AOAI_ENDPOINT` and `AOAI_KEY` before calling `/api/codeact/run` |
| `wxc-exec.exe` fails to parse a `.json` config starting with `version https://git-lfs.github.com/spec/v1` | Run `git lfs pull` to materialize the `.json` policy and config files from Git LFS |

