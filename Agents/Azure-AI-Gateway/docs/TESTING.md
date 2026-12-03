# Testing: what each script does, and what the offline tests check

[README](../README.md) · [Results](RESULTS.md) · [中文](TESTING_CN.md)

## Scripts

The stage scripts are PowerShell 7 and use the Azure CLI's sign-in; the Python scripts use the standard library only. Names, region and folders come from the environment variables of README step 2: `common.ps1` stops with the name of a missing variable before any call. Each stage script writes its console log to `out/console/` and the responses it keeps to `out/raw/` (or under `AIGW_OUT`), and ends with a line `STAGE<n>=PASS` or `STAGE<n>=DONE`. "Run" in the last column is our run of 30 November 2026; "replay" is the second run of the published scripts described in the README's execution boundary.

| Script | Step | What it does | Lab helper script it calls | Ran |
|---|---|---|---|---|
| [`common.ps1`](../scripts/common.ps1) | all | shared settings and helpers: variables, console log, raw files, gateway address, key, one chat call | none | run, replay |
| [`azh.py`](../scripts/azh.py) | 2, 6 | Azure CLI helper of the Python scripts | none | run, replay |
| [`preflight.py`](../scripts/preflight.py) | 2 | read-only: account, extension, resource providers, AI Gateway regions, quota, resource group | none | run, replay |
| [`s01_provision.ps1`](../scripts/s01_provision.ps1) | 3 | resource group, gateway, Foundry resource with local keys off, two deployments, Foundry User role for the gateway, provider, models, aliases, key, one call | none | run, stopped at the aliases by a network timeout |
| [`s01b_first_call.ps1`](../scripts/s01b_first_call.ps1) | 3 | the aliases again, the key if missing, the four calls of result 1 | none | run, replay |
| [`s02_weights.ps1`](../scripts/s02_weights.ps1) | 4 | alias `chat` at weights 80 and 20, then at priorities 0 and 1 | `22-model-routing/count-models.ps1` | run, replay |
| [`s03_auto.ps1`](../scripts/s03_auto.ps1) | 5 | alias `auto` with model selection; Balanced, Cost and the caller's Quality; the refused override | `28-auto-model-selection/route-prompts.ps1` | run |
| [`s03b_single_calls.ps1`](../scripts/s03b_single_calls.ps1) | 5 | one simple and one hard prompt, with every response header | none | run |
| [`s03c_retry_simple.ps1`](../scripts/s03c_retry_simple.ps1) | 5 | the simple prompt three more times | none | run |
| [`s04d_metrics.py`](../scripts/s04d_metrics.py) | 6 | Azure Monitor `ModelRequests` per minute, by deployment and by model | none | run, replay |
| [`s05_limits.ps1`](../scripts/s05_limits.ps1) | 6 | keys `app-dev` and `support-bot`, the token limit, the cost budget with its override | `06-token-limits/trigger-token-limit.ps1`, `07-cost-budgets/trigger-cost-limit.ps1` | run |
| [`s06_failover.ps1`](../scripts/s06_failover.ps1) | 7 | `gpt-5.4-mini-tiny` at capacity 1, alias `chat-failover`, bursts without and with the failure rule | `29-model-failover/burst.ps1` | run |
| [`s07_content_safety.ps1`](../scripts/s07_content_safety.ps1) | 8 | content safety policy on the model, lab 08's prompts | `08-content-safety/test-content-safety.ps1` | run |
| [`s07b_content_safety_block.ps1`](../scripts/s07b_content_safety_block.ps1) | 8 | the history prompt through the lab script's `-Prompt` | `08-content-safety/test-content-safety.ps1` | run |
| [`s07c_content_safety_probe.ps1`](../scripts/s07c_content_safety_probe.ps1) | 8 | the boxing and news prompts | none | run |
| [`s07d_content_safety_alias.ps1`](../scripts/s07d_content_safety_alias.ps1) | 8 | the news prompt again, with the policy on the model, then on the new alias `chat-safe` | none | run |
| [`s08_mcp.ps1`](../scripts/s08_mcp.ps1) | 9 | MCP server `learn`, second backend, protocol versions, allow and block lists, access state, rate limit | `04-federate-mcp-tools/list-tools.ps1`, `05-mcp-tool-controls/list-tools.ps1`, `05-mcp-tool-controls/trigger-request-rate.ps1` | run |
| [`s09_entra.ps1`](../scripts/s09_entra.ps1) | 10 | Microsoft Entra token, AI Gateway Models User on one alias, then on the workspace | `11-entra-rbac/assign-roles.ps1` | run |
| [`s10_monitoring.ps1`](../scripts/s10_monitoring.ps1) | 11 | Log Analytics, Application Insights with OTLP ingestion, role, exporter, traffic, span query | `13-monitoring/generate-traffic.ps1` | run, with the lab's double quotes; replay |
| [`s10b_kql.ps1`](../scripts/s10b_kql.ps1) | 11 | read-only: rows per table, span names, attribute names, one span, calls by model | none | run, three queries failed; replay |
| [`s10c_kql.ps1`](../scripts/s10c_kql.ps1) | 11 | read-only: lab 13's starter queries | none | run, one query failed; replay |
| [`s11_foundry_connection.ps1`](../scripts/s11_foundry_connection.ps1) | 12 | the app team's Foundry resource and project, connection, role, calls, token limit 300 | none | run |
| [`build_results.py`](../scripts/build_results.py) | 13 | turns `console/` and `raw/` into `summary.json`; `--check` compares | none | run, replay |
| [`remove.ps1`](../scripts/remove.ps1) | 14 | lists the resource group; with `-Delete` deletes it and purges the two Foundry resources | none | list mode in the replay; delete mode not run |

