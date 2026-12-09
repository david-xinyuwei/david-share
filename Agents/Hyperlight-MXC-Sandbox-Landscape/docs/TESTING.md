# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page says what each check of the repository proves, how the offline tests verify the saved evidence, and what has not been tested offline.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 only (standard library) | every root smoke log and AIPC chapter evidence file is present; all 17 Python files parse with `ast.parse`; `.json` files are valid JSON or valid Git LFS pointers; every key number cited in the README matches the saved logs and summaries; all 7 single-variable MXC UI matrix columns agree across 9 Win32 probes | that MXC or Hyperlight executes on your Windows build |
| MXC Windows smoke tests | `node test_mxc_comprehensive.mjs` (in `mxc-windows-smoke/`) | Windows 11 24H2+, Node.js >= 18, `@microsoft/mxc-sdk`, Hyper-V/WHP for `hyperlight` | `wxc-exec.exe --probe`, `processcontainer` echo (`0.4.0-alpha`), and experimental `hyperlight` micro-VM Python + `numpy`/`pandas` execution on your host | BaseContainer velocity-key behavior or production isolation |
| Standalone Hyperlight Sandbox SDK check | `python test_hyperlight_sandbox.py` | Windows with WHP (physical host recommended; nested virtualization failed in the 8 June 2026 run) and `hyperlight-sandbox[wasm,python_guest]` | `hyperlight-sandbox` Wasm backend import, `Sandbox(backend="wasm")` creation, print, math, tool dispatch, snapshot/restore, and default network block | MXC `hyperlight-unikraft` behavior |
| AIPC two-path evaluation | `powershell -File mxc\scripts\Invoke-MXCDemo.ps1` (Path B) or `python portal/sandbox_api.py` (Path A) in `AIPC-Hybrid-Agent-Framework-Evaluation/` | Windows 11, `@microsoft/mxc-sdk@0.7.0` (Path B), or `requirements.txt` + Azure OpenAI / Ollama (Path A) | live ProcessContainer network, filesystem, and Win32 capability enforcement on your OS tier, or live MAF + Hyperlight CodeAct host tools | Windows Insider BaseContainer tier behavior on stock Windows 11 |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 20 tests use only the Python standard library and make no network, Azure, or hypervisor calls. Measured on 9 December 2026 on a Windows VM with Python 3.13.17: 3 runs passed all 20 tests in 0.18 s to 0.19 s each, Python start-up included (unittest reported 0.064 s to 0.069 s).

| Test class | Tests | What it asserts |
|---|---|---|
| `TestArtifactInventory` | 4 | root logs (`hyperlight-pip-install.log`, `hyperlight-sandbox-direct-test.log`, `hyperlight-wasm-install.log`) and `test_hyperlight_sandbox.py` exist and decode cleanly; `mxc-windows-smoke/` holds 40 `.log`, 7 `.json`, and 5 script files (43 logs and 6 scripts including root); all 38 `.json` files across smoke and AIPC are valid JSON or valid Git LFS pointers; `AIPC-Hybrid-Agent-Framework-Evaluation/` holds its README pair, 13 policy profiles, 35 evidence files, C probe, PowerShell runner, and 16 Python files |
| `TestPythonAstSyntax` | 3 | `test_hyperlight_sandbox.py` parses cleanly with `ast.parse`, imports `Sandbox`, and defines `TEST 1` through `TEST 6`; all 16 Python files under `AIPC-Hybrid-Agent-Framework-Evaluation/` parse cleanly with `ast.parse`; `portal/sandbox_api.py` defines the 4 host tools (`read_csv`, `list_host_files`, `host_system_info`, `capture_screenshot`) and API handlers |
| `TestSmokeEvidenceParity` | 5 | `retest-02-processcontainer-echo.log` records `0.4.0-alpha`, `AppContainerSID`, `29ms`, and exit `0`; `retest-03`, `retest-official-mxc-python-sample-04`, and `retest-python-node-summary` record `E_NOTIMPL` (keys `61389575`, `61155944`), `bfscfg.exe` missing, and Python/Node.js exit codes (`-1073741515`, `-1073741502`, `0x80070005`); `hyperlight-setup.log`, `retest-04-hyperlight.log`, and `retest-05-comprehensive.log` record `656 MiB`, `221ms` (`restore=0.0ms`, `call=105.9ms`), `Python 3.12.0 on Unikraft`, and `{'x': 10, 'y': 30}`; `hyperlight-sandbox-direct-test.log` records `63.6 ms` creation and 5 `Surrogate process creation failed` failures; `docs/RESULTS.md` and `docs/RESULTS_CN.md` retain the core smoke figures |
| `TestAipcChapterEvidenceParity` | 5 | `fy27_hyperlight_unikraft_stateful_demo_20260629.log` records build `26200`, commit `ced2b301`, `62ms` init, 4 turn timings (`36ms` with `152ms` restore, `3ms`, `182ms`, `11ms`), and `x=42, z=84, df_sum=252`; `mxc_sdk_0_7_probe_raw.txt` parses as JSON with `tier="appcontainer-dacl"` and 10 `canBlock*` flags; the 4 `fs_policy_*.log` files match expected allow/deny strings; `task_rbac_policy_probe_summary.txt` and `capability_catalog_summary.md` match 7/9 host passes, `-1073741502` text lockdown, and 4/9 passes under `gdi-minimal` and `broad-ui`; `singlevar_capability_matrix.md` has 9 probes across 7 identical single-variable columns (4 pass, 5 fail) |
| `TestReadmeAndProbeParity` | 3 | root README pair and all four `docs/` pages exist; `win32_capability_probe.c` invokes all 9 `probe_*` routines; key numbers cited in `README.md` (`29`, `221`, `105.9`, `656`, `63.6`, `62`, `152`, `182`, `252`, `1073741502`, `26200`) appear in both `README.md` and the saved evidence files |

## What is not tested offline

- Live execution of `wxc-exec.exe`, Hyper-V / Windows Hypervisor Platform micro-VMs, `hyperlight-sandbox`, or the compiled `NativeWin32CapabilityProbe.exe` binary.
- Live LLM, Ollama, or Azure OpenAI calls in `AIPC-Hybrid-Agent-Framework-Evaluation/scenarios/` and `portal/`.
- Raw network-policy logs (`03_network_block.log`, `04_network_allow.log`) referenced in `AIPC-Hybrid-Agent-Framework-Evaluation/README.md` are not checked into `AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/`, so offline tests cannot assert those two logs directly.
- In a checkout without Git LFS smudge, `.json` files under `mxc-windows-smoke/` and `AIPC-Hybrid-Agent-Framework-Evaluation/mxc/` are Git LFS pointers; offline tests validate pointer format instead of JSON schema keys in that state.
