# Testing: Offline Checks and a Fresh Run

[中文](TESTING_CN.md) · back to the [README](../README.md)

Two kinds of checks exist. The offline tests need no Azure access and finish in seconds: they rebuild every published number from the published records and check the pages against them. A fresh run measures your own subscription with the same script; the README's [Steps](../README.md#steps) walk through it.

## What the offline tests check

| Test class in [`tests/test_offline.py`](../tests/test_offline.py) | What it checks |
|---|---|
| `Helpers` | ID shortening keeps the first 8 hex digits; median, minimum, maximum and nearest-rank P90/P99; the count of values under 1 s |
| `RecordsAndSummary` | Every test and client has its records; `results/summary.json` and both tables rebuild from `results/raw` byte for byte; the burst of 1,000 has 1,000 distinct sandboxes, no failure and no HTTP 429; Memory mode kept boot ID and process in every cycle, Disk mode in none; every clone carries the source's boot ID and process |
| `NewRun` | A run built from copies of the published PC records gets its own `summary.json`, tables and charts in its own folder, with neutral client names and "not measured" for the missing in-region client, and the published results do not change; import refuses a file with two warm-up lines, two run tags, a test without its summary file and a second import into the same folder |
| `Pages` | Both READMEs contain every row of the generated tables; every relative link and picture exists; every picture is in `images/SOURCES.json` with its SHA-256; every quoted Microsoft claim, limit and price has a link; English and Chinese pages have the same sections |
| `Privacy` | No full GUID, no subscription, tenant or principal ID of the run and no e-mail address in any text file |
| `Probe` | The guest-state line is parsed correctly; skipped when `azure-containerapps-sandbox` is not installed |

## Run the offline tests

From the repository folder, with Python 3.12 or later; Python 3.11 cannot parse `build_results.py`. `matplotlib` is needed only to draw charts:

```powershell
python -m unittest discover -s tests -v
```

Expected: `Ran 22 tests` and `OK`. Without the Azure SDK one test is skipped, `OK (skipped=1)`; without `matplotlib` one more. Checked on 29 November 2026 with Python 3.13.15 and 3.12.10.

## Rebuild the numbers and charts from the records

```powershell
python scripts/build_results.py
git status --short
```

Expected: `summary.json, tables_en.md, tables_zh.md, time-to-ready-en.png, burst-1000-en.png, time-to-ready-zh.png, burst-1000-zh.png`, and `git status` lists no changed table or summary. The PNG files can differ in bytes with another `matplotlib` version or font; the numbers in them come from the same records. `python scripts/build_results.py --no-charts` skips the charts.

## Check a fresh run

A fresh run writes its records under the `--out` folder of the README steps, `runs/<tag>/raw` and `runs/<tag>/raw_inregion`. `python scripts/build_results.py import --raw runs/<tag>` checks that they come from one finished run and copies them, IDs shortened, into `runs/<tag>/records`; `python scripts/build_results.py build --records runs/<tag>/records --out runs/<tag>/report` writes that run's `summary.json`, `tables_en.md`, `tables_zh.md` and charts into `runs/<tag>/report`. The published records, results and pictures are not touched, so the offline tests keep checking this repository and your report can be compared with `results/tables_en.md` row by row. `build --records` without `--out` is refused for the same reason. Measured on 9 December 2026 on a Windows VM with Python 3.13.17, using copies of the published records of 28 November (20 files from both clients): 3 runs of `import` and `build` together took 2.46 s to 2.63 s, charts included.

## What the tests do not cover

- **The calls to Azure.** Creating, stopping, resuming, forking, bursting and waking sandboxes are tested only by running them; the records in `results/raw` are the evidence of the run on 28 November 2026. The README steps were run again on 29 November 2026; the execution boundary at the top of the README's [Steps](../README.md#steps) says what ran and what did not.
- **The charts' appearance.** The tests check that each picture exists and matches its ledger entry, not what it shows; the pictures were checked by eye on the rendered page.
- **`scripts/inregion.py`.** It needs a sandbox group with a managed identity; its result is the in-region records and the file list with SHA-256 that `pull` prints.
