# Testing: Offline Checks and a Fresh Run

[中文](TESTING_CN.md) · [README](../README.md) · [Results](RESULTS.md)

Two kinds of checks exist. The offline tests need no Azure access and finish in seconds: they rebuild every published number from the published records and check the pages against them. A fresh run measures your own subscription with the same script; the README's [Steps](../README.md#steps) walk through it.

## What the offline tests check

| Test class in [`tests/test_offline.py`](../tests/test_offline.py) | What it checks |
|---|---|
| `Helpers` | ID shortening keeps the first 8 hex digits; median, minimum, maximum and nearest-rank P90/P99; the count of values under 1 s |
| `RecordsAndSummary` | Every test and client has its records; `results/summary.json` and both tables rebuild from `results/raw` byte for byte; the burst of 1,000 has 1,000 distinct sandboxes, no failure and no HTTP 429; Memory mode kept boot ID and process in every cycle, Disk mode in none; every clone carries the source's boot ID and process |
| `Pages` | Both READMEs contain every row of the generated tables; every relative link and picture exists; every picture is in `images/SOURCES.json` with its SHA-256; every quoted Microsoft claim, limit and price has a link; English and Chinese pages have the same sections |
| `Privacy` | No full GUID, no subscription, tenant or principal ID of the run and no e-mail address in any text file |
| `Probe` | The guest-state line is parsed correctly; skipped when `azure-containerapps-sandbox` is not installed |

## Run the offline tests

From the repository folder, with Python 3.11 or later (`build_results.py` imports `matplotlib` only to draw the charts):

```powershell
python -m unittest discover -s tests -v
```

Expected: `Ran 16 tests` and `OK`; without the Azure SDK, `OK (skipped=1)`.

## Rebuild the numbers and charts from the records

```powershell
python scripts/build_results.py
git status --short
```

Expected: `summary.json, tables_en.md, tables_zh.md, time-to-ready-en.png, burst-1000-en.png, time-to-ready-zh.png, burst-1000-zh.png`, and `git status` lists no changed table or summary. The PNG files can differ in bytes with another `matplotlib` version or font; the numbers in them come from the same records. `python scripts/build_results.py --no-charts` skips the charts.

## Check a fresh run

A fresh run writes new records under the `--out` folder of the README steps. `python scripts/build_results.py import --raw <run folder>` copies them into `results/raw` with IDs shortened, and `python scripts/build_results.py` rebuilds the summary, tables and charts from them. The offline tests then check your records instead of this repository's; `test_readme_quotes_the_generated_tables` fails until the README tables carry your numbers, which shows where the page and the records disagree.

## What the tests do not cover

- **The calls to Azure.** Creating, stopping, resuming, forking, bursting and waking sandboxes are tested only by running them; the records in `results/raw` are the evidence of the run on 28 November 2026.
- **The charts' appearance.** The tests check that each picture exists and matches its ledger entry, not what it shows; the pictures were checked by eye on the rendered page.
- **`scripts/inregion.py`.** It needs a sandbox group with a managed identity; its result is the in-region records and the file list with SHA-256 that `pull` prints.
