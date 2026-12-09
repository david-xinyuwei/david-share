# Chapter 1: Understanding Large Language Models — Companion Video and Git LFS Asset Check

[![Book: China Machine Press, 2024](https://img.shields.io/badge/book-China%20Machine%20Press%202024-0078D4)](#purpose)
[![Asset: 1 MP4 via Git LFS (1.6 MB)](https://img.shields.io/badge/asset-1%20MP4%20%C2%B7%20Git%20LFS%201.6%20MB-0078D4)](#results)
[![Offline tests: 14 unittest](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

This folder holds the companion file for Chapter 1, *Understanding large language models* (认识大语言模型), of the book [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md) (《大语言模型原理、训练及应用——基于GPT》, by Xinyu Wei, Xuebing Bai and Boyang Zhou, China Machine Press, September 2024, 272 pages, ISBN `978-7-111-76235-5`; publisher listing on [Douban](https://book.douban.com/subject/37196036/)). Across the book's 7 chapters, 6 chapters have companion files and Chapter 2 has none. Because the Chapter 1 video is stored with Git LFS, a clone without `git lfs pull` leaves a 132-byte text pointer on disk that video players cannot open. This folder answers two questions:

1. What companion file does Chapter 1 contain, and how is it stored in this repository?
2. How can you verify offline whether `GPT-4V视频.mp4` on disk is still a Git LFS pointer or the pulled video?

The answers are under [Results](#results). To pull the video and run the local check, follow [Steps](#steps). What the offline tests check is in [docs/TESTING.md](docs/TESTING.md).

Three things to know before you start: the book was published in September 2024, and this folder was first committed on 1 September 2024 ([`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a), in the earlier history kept by the tag [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1)), and the current branch history starts at `0f9ffd4b` on 15 June 2026; the companion file path `GPT-4V视频.mp4` matches the path printed in the book and is kept unchanged; and the checkout verified on 8 December 2026 holds only the 132-byte Git LFS pointer, so video duration, resolution, codec, and playback are not recorded here.

## Results

Two results, in the order of the work:

1. [Chapter 1 holds one Git LFS companion video](#result-1-chapter-1-holds-one-git-lfs-companion-video): 1 media file (`GPT-4V视频.mp4`), tracked by Git LFS with a target size of 1,583,080 bytes (1.6 MB).
2. [Offline inspection separates the 132-byte pointer from the 1,583,080-byte video](#result-2-offline-inspection-separates-the-132-byte-pointer-from-the-1583080-byte-video): `examples/inspect_companion_asset.py` checks the 132-byte pointer and pulled-video digest offline, backed by 14 `unittest` checks.

Where they come from: book metadata comes from the parent index [../README.md](../README.md) and the publisher listing on [Douban](https://book.douban.com/subject/37196036/); LFS tracking comes from [../../.gitattributes](../../.gitattributes) (`*.mp4 filter=lfs`); pointer byte counts and SHA-256 digests come from reading [`GPT-4V视频.mp4`](GPT-4V%E8%A7%86%E9%A2%91.mp4) directly and running [`examples/inspect_companion_asset.py`](examples/inspect_companion_asset.py) and [`tests/test_offline.py`](tests/test_offline.py) on 8 December 2026 (test scope in [`docs/TESTING.md`](docs/TESTING.md)).

### Result 1: Chapter 1 holds one Git LFS companion video

| File | What it is | Size |
|---|---|---|
| [`GPT-4V视频.mp4`](GPT-4V%E8%A7%86%E9%A2%91.mp4) | A GPT-4V demonstration video | 1,583,080 bytes (1.6 MB), stored with Git LFS |

In the repository root, [../../.gitattributes](../../.gitattributes) tracks all `*.mp4` files through Git LFS (`filter=lfs diff=lfs merge=lfs -text`). On disk before running `git lfs pull`, [`GPT-4V视频.mp4`](GPT-4V%E8%A7%86%E9%A2%91.mp4) is a 132-byte UTF-8 Git LFS v1 pointer (`https://git-lfs.github.com/spec/v1`, pointer SHA-256 `172f9f4e7f5574b9592dbe7e988269493887414442015a11d5606d83af2dfad7`) referencing target SHA-256 `ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2` and target size 1,583,080 bytes (1.6 MB). Limits: the binary video payload was not pulled in the 8 December 2026 offline check, so video duration, resolution, codec, and visual content are not recorded.

### Result 2: Offline inspection separates the 132-byte pointer from the 1,583,080-byte video

Running [`examples/inspect_companion_asset.py`](examples/inspect_companion_asset.py) on 8 December 2026 against the checked-in pointer exited with status 0 and printed:

```text
File: GPT-4V视频.mp4
Status: lfs_pointer
Disk size: 132 bytes
Disk SHA-256: 172f9f4e7f5574b9592dbe7e988269493887414442015a11d5606d83af2dfad7
LFS spec: https://git-lfs.github.com/spec/v1
Target size: 1,583,080 bytes (1.6 MB)
Target SHA-256: ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2
Metadata matches chapter record: yes
Next step: run `git lfs pull --include "Code-of-Book/Chapter1/**"` from the repository root.
```

With `--require-hydrated`, the same pointer exited with status 2 and printed the pull command on `stderr`. After `git lfs pull`, the script checks that the file on disk is 1,583,080 bytes, matches SHA-256 `ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2`, and starts with an MP4 `ftyp` header (`Status: hydrated`, exit code 0). All 14 checks in [`tests/test_offline.py`](tests/test_offline.py) passed on Python 3.13.17 (Windows 11); details are in [`docs/TESTING.md`](docs/TESTING.md).

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline unit tests (step 1: `python -m unittest discover -s tests`, 14 tests) | your machine; measured on Windows 11 with Python 3.13.17 | under 1 second | no Azure charge |
| Local asset inspection (step 2: `python examples/inspect_companion_asset.py`) | your machine | not recorded | no Azure charge |
| Git LFS pull of the video (step 3: `git lfs pull --include "Code-of-Book/Chapter1/**"`) | repository root on your machine, downloading from GitHub LFS storage | not recorded | no Azure charge |
| Pulled-video verification (step 4: `python examples/inspect_companion_asset.py --require-hydrated`) | your machine | not recorded | no Azure charge |

Where these come from: the offline-test time was measured on 8 December 2026 by running `python -m unittest discover -s tests` in this folder three times on Windows 11 with Python 3.13.17; each run of the 14 tests in [`tests/test_offline.py`](tests/test_offline.py), Python start-up included, finished in under 1 second (test scope in [`docs/TESTING.md`](docs/TESTING.md)). No file in this folder records the time of steps 2 to 4, and the check on 8 December 2026 did not pull the video, so the download time of the 1,583,080-byte file is not known. No step creates an Azure resource, so no Azure list price (Azure Retail Prices API, Linux pay-as-you-go) applies. The figures do not include the clone and sparse checkout of step 1, the network transfer of the video in step 3, or opening the video in a player.

## Steps

These steps fetch this chapter folder, run the offline tests, pull the Git LFS video, and verify the file on disk.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the chapter folder and run the 14 offline tests | `git clone --filter=blob:none --sparse`, `git sparse-checkout set Code-of-Book/Chapter1`, `python -m unittest discover -s tests` | not recorded |
| 2 | your machine | inspect the local file status before pulling LFS | `python examples/inspect_companion_asset.py` | not recorded |
| 3 | repository root | pull the 1,583,080-byte video from Git LFS | `git lfs pull --include "Code-of-Book/Chapter1/**"` | not recorded |
| 4 | your machine | verify the pulled file and open it in a video player | `python examples/inspect_companion_asset.py --require-hydrated` | not recorded |

Prerequisites:

- **Git and Git LFS.** Required to clone the repository and download the `1.6` MB MP4 from Git LFS storage.
- **Python.** Python 3 standard library only; no third-party packages are installed. Tested with Python 3.13.17 on Windows 11. Linux and macOS were not tested.
- **Video player.** Any local media player that opens `.mp4` files after step 3 completes.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter1
cd Code-of-Book/Chapter1
python -m unittest discover -s tests
```

The test command needs no network access and ends with:

```text
Ran 14 tests in <n>s

OK
```

### 2. Inspect the local file and pull the Git LFS video

Check the local file state inside `Code-of-Book/Chapter1`, pull the video from the repository root, then require a hydrated file:

```bash
python examples/inspect_companion_asset.py
cd ../..
git lfs pull --include "Code-of-Book/Chapter1/**"
cd Code-of-Book/Chapter1
python examples/inspect_companion_asset.py --require-hydrated
```

Before `git lfs pull`, the first command prints `Status: lfs_pointer` and `Disk size: 132 bytes` (exit code 0). After `git lfs pull`, the last command prints `Status: hydrated`, `Disk size: 1,583,080 bytes`, and `MP4 ftyp header: yes` (exit code 0). Then open `GPT-4V视频.mp4` in your video player.

### If a step stops

| You see | Do |
|---|---|
| `ERROR: companion file is still a Git LFS pointer (132 bytes)` (exit code 2) | run `git lfs pull --include "Code-of-Book/Chapter1/**"` from the repository root, then re-run `python examples/inspect_companion_asset.py --require-hydrated` |
| `ERROR: file not found:` | run the command from `Code-of-Book/Chapter1` or pass the path to `GPT-4V视频.mp4` explicitly |
| `ERROR: invalid Git LFS pointer` | restore the file from Git (`git checkout -- "Code-of-Book/Chapter1/GPT-4V视频.mp4"`) before pulling with Git LFS |
| `ERROR: size mismatch` | re-run `git lfs pull --include "Code-of-Book/Chapter1/**"` to complete a truncated download |
| `ERROR: SHA-256 mismatch` | remove the corrupted local copy, re-run `git lfs pull --include "Code-of-Book/Chapter1/**"`, and check again |
| Video player fails to open `GPT-4V视频.mp4` | run `python examples/inspect_companion_asset.py`: a 132-byte file is still the Git LFS pointer rather than the 1.6 MB video |