The labs' helper scripts are not copied into this repository; the stage scripts call them from your clone of `Azure/aigateway` (README step 1).

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The tests need no sign-in and no network. Two of them use PowerShell 7 when `pwsh` is on the path and skip that part otherwise. [`tests/test_offline.py`](../tests/test_offline.py) checks:

| Test | What it checks |
|---|---|
| `test_summary_is_current` | `build_results.py --check`: `results/summary.json` is what the logs and raw files give |
| `test_builder_stops_on_a_missing_log` | without the failover stage's log, the builder stops with `BUILD_RESULTS=FAIL` and names the stage |
| `test_builder_stops_on_a_missing_raw_file` | without one raw response, the builder stops and names the file |
| `test_builder_does_not_depend_on_names` | with every placeholder replaced by other names, the builder gives the same summary with the same names replaced |
| `test_a_newer_unfinished_log_is_ignored` | a newer log of a stage that never reached its PASS line does not replace the finished one |
| `test_pages_quote_the_summary` | both READMEs quote the summary's values for the key results |
| `test_languages_have_the_same_structure` | each English page and its Chinese page have the same headings by level, the same tables with the same columns and rows, and the same images, code blocks and links |
| `test_links_and_anchors_resolve` | every relative link and image of the seven pages exists, and every `#anchor` is a heading of its page |
| `test_images_are_listed_in_sources` | every picture in `images/` is in `images/SOURCES.json` with its size and SHA-256 |
| `test_no_private_value` | no subscription path, tenant ID, account e-mail, token, key or local user path in any file |
| `test_scripts_read_their_settings_from_the_environment` | the stage scripts take names from the variables of step 2, and `common.ps1` stops with the name of a missing one |
| `test_scripts_parse` | every Python script compiles, every PowerShell script parses, and no KQL string in a script has double quotes inside |

## What the tests do not prove

They check that the published numbers follow from the published logs and raw files, that the pages quote them, and that the scripts parse and read their settings from the environment. They do not call Azure. Whether the gateway still behaves like this in your subscription only the [Steps](../README.md#steps) can show; which published scripts ran again against Azure, and which did not, is in the README's execution boundary.
