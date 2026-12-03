# Testing: what each script does, and what the offline tests check

[README](../README.md) · [Results](RESULTS.md) · [中文](TESTING_CN.md)

## Scripts

The stage scripts are PowerShell 7 and use the Azure CLI's sign-in; the Python scripts use the standard library only. Names, region and folders come from the environment variables of README step 2: `common.ps1` stops with the name of a missing variable before any call. Each stage script writes its console log to `out/console/` and the responses it keeps to `out/raw/` (or under `ROUTER_OUT`), and ends with a line `STAGE<n>=PASS` or `STAGE<n>=DONE`. "Run" in the last column is our run of 30 November 2026; "replay" is the run of the published scripts on 3 December 2026 described in the README's execution boundary.

| Script | Step | What it does | Ran |
|---|---|---|---|
| [`common.ps1`](../scripts/common.ps1) | all | shared settings and helpers: variables, console log, raw files, the Foundry resource ID | run, replay |
| [`azh.py`](../scripts/azh.py) | 2, 5 | Azure CLI helper of the Python scripts | run, replay |
| [`preflight.py`](../scripts/preflight.py) | 2 | read-only: account, resource providers, quota, models offered in the region, resource group | replay |
| [`s00_foundry.ps1`](../scripts/s00_foundry.ps1) | 3 | resource group, Foundry resource, two deployments, Foundry User role for you | replay |
| [`s04_router_setup.ps1`](../scripts/s04_router_setup.ps1) | 4 | the model router deployment `router-practice` through the REST API; with `-Claude` also two Claude deployments | run, replay |
| [`s04_router_calls.ps1`](../scripts/s04_router_calls.ps1) | 4 | window A: Responses API, two turns, a tool, Chat Completions, Auto, lab 28's prompts | run, replay |
| [`s04c_reuse.ps1`](../scripts/s04c_reuse.ps1) | 5 | deploys `gpt-5.4-nano`, waits 120 s, window B | run, replay |
| [`s04e_reuse_window_c.ps1`](../scripts/s04e_reuse_window_c.ps1) | 5 | window C | run, replay |
| [`s04d_metrics.py`](../scripts/s04d_metrics.py) | 5 | Azure Monitor `ModelRequests` per minute, by deployment and by model | run, replay |
| [`s04f_messages.ps1`](../scripts/s04f_messages.ps1) | 6 | Messages API with Claude on another Foundry resource | run |
| [`build_results.py`](../scripts/build_results.py) | 7 | turns `console/` and `raw/` into `summary.json`, leaving out step 6 when it did not run; `--check` compares | run, replay |
| [`remove.ps1`](../scripts/remove.ps1) | 8 | lists the resource group; with `-Delete` deletes it and purges the Foundry resource | list mode in the replay; delete mode not run |

The labs' files are not copied into this repository; the stage scripts read lab 28's prompts from your clone of `Azure/aigateway` (README step 1).

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The tests need no sign-in and no network. Two of them use PowerShell 7 when `pwsh` is on the path and skip that part otherwise. [`tests/test_offline.py`](../tests/test_offline.py) checks:

| Test | What it checks |
|---|---|
| `test_summary_is_current` | `build_results.py --check`: `results/summary.json` is what the logs and raw files give |
| `test_builder_stops_on_a_missing_log` | without window C's log, the builder stops with `BUILD_RESULTS=FAIL` and names the stage |
| `test_builder_stops_on_a_missing_raw_file` | without one raw response, the builder stops and names the file |
| `test_builder_runs_without_the_optional_step_6` | without the log and the raw file of step 6, the builder still writes the summary, with `messages_api_claude` set to `null` |
| `test_replay_summary_is_current` | `results/replay/summary.json` is what the replay's logs and raw files give |
| `test_builder_does_not_depend_on_names` | with every placeholder replaced by other names, the builder gives the same summary with the same names replaced |
| `test_a_newer_unfinished_log_is_ignored` | a newer log of a stage that never reached its DONE line does not replace the finished one |
| `test_pages_quote_the_summary` | both READMEs quote the summary's values for the key results |
| `test_languages_have_the_same_structure` | each English page and its Chinese page have the same headings by level, the same tables with the same columns and rows, and the same images, code blocks and links |
| `test_links_and_anchors_resolve` | every relative link and image of the seven pages exists, and every `#anchor` is a heading of its page |
| `test_images_are_listed_in_sources` | every picture in `images/` is in `images/SOURCES.json` with its size and SHA-256 |
| `test_no_private_value` | no subscription path, tenant ID, account e-mail, token, key or local user path in any file |
| `test_scripts_read_their_settings_from_the_environment` | the stage scripts take names from the variables of step 2, and `common.ps1` stops with the name of a missing one |
| `test_scripts_need_no_gateway` | no script calls `az aigateway` or reads a gateway variable |
| `test_scripts_parse` | every Python script compiles and every PowerShell script parses |

## What the tests do not prove

They check that the published numbers follow from the published logs and raw files, that the pages quote them, and that the scripts parse and read their settings from the environment. They do not call Azure. Whether model router still behaves like this in your subscription only the [Steps](../README.md#steps) can show; which published scripts ran again against Azure, and which did not, is in the README's execution boundary.
