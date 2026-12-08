# Testing: what each script does, and what the offline tests check

[中文](TESTING_CN.md) · back to the [README](../README.md)

## Scripts

| Script | What it does | Calls Azure |
|---|---|---|
| [`infra/up.ps1`](../infra/up.ps1) | 1 preflight: Azure CLI and Bicep, the signed-in account, resource providers, both models offered as Global Standard in the region, free quota where the subscription lists it, Python 3.10 or later; 2 resource group; 3 `main.bicep` without the app; 4 `az acr build` of `agent/`, tagged with a hash of its files; 5 `main.bicep` with the app and the RemoteA2A connection; 6 the agent card from outside and HTTP 401 without the key; 7 a Python environment for `tools/` and `tools/harness.py create`. Writes `outputs.json` and a receipt `up-<time>.json` with each step's status | yes, creates resources |
| [`infra/verify.ps1`](../infra/verify.ps1) | the A2A endpoint from outside (agent card, HTTP 401 without the key, one `SendMessage` with the key), then one harness turn with `tools/harness.py ask` and its checks with `tools/harness.py check`. Writes `verify-<time>.json`; the exit code is 0 only when every check passes | yes: one FX Desk call and one harness turn, whose tokens are billed |
| [`infra/down.ps1`](../infra/down.ps1) | asks for the resource group's name (`-Yes` skips the question), deletes the group, purges the soft-deleted Foundry resource, checks that nothing is left and deletes the key file. Writes `down-<time>.json` | yes, deletes |
| [`tools/harness.py`](../tools/harness.py) `create` | creates a version of the harness agent: `PromptAgentDefinition` with `MicrosoftCopilotHarness()`, the instructions and an `A2ATool` (A2A 1.0) on the project connection | yes |
| `tools/harness.py ask` | creates a conversation and sends one question through the agent endpoint, streaming; prints each event with its time and saves the final response | yes |
| `tools/harness.py check` | the six checks below on a saved response; with `--app` and `--resource-group` it reads the container's console log with `az containerapp logs show` | read only |

Checks of `tools/harness.py check`, each `PASS` or `FAIL` in the receipt:

| Check | Passes when |
|---|---|
| harness response completed | the response's `status` is `completed` |
| harness called FX Desk through the A2A tool | at least one `mcp_call` item named `<connection>___SendMessage` completed without an error |
| FX Desk answered with a rate date | FX Desk's answer, the call's `output`, contains a date |
| file printed with USD and CNY rows | a `currency,rate,amount,rate_date` table with USD and CNY rows is in the final answer or in a shell output |
| every rate, amount and date in the file comes from the A2A answer | each rate and amount of those rows equals a number in FX Desk's answer, thousands separators ignored, and each date is one of its dates |
| the container logged the same A2A call | a log record of `server.py` has the question the harness sent and the answer FX Desk returned (the log keeps the first 500 and 800 characters) |

All scripts sign in with the Azure CLI: `az` itself, and `AzureCliCredential` in `tools/harness.py`. None reads a model key; the only key is the A2A key that `up.ps1` generates.

## Offline tests

### Standard-library suite (no extra packages)

```powershell
python -m unittest discover -s tests -v
```

Expected: `Ran 16 tests in <n>s` and `OK`. No network, no sign-in, no third-party packages.

`tests/test_offline.py` runs three test classes:

| Test class | Tests | Checks |
|---|---|---|
| `TestHarnessChecks` | 9 | the checks of `tools/harness.py` on the recorded `verify.ps1` response and container log ([`tests/data/`](../tests/data)): all six checks pass, `mcp_call` extraction, tampered rate fails one check, missing or failed A2A call fails, mismatched log record fails, log check skipped without records, thousands separators and Chinese-adjacent dates, shell fallback when the answer omits the CSV table |
| `TestEvidenceParity` | 4 | arithmetic parity in `results/showcase_run.json` (converted EUR amounts, 4 `gpt-5.5` calls summing to 13.18 s, 256 ms outside LangGraph, 60,355 + 675 = 61,030 tokens); every quoted number present in both `README.md` and `README_CN.md`; every file in `images/SOURCES.json` exists and matches its SHA-256; `tests/data/container_log.txt` matches the `verify_turn` record |
| `TestCodeAndTemplateStructure` | 3 | AST checks on `agent/server.py` (`BearerKeyMiddleware`, `LangGraphExecutor`, `build_agent_card`, `build_app`, `PUBLIC_PATHS`) and `agent/graph.py` (`get_reference_rates`, `convert_amount`, `build_model`, `build_graph`), plus `infra/main.bicep` (`disableLocalAuth: true`, `RemoteA2A`, `CustomKeys`, port 8080, built-in role IDs) |

### Full pytest suite (including the A2A server wiring)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r agent/requirements.txt pytest
python -m pytest -q tests
```

Expected: `30 passed` (`14` pytest tests below plus the `16` unittest tests above; without `agent/requirements.txt`, `tests/test_server.py` skips cleanly). No network, no sign-in.

| Test file | Tests | Checks |
|---|---|---|
| [`tests/test_server.py`](../tests/test_server.py) | 5 | the real Starlette app, a2a-sdk request handler, bearer-key middleware and LangGraph graph of `agent/`, with a scripted chat model and a stubbed rates API instead of gpt-4.1-mini and the network: the agent card is public and announces A2A 1.0 over JSON-RPC; a message without the key, or with a wrong one, gets HTTP 401 and runs nothing (2 tests); a message with the key runs the real `convert_amount` tool against the stubbed API, returns the answer with the request's `contextId` and writes one `a2a_call` log record; two messages with one `contextId` share one LangGraph thread |
| [`tests/test_harness_checks.py`](../tests/test_harness_checks.py) | 9 | the checks of `tools/harness.py` on a harness response and container log saved by `verify.ps1` ([`tests/data/`](../tests/data), trimmed to the fields the checks read): all six checks pass on it; the A2A call is read from the `mcp_call` item; a rate FX Desk never sent fails exactly one check; without an A2A call, or with a failed one, the checks fail; a log record of another call does not count; without log records the log check is left out; the file's rows are found in the shell output when the answer leaves the table out; numbers with thousands separators and a date right after Chinese text are found |

What the tests do not prove: anything about Microsoft Foundry or the models. They check FX Desk's server and graph wiring and the checks themselves; the service's behaviour is checked by `verify.ps1` against a real deployment.

## Not tested

- `infra/down.ps1` against a deployment.
- macOS and Linux; the scripts were run on Windows 11 with PowerShell 7.7.0.
- Other models: the harness agent ran only on gpt-5.5 and FX Desk only on gpt-4.1-mini.
- A conversation with several turns, and whether the harness then sends the same A2A `contextId` again; a turn with more than one A2A call.
- Load: several conversations at once, or many calls to FX Desk.
