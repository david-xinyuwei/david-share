# Testing: what each script does, and what the offline tests check

[中文](TESTING_CN.md) · back to the [README](../README.md)

## Scripts

All scripts use the Python standard library and take their tokens from the signed-in Azure CLI (`az account get-access-token`). Settings come from the environment variables of README step 2; a missing one stops the script with its name before any call is made.

| Script | Calls | Writes | Ran in this test |
|---|---|---|---|
| [`setup_alert_path.py`](../scripts/setup_alert_path.py) | ARM: resource group, Log Analytics, Application Insights, Event Grid topic and event subscription, Service Bus namespace and queue, two role assignments; with `--check` one event to the topic and a read of the queue | `out/setup_alert_path.json` | yes, from nothing in a new resource group on 29 November, check PASS |
| [`cost_control.py`](../scripts/cost_control.py) | ARM `GET` and `PATCH` of `Microsoft.CognitiveServices/accounts/costControls`, API version `2026-11-15-preview` | `out/cost_control_<action>_<time>.json` | `list`, `show` and `set-amount 0.07` |
| [`burn_budget.py`](../scripts/burn_budget.py) | chat completions on `/openai/v1`, one at a time, no retry; then `read_alerts.py` | `out/<label>_requests.jsonl`, `_alerts.jsonl`, `_console.log` | runs 3 and 3b; runs 1 and 2 ran with its first version |
| [`read_alerts.py`](../scripts/read_alerts.py) | Service Bus REST, receive and delete | `out/<label>_alerts.jsonl` | inside every run |
| [`usage_vs_bill.py`](../scripts/usage_vs_bill.py) | Azure Monitor metrics, Azure Cost Management query, Retail Prices API | `out/usage_vs_bill_<deployment>_<day>.json` | 3 deployment-days |
| [`build_results.py`](../scripts/build_results.py) | none | `results/summary.json` and the tables of `docs/RESULTS(_CN).md`, or `--out` | yes, also on the output files of runs 3 and 3b |
| [`remove_test_resources.py`](../scripts/remove_test_resources.py) | ARM `GET`, with `--delete` also `DELETE` | none | list mode only; the delete mode was not run |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The tests need no sign-in and no network. Measured on 2026-12-09 on the Windows VM that ran them: 3 runs of `git --version` reported `git version 2.56.0.windows.4`. [`tests/test_offline.py`](../tests/test_offline.py) checks:

| Test | What it checks |
|---|---|
| `test_summary_and_tables_are_current` | `build_results.py --check`: `results/summary.json` and the tables of both results pages are what the rows give |
| `test_output_files_give_the_same_runs` | the rows of runs 3 and 3b written back in the format of `burn_budget.py` give the same run summaries through `--rows` |
| `test_every_run_was_blocked` | each run ends with HTTP 429 and `budget_exceeded`, and the requests after the block are rejected too |
| `test_overshoot_is_at_most_two_requests` | usage past the budget is at most twice the cost of one spending request |
| `test_one_alert_per_request_past_threshold` | the alert events of each run equal its admitted requests at or past 80 % |
| `test_uncovered_deployment_is_not_affected` | the 3 control requests to `gpt-4.1-mini`, sent after the blocks of runs 1, 3 and 3b, got HTTP 200 without budget headers |
| `test_bill_tokens_match_metrics` | uncached plus cached input meters equal the input metric, the output meter the output metric |
| `test_estimate_is_tokens_times_price` | THR979's estimate equals input tokens × input price + output tokens × output price |
| `test_pages_quote_the_summary` | both READMEs quote each run's blocked request, usage counted and percentage past the budget as the summary has them |
| `test_languages_have_the_same_structure` | each English page and its Chinese page have the same tables, images, code blocks and links to files |
| `test_links_and_anchors_resolve` | every relative link and image of the six pages exists, and every `#anchor` is a heading of its page |
| `test_images_are_listed_in_sources` | every picture in `images/` is in `images/SOURCES.json` with its SHA-256 |
| `test_no_private_identifier` | no subscription, tenant, resource, project or user identifier of the test in any file |
| `test_scripts_start_without_azure` | every script compiles and answers `--help`, and a missing variable stops `cost_control.py` with its name |

## What the tests do not prove

They check that the published numbers follow from the published rows, that the pages quote them, and that the scripts start. They do not call Azure: whether cost controls still behave like this, and whether your subscription's policies allow the alert path, only steps 3 to 7 of the README can show.
