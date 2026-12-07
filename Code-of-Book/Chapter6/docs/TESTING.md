# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in `Code-of-Book/Chapter6` proves, how to run it, and what is not tested offline.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | Git LFS pointer parsing, OOXML ZIP header detection, size and SHA-256 mismatch handling, CLI exit codes (`0`, `1`, `2`), preserved file paths for both BikeBee files, and README evidence parity | that Git LFS remote storage is reachable or that Word and PowerPoint open the files without warnings |
| Local asset inspection | `python examples/inspect_companion_assets.py` | Python 3 standard library only | whether `BikeBee - The Ultimate Bike Locking Solution.docx` and `BikeBee - The Ultimate Bike Locking Solution.pptx` on disk are the 131-byte and 132-byte Git LFS pointers or the pulled 153,088-byte and 3,554,816-byte files, and whether their metadata or digests match the chapter record | page count, slide count, layout, or visual rendering inside Office |
| Pulled-file verification | `python examples/inspect_companion_assets.py --require-hydrated` | Python 3 after `git lfs pull --include "Code-of-Book/Chapter6/**"` | neither file is still a Git LFS pointer, byte sizes match `153,088` and `3,554,816` (`3,707,904` bytes total), SHA-256 digests match both recorded OIDs, and both files start with a `PK\x03\x04` OOXML ZIP header | how Microsoft Word or PowerPoint renders fonts, slides, or embedded media |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

The 16 tests require no network, no Git LFS pull, and no third-party Python packages. They run on Python 3.13.17 (Windows 11) and pass whether the two BikeBee files on disk are still the 131-byte and 132-byte pointers or already pulled to 153,088 and 3,554,816 bytes.

| Test class | Tests | What it asserts |
|---|---|---|
| `ParseLfsPointerTests` | 4 | valid Git LFS v1 pointer fields (`version`, `oid`, `size`) are parsed; binary OOXML ZIP bytes (`PK\x03\x04`) return `None` and pass `has_zip_header`; invalid `oid`, non-positive `size`, and unknown `version` values raise `ValueError` |
| `InspectAssetTests` | 6 | both checked-in BikeBee files pass in either `lfs_pointer` state (131 and 132 bytes, pointer SHA-256 digests, target sizes `153,088` and `3,554,816` bytes, total `3,707,904` bytes / 3.7 MB) or `hydrated` state; megabyte formatting produces `0.15 MB`, `3.6 MB`, and `3.7 MB`; a simulated pulled OOXML file returns `hydrated`; wrong byte size or wrong SHA-256 returns `mismatch`; a missing path raises `FileNotFoundError` |
| `CliTests` | 3 | default CLI text output and `--json` output succeed with exit code `0` on a pointer directory; `--require-hydrated` exits with code `2` and prints the pull command on pointers; two simulated matching OOXML files pass with `hydrated_count=2` and `OOXML ZIP header: yes` |
| `EvidenceParityTests` | 3 | `BikeBee - The Ultimate Bike Locking Solution.docx` and `BikeBee - The Ultimate Bike Locking Solution.pptx` stay at their printed book paths; `README.md` and `README-CN.md` both record both filenames, `131`, `132`, `263`, `153,088`, `0.15`, `3,554,816`, `3.6`, `3,707,904`, `3.7`, `2024`, `272`, and ISBN `978-7-111-76235-5`; `docs/TESTING.md` and `docs/TESTING_CN.md` link back to the README pair |

## What is not tested offline

- **Git LFS transfer.** Running `git lfs pull --include "Code-of-Book/Chapter6/**"` requires network access to GitHub LFS storage and is not executed by `tests/test_offline.py`.
- **Document and slide contents.** Because the checkout verified on 8 December 2026 holds only the 131-byte and 132-byte Git LFS pointers, text contents, page counts, slide counts, layouts, and Office rendering are not tested here.
