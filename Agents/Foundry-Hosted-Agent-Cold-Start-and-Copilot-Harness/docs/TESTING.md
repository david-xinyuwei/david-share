# Testing: what each script does, and what the offline tests check

[README](../README.md) · [Results](RESULTS.md) · [中文](TESTING_CN.md)

## Scripts

| Script | What it does | Calls Azure |
|---|---|---|
| [`get_brk240.ps1`](../scripts/get_brk240.ps1) | checks out Microsoft's BRK240 repository at commit `6e62b97`, copies the Deal Economics agent to `agents/deal_economics/` and adds two package lines | no (GitHub only) |
| [`deploy_agents.py`](../scripts/deploy_agents.py) | packs each agent folder of [`config/hosted_agents.json`](../config/hosted_agents.json) (honouring `.agentignore`), creates a hosted agent version from code and waits until it is `active`; writes `deploy.json` | yes |
| [`show_versions.py`](../scripts/show_versions.py) | prints each agent's latest version: memory snapshot, CPU, memory, idle timeout, or the harness, skills and tools | yes, read only |
| [`ha_call.py`](../scripts/ha_call.py) | one streaming request to a hosted agent, timed from the client: headers, first event, first text, last event; optionally the latency headers | used by the scripts below |
| [`measure_cold.py`](../scripts/measure_cold.py) | rounds of one new session plus warm requests per agent, agents alternating | yes |
| [`measure_latency_headers.py`](../scripts/measure_latency_headers.py) | the same with `x-ms-debug-latency-enabled: true`; `resume` mode for idle sessions; `stored` mode reads each response's stored values back | yes |
| [`resume_test.py`](../scripts/resume_test.py) | writes a token to `$HOME` and memory, waits, reads the session's status, resumes and reads the token again | yes |
| [`connection_probe.py`](../scripts/connection_probe.py) | times DNS, TCP and TLS of a fresh socket, a GET on a new connection against one on an open connection, and which client pauses closed the open connection | yes, read only (lists agents) |
| [`harness_connection.py`](../scripts/harness_connection.py) | creates the OpenAPI project connection (`ProjectManagedIdentity`) and the Foundry Agent Consumer role for the project's identity | yes, writes |
| [`harness_setup.py`](../scripts/harness_setup.py) | uploads the two BRK240 skills and creates the Copilot harness agent | yes, writes |
| [`harness_measure.py`](../scripts/harness_measure.py) | harness turns: `coldwarm`, `scenario`, `resume`, `persist`, `procs`, `procs_check`, `isolate` | yes |
| [`record_environment.py`](../scripts/record_environment.py) | writes `environment.json`: date, region, client, versions, agent size | no |
| [`analyze.py`](../scripts/analyze.py) | turns a folder of rows into `summary.json`; keeps requests sent on a newly opened client connection out of the statistics and lists them; stops if a rows file is missing or a round has two first requests | no |
| [`publish_rows.py`](../scripts/publish_rows.py) | copies rows without session, conversation, response, call and request IDs, host names and subscription paths | no |
| [`remove_test_resources.py`](../scripts/remove_test_resources.py) | lists, and with `--delete` removes, the agents, skills, connection and role assignment | yes |

All scripts take the project from `FOUNDRY_PROJECT_ENDPOINT` and their token from the Azure CLI (`AzureCliCredential`); none reads a key.

## Offline tests

```powershell
python -m unittest discover -s tests
```

[`tests/test_offline.py`](../tests/test_offline.py) runs 20 tests without network or sign-in:

| Test | Checks |
|---|---|
| `ColdStartMath` (4) | cold start = first event minus the mean warm first event; a failed first request is listed, not averaged; two first requests in one round stop the analysis; P90 interpolation |
| `ResumeAndHeaders` (5) | what survived a hosted resume (file, memory, process, startup value); latency headers grouped by start type; harness uptime moved or reset; a `persist` conversation's sandbox age and token; idle periods and the `ps` check marked `check_failed` |
| `NewConnection` (3) | the first request of a run and the first after a client pause are marked as new connections, a session status read in between is not timed, a new conversation's first turn is not marked; a marked first request is listed and not in the cold-start statistics; the probe's summary |
| `Publish` (1) | IDs removed from a row, measured fields kept |
| `CodePackage` (2) | the code package is the same bytes every time and leaves out `.agentignore` entries; the probe agent's package has the SHA-256 of the deployed one |
| `PublishedResults` (3) | `results/summary.json` is exactly what `analyze.py` makes from `results/rows/`; a missing rows file fails; no subscription path, tenant domain or request ID in the published data |
| `Pages` (2) | the English and Chinese pages carry the same images and the same number of tables; every local link resolves |

`CodePackage` needs `azure-ai-projects` installed and is skipped without it.

The Deal Economics package is not compared with the deployed one. Its bytes depend on the line endings Git writes when it checks out BRK240 (Windows line endings on the test PC, where `core.autocrlf=true`), and the added package lines were typed in during the test, so a fresh `get_brk240.ps1` gives the same files and package versions with a different `code_sha256` from the one in [`results/rows/deploy.json`](../results/rows/deploy.json).

Four scripts changed after the measured run. `deploy_agents.py` and `harness_setup.py` now also write the `deploy.json` and `harness_agent.json` that `analyze.py` reads; they and `harness_connection.py` take the project and resource group from the variables of step 2 instead of the test project's names; `remove_test_resources.py` was written afterwards. They were not run against the service again. They were run offline against stand-ins for the SDK client and Azure Resource Manager that answered with this run's saved responses: the files they wrote equal the published rows, the agent and connection definitions they built equal the measured ones, and `--delete` addressed exactly the six agents, two skills, the connection and the role assignment. `--delete` itself has not been run against the service.

What the tests do not prove: anything about the service. They check the arithmetic, the redaction and the pages; the measurements in `results/` are the evidence for the service's behaviour, and they hold for the day, region and sizes in [Results](RESULTS.md#test-setup).

## Repeating the measurement

The commands are in the README, [Steps](../README.md#steps). A run of your own writes its rows to `out/rows`; `analyze.py out/rows out/summary.json` then gives a summary with the same keys as [`results/summary.json`](../results/summary.json). Nothing falls back to the published rows: a missing file stops the analysis with its name.
