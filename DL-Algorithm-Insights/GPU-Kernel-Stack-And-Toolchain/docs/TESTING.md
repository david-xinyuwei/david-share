# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, what each offline test class asserts, how the chapter rendering scripts run, and what is not tested.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all root pages, docs pages, 3 chapter folders, 5 chapter scripts, 29 key figures, and both data/LFS artifacts exist; all 4 chapter `.py` scripts pass `ast.parse` and keep their documented functions and constants; the worked formulas (layout dot product, 5D vector width, LDS bank conflict, E1 geometry and viewport math, E1/E2 timing ratios, ray-sphere and ray-triangle math, Groq 3 LPX rack arithmetic) match the articles; every number in the root README Results list appears in its source doc or chapter | that Blender GPU rendering or hardware profiling passes on a live GPU host |
| Software rasterizer and ray tracer (E1–E2) | `python3 scripts/e1_software_rasterizer.py --width 640 --height 480` and `python3 scripts/e2_ray_tracer.py --width 320 --height 240 --scene showcase --max-depth 3` (inside `GPU-3D-Rendering-and-Reconstruction/`, after creating `results/e1_rasterizer` and `results/e2_raytracer`) | Python 3 with `numpy` and `Pillow` (CPU only) | the 5-step coordinate pipeline, Edge Function rasterizer, Z-Buffer, and recursive ray tracer render the cube and sphere scenes and write timing JSON locally | GPU hardware rasterizer or RT Core speedup |
| Pixel-level comparison (E3) | `python3 scripts/e3_compare_results.py --img1 results/e1_rasterizer/e1_final_render.png --img2 results/e2_raytracer/e2_match_e1_render.png` (inside `GPU-3D-Rendering-and-Reconstruction/`) | Python 3 with `numpy` and `Pillow`, plus E1 and E2 `match_e1` renders | computes MSE, simplified SSIM, pixel-difference buckets, heatmap, and side-by-side comparison PNG | perceptual image quality beyond pixel-level MSE/SSIM |
| Blender EEVEE vs Cycles and GPU monitor (E4–E5) | `xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py` and `bash scripts/e5_gpu_core_monitor.sh idle` (inside `GPU-3D-Rendering-and-Reconstruction/`) | Linux GPU VM with Blender (`bpy`), `xvfb`, `nvidia-smi`, and writable `/root/rendering-experiments/` (or edited `OUTPUT_DIR`) | reproduces EEVEE vs Cycles rendering behavior and 30-second `nvidia-smi` sampling on a GPU host | compatibility across all vGPU drivers or physical GPU SKUs |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 20 tests require no GPU, no network access, and no third-party Python package.

| Test class | Tests | What it asserts |
|---|---:|---|
| `ChapterStructureTests` | 5 | root `README.md` / `README-CN.md`, `docs/EXPLANATION*.md`, `docs/TESTING*.md` (including `../README-CN.md` and `../README.md` backlinks), all 3 chapter folders (`Tile-Layout-MLIR-Lowering`, `GPU-3D-Rendering-and-Reconstruction`, `NVIDIA-Groq-LPU-Architecture`) with their READMEs and `requirements.txt`, all 5 chapter scripts (4 `.py` + 1 `.sh`), 29 key overview and chapter figures, and both data artifacts (`e3_results.json`, `e5_idle_gpu.csv`) exist and are valid |
| `ChapterScriptAstTests` | 4 | all 4 chapter Python files pass `ast.parse`; `e1_software_rasterizer.py` defines all 5-step transform, `edge_function`, and `rasterize_triangle` functions with `640x480` defaults; `e2_ray_tracer.py` defines `Sphere`, `Triangle`, and `Plane` with `intersect` and `normal_at` plus `trace_ray` and `render`; `e3_compare_results.py` defines `compute_mse` and `compute_ssim` without importing `skimage`; `e4_blender_benchmark.py` retains `WIDTH=1920`, `HEIGHT=1080`, `CYCLES_SAMPLES=256`, `EEVEE_SAMPLES=64` |
| `WorkedFormulaTests` | 6 | `Index = dot(Coord, Stride)` maps `(1, 2)` on a `2x4` matrix to `6` under `Stride=(4,1)` and `5` under `Stride=(1,2)`; `vectorized_5d` `x = 16 // dtype_size` gives `16` (FP8) and `8` (BF16), 128-bit copy equals 16 bytes, and 32 LDS banks serialize 32 conflicting accesses into 32 turns; E1 cube + ground totals 12 vertices and 14 triangles, barycentric weights sum to 1.0, and viewport mapping maps `(0,0)` to `(320,240)`; E1 step timings sum to `1346.81 ms` (`96.3%` rasterization), E2 showcase traces `76,800` primary rays (`60.9 us`/pixel), and E2/E1 ratio is `130x`; ray-sphere hits at `t=1.0` and Moller-Trumbore ray-triangle hits at `t=2.0`; Groq 3 LPX rack math (`256 x 500 MB = 128 GB`, `8 x 150 TB/s = 1.2 PB/s`, Gen 1 `20 x 16 = 320` lanes, `32 + 32 = 64` streams) is internally consistent |
| `EvidenceParityTests` | 5 | decisive numbers for Results 1 to 4 appear verbatim in `docs/EXPLANATION*.md` and the three chapter READMEs; every multi-digit or decimal number in the root `README.md` and `README-CN.md` Results lists traces back to those source files |

## What is not tested offline

- **Live GPU, ROCm, CUDA, and Blender execution.** `tests/test_offline.py` runs no ROCm/CUDA kernels, no MLIR compiler passes, no Blender rendering, and no `nvidia-smi` polling. The E1–E4 rendering measurements in `GPU-3D-Rendering-and-Reconstruction/` come from the original Azure Canada Central `Standard_NV6ads_A10_v5` (A10-24Q vGPU) run committed on 15 June 2026 and were not re-run during folder consolidation.
- **Git LFS data payloads when LFS objects are not pulled.** `GPU-3D-Rendering-and-Reconstruction/data/e3_results.json` (729 bytes) and `e5_idle_gpu.csv` (2,228 bytes) are stored via Git LFS; in a lightweight checkout the offline suite checks valid LFS pointer syntax and expected byte size, while numeric parity checks the full tables recorded in the chapter READMEs.
- **Vendor-published hardware specifications.** `NVIDIA-Groq-LPU-Architecture/` compiles public GTC 2026, NVIDIA, Groq, and 2020 ISCA specifications as of 10 April 2026; no local LPU hardware was benchmarked.
