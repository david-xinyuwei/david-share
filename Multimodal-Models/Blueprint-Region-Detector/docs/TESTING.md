# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page describes what the offline checks in this repository prove, how the numbers in the README tie back to the code and stored images, and what is not tested without a CUDA GPU and SAM checkpoints.

## The two checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only (no GPU, OpenCV, PyTorch, or SAM checkpoints) | `detect_v13.py` and `detect_v11.py` parse cleanly; CLI flags and defaults match the documentation; `get_params`, `merge_and_nms`, `nms`, and `scale_entities` enforce their documented thresholds and priority rules; `cc_whitespace_detect` searches 36 morphology combos with `connectedComponentsWithStats`; all 7 PNG assets exist and full-resolution output PNGs match the documented sizes (`4344×3266`, `1592×1316`, `4000×3000`); README numbers match `docs/EXPLANATION.md` and average arithmetic | that SAM 2.1 or SAM 1 installs, downloads, or produces the same masks on your machine |
| Live GPU inference | `python detect_v13.py <input.png> -o output/ -m checkpoints/sam2.1_hiera_large.pt` | CUDA GPU (16 GB+ VRAM recommended, tested on NVIDIA A10 24 GB), PyTorch 2.5.1+, OpenCV, NumPy, SAM 2.1 installed from source, `sam2.1_hiera_large.pt`, and a blueprint image | end-to-end mask generation, style classification, building outline extraction, 36-combo CC white-space search, and `<input>_v13.png` / `<input>_v13.json` output on your own floor plan | accuracy on unseen blueprint styles without ground-truth labels |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 16 tests call no GPU, download no model weights, and import no third-party packages. Pure-Python functions (`get_params`, `merge_and_nms`, `nms`, `scale_entities`) are extracted by AST from [`detect_v13.py`](../detect_v13.py) and [`detect_v11.py`](../detect_v11.py) so they execute directly without triggering top-level `cv2`, `numpy`, or `torch` imports.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestScriptSyntaxAndStructure` | 5 | both [`detect_v13.py`](../detect_v13.py) and [`detect_v11.py`](../detect_v11.py) parse with `ast.parse`; every expected pipeline function is defined; `parse_args` flags and defaults match the documented CLI options for both scripts |
| `TestPureAlgorithmLogic` | 4 | `get_params` returns distinct 9-key threshold sets for `gray_fill` and `line_enclosed`; `merge_and_nms` suppresses high-IoU duplicates, contained sub-boxes, and centers outside the 20 px building margin while keeping separate rooms; `cc_whitespace_detect` iterates over `3 × 3 × 4 = 36` combos using `connectedComponentsWithStats` rather than `floodFill`; `detect_v11.py` `nms` ranks `SAM` ahead of overlapping `CC` boxes and `scale_entities` rescales coordinates and area by `scale` and `scale²` |
| `TestImageAssetsAndDimensions` | 3 | all 7 PNG files under `images/` exist with valid PNG signatures; full-resolution `HQA1579_v13.png`, `HQA3883_v13.png`, and `HQ8507_v13.png` headers match `4344×3266`, `1592×1316`, and `4000×3000`; the 4 comparison panels are landscape images |
| `TestDocumentationAndEvidenceParity` | 4 | exact root and `docs/` filenames exist and Chinese docs link back to both `../README-CN.md` and `../README.md`; CubiCasa5K entity counts, resolutions, runtimes, and key model figures match across `README.md`, `README-CN.md`, and `docs/EXPLANATION.md`; the reported average precision (~83%), recall (~91%), and overall score (8.5/10) match the arithmetic means of the three blueprints; `detect_v13.py` writes the documented JSON schema keys and raises `FileNotFoundError` on unreadable input |

## What is not tested offline

- **SAM 2.1 and SAM 1 forward passes.** Mask generation depends on PyTorch, CUDA, `sam2` (v13) or `segment_anything` (v11), and downloaded checkpoints that are excluded by `.gitignore`.
- **OpenCV image processing paths.** `detect_style`, `find_building_outline`, `cc_whitespace_detect` runtime execution, and `draw_results` require `cv2` and `numpy` and are verified structurally rather than executed in the standard-library test suite.
- **CubiCasa5K accuracy re-scoring.** The repository stores the annotated output PNGs and comparison panels, not the original CubiCasa5K inputs, ground-truth polygons, `*_v13.json` logs, or GPT-4o evaluation script. The evaluation numbers in the README come verbatim from [`docs/EXPLANATION.md`](EXPLANATION.md).
- **CPU-only inference.** `sam_detect` in [`detect_v13.py`](../detect_v13.py) wraps inference in `torch.autocast("cuda", dtype=torch.bfloat16)`; CPU execution without editing that line is not verified.
