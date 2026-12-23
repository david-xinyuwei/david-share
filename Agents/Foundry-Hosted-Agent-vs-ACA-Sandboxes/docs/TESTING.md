# Testing: Offline Checks and a Fresh Run

[Project README](../README.md) · [All results](RESULTS.md) · [中文](TESTING_CN.md)

Two kinds of checks exist. The offline tests need no Azure sign-in and finish in seconds; they run the test program, check every request the scripts would send, rebuild the published numbers from the records and compare the pages with them. A fresh run measures your own subscription with the same scripts; the [Steps](../README.md#steps) of the README walk through it.

## What the offline tests check

| Test class in [`tests/test_offline.py`](../tests/test_offline.py) | What it checks |
|---|---|
| `Worker` | Three requests count three steps in memory and three lines in the file; a new process starts at 0 in memory and keeps the file; both images install the same library versions |
| `Requests` | Calls to the hosted agent go to the project with the preview header, calls to ACA go to the sandbox group with their own token; an answer that is not 2xx raises with its status; missing settings name the command that writes them; the measured port lets in only the client's addresses, the guarded one only one identity |
| `Bursts` | A session refused with HTTP 429 is tried again and counted; without a second attempt the refusal is a failure; any other error is never repeated |
| `Lifecycle` | The longest pause in a step file gives the step before and after it; a new process after the pause is seen; the last tick before a gap is the moment of the stop |
| `Results` | `results/summary.json` rebuilds from `results/raw` without a difference, and a changed record changes it; the warm-up round is left out and every planned run is there; your own run gets a report beside the published numbers; an empty folder is refused |
| `Pages` | The headline numbers, prices and limits in the README are the ones of the summary and the fact file; both languages have the same numbers in the same tables and the same commands; every local link and picture exists; every picture is in `images/SOURCES.json` with its SHA-256; no subscription, tenant or resource ID, no user folder is in any file |

## Run the offline tests

From the project folder, with Python 3.13 or later and the packages of `requirements.txt`:

```powershell
python -m unittest discover -s tests
```

Expected: `Ran 27 tests` and `OK`. Checked on 23 December 2026 with Python 3.13.17 in a new virtual environment.

## Rebuild the numbers and the charts

```powershell
python scripts/build_results.py --check
python scripts/build_results.py
```

The first command changes nothing and prints `results/summary.json matches results/raw`. The second writes `results/summary.json` and the two charts `images/speed-en.png` and `images/speed-zh.png` again. The charts can differ in bytes with another version of `matplotlib` or other fonts; the test for the picture ledger then fails although the numbers are the same. `git restore images` brings the published files back.

## Check a fresh run

`python scripts/build_results.py --run runs/first` reads `perf.jsonl` and `lifecycle.json` of your run and writes `runs/first/report.md`: your medians, minimums and maximums beside the published ones, and one line per interruption. The published records are not touched. Compare the order of the two services and the size of the differences, not single milliseconds; 22 of the 32 medians of the two published runs, 6 to 8 hours apart, differ by less than 10%, and the largest difference is a download of 45 MB from ACA: 0.65 s in the first run, 0.96 s in the second.

## What the tests do not cover

- **The calls to Azure themselves.** Creating, stopping, waking, killing and deleting are tested only by running them. The records in `results/raw` are the evidence of the two runs on 22 and 23 December 2026.
- **`remove.py --yes`.** The script was run without `--yes`, which lists the resources. The deletion was not carried out, because the resource group of the second run is kept.
- **Operations that only this repository's records show.** [`operations.py`](../scripts/operations.py) repeats 35 central operations. The portal checks, the command lines and the rarer SDK methods of the first run were driven by separate scripts that are tied to its environment and are not published; their outcomes are in [`operations.jsonl`](../results/raw/operations.jsonl).
- **How the pictures look.** The tests compare each picture with its ledger entry, not with its meaning. The pages were rendered and read by the author before publication.
- **A second reader of the Chinese pages.** The tests compare numbers, tables and commands of both languages; an independent review of the wording has not been done.
