# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in `Code-of-Book/Chapter1` proves, how to run it, and what is not tested offline.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | pointer parsing, MP4 `ftyp` header detection, size and SHA-256 mismatch handling, CLI exit codes (`0`, `1`, `2`), preserved path `GPT-4V视频.mp4`, and README evidence parity | that Git LFS remote storage is reachable or that a local player decodes the video |
| Local asset inspection | `python examples/inspect_companion_asset.py` | Python 3 standard library only | whether `GPT-4V视频.mp4` on disk is the 132-byte Git LFS pointer or the 1,583,080-byte file, and whether its metadata or digest matches the chapter record | video duration, codec compatibility, or playback quality |
| Pulled-video verification | `python examples/inspect_companion_asset.py --require-hydrated` | Python 3 after `git lfs pull --include "Code-of-Book/Chapter1/**"` | `GPT-4V视频.mp4` is no longer a 132-byte pointer, matches `1,583,080` bytes and SHA-256 `ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2`, and starts with an MP4 `ftyp` header | that your video player supports every stream inside the container |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

The 14 tests require no network, no Git LFS pull, and no third-party Python packages. They run on Python 3.13.17 (Windows 11) and work whether `GPT-4V视频.mp4` on disk is still the 132-byte pointer or already pulled to 1,583,080 bytes.

| Test class | Tests | What it asserts |
|---|---|---|
| `ParseLfsPointerTests` | 3 | valid Git LFS v1 pointer fields (`version`, `oid`, `size`) are parsed; binary MP4 bytes with an `ftyp` box return `None`; pointers with an invalid `oid` or non-positive `size` raise `ValueError` |
| `InspectAssetTests` | 5 | the checked-in `GPT-4V视频.mp4` passes in either `lfs_pointer` state (132 bytes, pointer SHA-256, target `1,583,080` bytes / 1.6 MB) or `hydrated` state; a simulated pulled MP4 returns `hydrated`; wrong byte size or wrong SHA-256 returns `mismatch`; a missing path raises `FileNotFoundError` |
| `CliTests` | 3 | default CLI text output and `--json` output succeed with exit code `0` on a pointer; `--require-hydrated` exits with code `2` and prints the pull command on a pointer; `--require-hydrated` exits with code `0` on a matching MP4 payload |
| `EvidenceParityTests` | 3 | `GPT-4V视频.mp4` stays at its printed book path; `README.md` and `README-CN.md` both record `GPT-4V视频.mp4`, `132`, `1,583,080`, `1.6`, `2024`, `272`, and ISBN `978-7-111-76235-5`; `docs/TESTING.md` and `docs/TESTING_CN.md` link back to the README pair |

## What is not tested offline

- **Git LFS transfer.** Running `git lfs pull --include "Code-of-Book/Chapter1/**"` requires network access to GitHub LFS storage and is not run by `tests/test_offline.py`.
- **Video playback and media streams.** Because the offline check operates on the 132-byte pointer in this checkout, video duration, resolution, frame rate, and playback decoding are not tested here.
