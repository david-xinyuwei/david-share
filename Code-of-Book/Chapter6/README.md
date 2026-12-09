# Chapter 6: Building Copilot Applications — BikeBee Companion Files and Git LFS Check

[![Book: China Machine Press, 2024](https://img.shields.io/badge/book-China%20Machine%20Press%202024-0078D4)](../README.md)
[![Assets: 2 Office files via Git LFS (3.7 MB)](https://img.shields.io/badge/assets-2%20Office%20files%20%C2%B7%20Git%20LFS%203.7%20MB-0078D4)](#results)
[![Offline tests: 16 unittest](https://img.shields.io/badge/offline%20tests-16%20unittest-0078D4)](docs/TESTING.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

This folder holds the companion files for Chapter 6, *Building Copilot applications* (Copilot应用开发实践), of the book [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md) (《大语言模型原理、训练及应用——基于GPT》, by Xinyu Wei, Xuebing Bai and Boyang Zhou, China Machine Press, September 2024, 272 pages, ISBN `978-7-111-76235-5`; publisher listing on [Douban](https://book.douban.com/subject/37196036/)). Across the book's 7 chapters, 6 chapters have companion files and Chapter 2 has none. Both Chapter 6 BikeBee sample Office files are stored with Git LFS, so a clone without `git lfs pull` leaves 131-byte and 132-byte text pointers on disk that Word and PowerPoint cannot open. This folder answers two questions:

1. What companion files does Chapter 6 contain, and how are they stored in this repository?
2. How can you verify offline whether the two BikeBee Office files on disk are still Git LFS pointers or the pulled documents?

The answers are under [Results](#results). To pull the files and run the local check, follow [Steps](#steps). What the offline tests check is in [docs/TESTING.md](docs/TESTING.md).

Three things to know before you start: the book was published in September 2024, and this folder was first committed on 1 September 2024 ([`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a), in the earlier history kept by the tag [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1)), and the current branch history starts at `0f9ffd4b` on 15 June 2026; both companion file paths (`BikeBee - The Ultimate Bike Locking Solution.docx` and `BikeBee - The Ultimate Bike Locking Solution.pptx`) match the book and are kept unchanged; and the checkout verified on 8 December 2026 holds only the 131-byte and 132-byte Git LFS pointers, so document page count, slide count, text contents, and Office rendering are not recorded here.

## Results

Two results, in the order of the work:

1. [Chapter 6 holds two Git LFS companion Office files](#result-1-chapter-6-holds-two-git-lfs-companion-office-files): 2 files (`BikeBee - The Ultimate Bike Locking Solution.docx` at 153,088 bytes / 0.15 MB and `BikeBee - The Ultimate Bike Locking Solution.pptx` at 3,554,816 bytes / 3.6 MB), totaling 3,707,904 bytes (3.7 MB) under Git LFS.
2. [Offline inspection separates the 263-byte pointers from the 3,707,904-byte documents](#result-2-offline-inspection-separates-the-263-byte-pointers-from-the-3707904-byte-documents): `examples/inspect_companion_assets.py` checks the 131-byte `.docx` pointer, the 132-byte `.pptx` pointer, and pulled OOXML digests offline, backed by 16 `unittest` checks.

Where they come from: book metadata comes from the parent index [../README.md](../README.md) and the publisher listing on [Douban](https://book.douban.com/subject/37196036/); LFS tracking rules come from [../../.gitattributes](../../.gitattributes) (`*.docx filter=lfs` and `*.pptx filter=lfs`); pointer byte counts and SHA-256 digests come from reading [`BikeBee - The Ultimate Bike Locking Solution.docx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.docx) and [`BikeBee - The Ultimate Bike Locking Solution.pptx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.pptx) directly and running [`examples/inspect_companion_assets.py`](examples/inspect_companion_assets.py) and [`tests/test_offline.py`](tests/test_offline.py) on 8 December 2026 (test scope in [`docs/TESTING.md`](docs/TESTING.md)).

### Result 1: Chapter 6 holds two Git LFS companion Office files

| File | What it is | Size |
|---|---|---|
| [`BikeBee - The Ultimate Bike Locking Solution.docx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.docx) | A product document for BikeBee, a bike lock | 153,088 bytes (0.15 MB), stored with Git LFS |
| [`BikeBee - The Ultimate Bike Locking Solution.pptx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.pptx) | A presentation about the same product | 3,554,816 bytes (3.6 MB), stored with Git LFS |

In the repository root, [../../.gitattributes](../../.gitattributes) tracks all `*.docx` and `*.pptx` files through Git LFS (`filter=lfs diff=lfs merge=lfs -text`). Before `git lfs pull`, the two files on disk are UTF-8 Git LFS v1 pointers (`https://git-lfs.github.com/spec/v1`, 263 bytes combined):

- [`BikeBee - The Ultimate Bike Locking Solution.docx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.docx): 131-byte pointer (pointer SHA-256 `b34b1b72543d09cb756279ca82516c39f015cc889f7568feadd9a7569e74c525`) pointing to target SHA-256 `2d815a85b73429ab708f0c2b521ba17c8a37f048bb994bf1a644466eaf506f3f` and target size 153,088 bytes (0.15 MB).
- [`BikeBee - The Ultimate Bike Locking Solution.pptx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.pptx): 132-byte pointer (pointer SHA-256 `5c1079f80563fef7bdffebe0d8b1a9438a7581d70f498c5d38dcdeaed2cf8599`) pointing to target SHA-256 `11be03b07c885fb58cde4dbef1fee92fe6643fbe703dcf6cfa0a8444e69ed5ae` and target size 3,554,816 bytes (3.6 MB).

Together, the two target files total 3,707,904 bytes (3.7 MB). Limits: the binary Office payloads were not pulled in the 8 December 2026 offline check, so text contents, page counts, slide counts, and visual layouts are not recorded.

### Result 2: Offline inspection separates the 263-byte pointers from the 3,707,904-byte documents

Running [`examples/inspect_companion_assets.py`](examples/inspect_companion_assets.py) on 8 December 2026 against the checked-in pointers exited with status 0 and printed:

```text
File: BikeBee - The Ultimate Bike Locking Solution.docx
Status: lfs_pointer
Disk size: 131 bytes
Disk SHA-256: b34b1b72543d09cb756279ca82516c39f015cc889f7568feadd9a7569e74c525
LFS spec: https://git-lfs.github.com/spec/v1
Target size: 153,088 bytes (0.15 MB)
Target SHA-256: 2d815a85b73429ab708f0c2b521ba17c8a37f048bb994bf1a644466eaf506f3f
Metadata matches chapter record: yes

File: BikeBee - The Ultimate Bike Locking Solution.pptx
Status: lfs_pointer
Disk size: 132 bytes
Disk SHA-256: 5c1079f80563fef7bdffebe0d8b1a9438a7581d70f498c5d38dcdeaed2cf8599
LFS spec: https://git-lfs.github.com/spec/v1
Target size: 3,554,816 bytes (3.6 MB)
Target SHA-256: 11be03b07c885fb58cde4dbef1fee92fe6643fbe703dcf6cfa0a8444e69ed5ae
Metadata matches chapter record: yes

Summary: 2 files (2 lfs_pointer, 0 hydrated, 0 mismatch)
Total disk size: 263 bytes
Total target size: 3,707,904 bytes (3.7 MB)
All metadata matches chapter record: yes
Next step: run `git lfs pull --include "Code-of-Book/Chapter6/**"` from the repository root.
```

With `--require-hydrated`, the same pointer files exited with status 2 and printed the pull command on `stderr`. After `git lfs pull`, the script verifies that both files on disk match 153,088 bytes and 3,554,816 bytes, match their recorded SHA-256 digests, and start with a `PK\x03\x04` OOXML ZIP header (`Status: hydrated`, exit code 0). All 16 checks in [`tests/test_offline.py`](tests/test_offline.py) passed on Python 3.13.17 (Windows 11); details are in [`docs/TESTING.md`](docs/TESTING.md).

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline unit tests (step 1: `python -m unittest discover -s tests`, 16 tests) | your machine; measured on Windows 11 with Python 3.13.17 | under 1 second | no Azure charge |
| Local file inspection (step 2: `python examples/inspect_companion_assets.py`) | your machine | not recorded | no Azure charge |
| Git LFS pull of the two Office files (step 3: `git lfs pull --include "Code-of-Book/Chapter6/**"`) | repository root on your machine, downloading from GitHub LFS storage | not recorded | no Azure charge |
| Pulled-file verification (step 4: `python examples/inspect_companion_assets.py --require-hydrated`) | your machine | not recorded | no Azure charge |

Where these come from: the offline-test time was measured on 8 December 2026 by running `python -m unittest discover -s tests` in this folder three times on Windows 11 with Python 3.13.17; each run of the 16 tests in [`tests/test_offline.py`](tests/test_offline.py), Python start-up included, finished in under 1 second (test scope in [`docs/TESTING.md`](docs/TESTING.md)). No file in this folder records the time of steps 2 to 4, and the check on 8 December 2026 did not pull the two Office files, so the download time of their 3,707,904 bytes is not known. No step creates an Azure resource, so no Azure list price (Azure Retail Prices API, Linux pay-as-you-go, read 8 December 2026) applies. The figures do not include the clone and sparse checkout of step 1, the network transfer of step 3, or opening the files in Word and PowerPoint.

## Steps

These steps fetch this chapter folder, run the offline tests, pull the two Git LFS Office files, and verify them on disk.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the chapter folder and run the 16 offline tests | `git clone --filter=blob:none --sparse`, `git sparse-checkout set Code-of-Book/Chapter6`, `python -m unittest discover -s tests` | not recorded |
| 2 | your machine | inspect both local files before pulling LFS | `python examples/inspect_companion_assets.py` | not recorded |
| 3 | repository root | pull the 3,707,904-byte `.docx` and `.pptx` files from Git LFS | `git lfs pull --include "Code-of-Book/Chapter6/**"` | not recorded |
| 4 | your machine | verify both pulled files and open them in Word and PowerPoint | `python examples/inspect_companion_assets.py --require-hydrated` | not recorded |

Prerequisites:

- **Git and Git LFS.** Required to clone the repository and download the `0.15` MB `.docx` and `3.6` MB `.pptx` files (`3.7` MB total) from Git LFS storage.
- **Python.** Python 3 standard library only; no third-party packages are installed. Tested with Python 3.13.17 on Windows 11. Linux and macOS were not tested.
- **Word and PowerPoint.** Microsoft Word and Microsoft PowerPoint (or compatible Office applications) to open the pulled files after step 3 completes.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter6
cd Code-of-Book/Chapter6
python -m unittest discover -s tests
```

The test command needs no network access and ends with:

```text
Ran 16 tests in <n>s

OK
```

### 2. Inspect the local files and pull the Git LFS documents

Check the local file state inside `Code-of-Book/Chapter6`, pull both Office files from the repository root, then require hydrated files:

```bash
python examples/inspect_companion_assets.py
cd ../..
git lfs pull --include "Code-of-Book/Chapter6/**"
cd Code-of-Book/Chapter6
python examples/inspect_companion_assets.py --require-hydrated
```

Before `git lfs pull`, the first command prints `Status: lfs_pointer` for both files and `Total disk size: 263 bytes` (exit code 0). After `git lfs pull`, the last command prints `Status: hydrated`, `OOXML ZIP header: yes`, and `Total disk size: 3,707,904 bytes` (exit code 0). Then open `BikeBee - The Ultimate Bike Locking Solution.docx` in Word and `BikeBee - The Ultimate Bike Locking Solution.pptx` in PowerPoint.

### If a step stops

| You see | Do |
|---|---|
| `ERROR: 2 companion file(s) are still Git LFS pointers (263 bytes on disk)` (exit code 2) | run `git lfs pull --include "Code-of-Book/Chapter6/**"` from the repository root, then re-run `python examples/inspect_companion_assets.py --require-hydrated` |
| `ERROR: file not found:` | run the command from `Code-of-Book/Chapter6` or pass the folder path holding both BikeBee files explicitly |
| `ERROR: invalid Git LFS pointer` | restore both files from Git (`git checkout -- "Code-of-Book/Chapter6/BikeBee - The Ultimate Bike Locking Solution.docx" "Code-of-Book/Chapter6/BikeBee - The Ultimate Bike Locking Solution.pptx"`) before pulling with Git LFS |
| `ERROR: ... size mismatch` | re-run `git lfs pull --include "Code-of-Book/Chapter6/**"` to complete a truncated download |
| `ERROR: ... SHA-256 mismatch` | remove the corrupted local copy, re-run `git lfs pull --include "Code-of-Book/Chapter6/**"`, and check again |
| Word or PowerPoint reports a corrupted file when opening either BikeBee file | run `python examples/inspect_companion_assets.py`: files of about 130 bytes (131 and 132 bytes) are still Git LFS pointers rather than the 0.15 MB document and 3.6 MB presentation |
