"""Offline verification suite for DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain.

Uses Python standard library only (no GPU, no network, no third-party packages).
Verifies:
  1. Root pages, docs pages, chapter folders, scripts, figures, and data/LFS artifacts exist.
  2. All chapter Python scripts pass ast.parse and preserve their documented functions/constants.
  3. Deterministic worked formulas from the articles (layout dot product, 5D vector width,
     E1 geometry/edge function/viewport math, E1/E2 timing ratios, E2 ray-sphere & ray-triangle
     intersection math, and Groq 3 LPX rack arithmetic).
  4. Evidence-number parity between root README Results and the source docs/chapters.
"""

from __future__ import annotations

import ast
import csv
import json
import math
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

CHAPTERS = (
    "Tile-Layout-MLIR-Lowering",
    "GPU-3D-Rendering-and-Reconstruction",
    "NVIDIA-Groq-LPU-Architecture",
)

CHAPTER_PY_SCRIPTS = (
    "GPU-3D-Rendering-and-Reconstruction/scripts/e1_software_rasterizer.py",
    "GPU-3D-Rendering-and-Reconstruction/scripts/e2_ray_tracer.py",
    "GPU-3D-Rendering-and-Reconstruction/scripts/e3_compare_results.py",
    "GPU-3D-Rendering-and-Reconstruction/scripts/e4_blender_benchmark.py",
)

CHAPTER_SH_SCRIPTS = (
    "GPU-3D-Rendering-and-Reconstruction/scripts/e5_gpu_core_monitor.sh",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _extract_numbers(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
        if not re.fullmatch(r"[1-9]", n)
    }


def _first_numbered_list_in_section(text: str, heading: str) -> list[str]:
    lines = text.splitlines()
    in_sec = False
    items: list[str] = []
    started = False
    for line in lines:
        if re.match(r"^##\s+", line):
            if in_sec:
                break
            if line.strip() == f"## {heading}":
                in_sec = True
            continue
        if not in_sec:
            continue
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


class ChapterStructureTests(unittest.TestCase):
    """Verify root pages, docs pages, chapter folders, scripts, figures, and data artifacts."""

    def test_root_readmes_and_docs_exist(self) -> None:
        required = (
            "README.md",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        )
        for rel in required:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing {rel}")
            self.assertGreater(path.stat().st_size, 100, f"unexpectedly small {rel}")

        for cn_doc in ("docs/EXPLANATION_CN.md", "docs/TESTING_CN.md"):
            text = _read(cn_doc)
            self.assertIn("](../README-CN.md)", text, f"{cn_doc} missing ../README-CN.md backlink")
            self.assertIn("](../README.md)", text, f"{cn_doc} missing ../README.md backlink")

    def test_chapter_folders_and_readmes_exist(self) -> None:
        for chapter in CHAPTERS:
            cdir = ROOT / chapter
            self.assertTrue(cdir.is_dir(), f"missing chapter folder {chapter}")
            for fname in ("README.md", "README-CN.md"):
                fpath = cdir / fname
                self.assertTrue(fpath.is_file(), f"missing {chapter}/{fname}")
                self.assertGreater(fpath.stat().st_size, 0, f"empty {chapter}/{fname}")

        req_text = _read("GPU-3D-Rendering-and-Reconstruction/requirements.txt")
        for pkg in ("Pillow", "bpy", "numpy"):
            self.assertIn(pkg, req_text)

    def test_chapter_scripts_exist(self) -> None:
        for rel in CHAPTER_PY_SCRIPTS + CHAPTER_SH_SCRIPTS:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing script {rel}")
            self.assertGreater(path.stat().st_size, 200, f"unexpectedly small {rel}")

    def test_overview_and_chapter_figures_exist(self) -> None:
        figures = [
            "images/m01_fig1_two_chains.png",
            "images/m01_fig2_stack_map.png",
            "images/m01_fig3_layout_ownership.png",
            "images/m01_fig4_memory_path.png",
            "images/m01_fig5_programming_models.png",
            "images/m01_fig6_debug_map.png",
            "GPU-3D-Rendering-and-Reconstruction/images/gpu_evolution_loop.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e1_final_render.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e1_zbuffer.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e2_showcase_render.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e2_match_e1_render.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e3_comparison.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e3_diff_heatmap.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e4_eevee_640.png",
            "GPU-3D-Rendering-and-Reconstruction/images/e4_cycles_640.png",
        ]
        for idx, name in enumerate(
            (
                "15_fig1_full_chain.png",
                "15_fig2_four_decisions.png",
                "15_fig3_layout_layers.png",
                "15_fig4_mlir_dialects.png",
                "15_fig5_llvm_boundary.png",
                "15_fig6_dual_backend.png",
                "15_fig7_responsibility.png",
                "15_fig8_evidence_chain.png",
                "15_fig9_execution_memory.png",
                "15_fig10_ir_anatomy.png",
                "15_fig11_bufferization.png",
                "15_fig12_frontend_time.png",
                "15_fig13_atoms.png",
                "15_fig14_lifecycle.png",
            ),
            1,
        ):
            figures.append(f"Tile-Layout-MLIR-Lowering/images/{name}")

        for rel in figures:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing figure {rel}")
            self.assertGreater(path.stat().st_size, 0, f"empty figure {rel}")

    def test_data_artifacts_present_or_valid_lfs(self) -> None:
        json_rel = "GPU-3D-Rendering-and-Reconstruction/data/e3_results.json"
        csv_rel = "GPU-3D-Rendering-and-Reconstruction/data/e5_idle_gpu.csv"

        for rel, expected_lfs_size in ((json_rel, 729), (csv_rel, 2228)):
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing data artifact {rel}")
            raw = path.read_text(encoding="utf-8")
            if raw.startswith("version https://git-lfs.github.com/spec/v1"):
                m = re.search(r"^size\s+(\d+)$", raw, re.MULTILINE)
                self.assertIsNotNone(m, f"invalid LFS pointer in {rel}")
                self.assertEqual(int(m.group(1)), expected_lfs_size)
            elif rel.endswith(".json"):
                parsed = json.loads(raw)
                self.assertIn("metrics", parsed)
            else:
                rows = list(csv.DictReader(raw.splitlines()))
                self.assertGreater(len(rows), 0)


class ChapterScriptAstTests(unittest.TestCase):
    """Parse all chapter Python scripts with ast.parse and verify documented structure."""

    def test_all_chapter_python_files_parse(self) -> None:
        found = sorted(
            p.relative_to(ROOT).as_posix()
            for chapter in CHAPTERS
            for p in (ROOT / chapter).rglob("*.py")
        )
        self.assertEqual(found, sorted(CHAPTER_PY_SCRIPTS))
        for rel in found:
            tree = ast.parse(_read(rel), filename=rel)
            self.assertIsInstance(tree, ast.Module)

    def test_e1_rasterizer_ast_structure(self) -> None:
        source = _read("GPU-3D-Rendering-and-Reconstruction/scripts/e1_software_rasterizer.py")
        tree = ast.parse(source)
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        expected = {
            "normalize",
            "translation_matrix",
            "rotation_y_matrix",
            "rotation_x_matrix",
            "scale_matrix",
            "look_at_matrix",
            "perspective_matrix",
            "create_cube",
            "create_ground",
            "apply_transform",
            "perspective_divide",
            "viewport_transform",
            "edge_function",
            "rasterize_triangle",
            "main",
        }
        self.assertTrue(expected.issubset(funcs), f"missing functions: {expected - funcs}")
        self.assertIn('default=640', source)
        self.assertIn('default=480', source)

    def test_e2_ray_tracer_ast_structure(self) -> None:
        tree = ast.parse(_read("GPU-3D-Rendering-and-Reconstruction/scripts/e2_ray_tracer.py"))
        classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
        for cname in ("Sphere", "Triangle", "Plane"):
            self.assertIn(cname, classes)
            methods = {m.name for m in classes[cname].body if isinstance(m, ast.FunctionDef)}
            self.assertIn("intersect", methods)
            self.assertIn("normal_at", methods)
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        for fname in ("create_scene_matching_e1", "create_scene_showcase", "trace_ray", "render", "main"):
            self.assertIn(fname, funcs)

    def test_e3_e4_scripts_ast_and_constants(self) -> None:
        e3_tree = ast.parse(_read("GPU-3D-Rendering-and-Reconstruction/scripts/e3_compare_results.py"))
        e3_funcs = {n.name for n in e3_tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"compute_mse", "compute_ssim", "generate_diff_heatmap", "main"}.issubset(e3_funcs))
        e3_imports = set()
        for node in ast.walk(e3_tree):
            if isinstance(node, ast.Import):
                e3_imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                e3_imports.add(node.module)
        self.assertNotIn("skimage", e3_imports)

        e4_tree = ast.parse(_read("GPU-3D-Rendering-and-Reconstruction/scripts/e4_blender_benchmark.py"))
        constants = {}
        for node in e4_tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    constants[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
        self.assertEqual(constants.get("WIDTH"), 1920)
        self.assertEqual(constants.get("HEIGHT"), 1080)
        self.assertEqual(constants.get("CYCLES_SAMPLES"), 256)
        self.assertEqual(constants.get("EEVEE_SAMPLES"), 64)


class WorkedFormulaTests(unittest.TestCase):
    """Recompute deterministic formulas from the four chapters with stdlib only."""

    def test_layout_dot_product_2x4(self) -> None:
        def index_of(coord: tuple[int, int], stride: tuple[int, int]) -> int:
            return sum(c * s for c, s in zip(coord, stride))

        row_major = (4, 1)
        col_major = (1, 2)
        self.assertEqual(index_of((1, 2), row_major), 6)
        self.assertEqual(index_of((1, 2), col_major), 5)

        coords = [(r, c) for r in range(2) for c in range(4)]
        self.assertEqual(sorted(index_of(pt, row_major) for pt in coords), list(range(8)))
        self.assertEqual(sorted(index_of(pt, col_major) for pt in coords), list(range(8)))

    def test_vectorized_5d_width_and_lds_banks(self) -> None:
        self.assertEqual(16 // 1, 16)  # FP8
        self.assertEqual(16 // 2, 8)   # BF16 / FP16
        self.assertEqual(128 // 8, 16)  # 128-bit vectorized copy = 16 bytes
        # 32 shared-memory/LDS banks -> worst-case conflict serializes 32 threads into 32 turns
        banks = 32
        self.assertEqual(len({(t * banks) % banks for t in range(banks)}), 1)
        self.assertEqual(len({t % banks for t in range(banks)}), banks)

    def test_e1_geometry_counts_and_edge_function(self) -> None:
        cube_vertices, cube_triangles = 8, 12
        ground_vertices, ground_triangles = 4, 2
        self.assertEqual(cube_vertices + ground_vertices, 12)
        self.assertEqual(cube_triangles + ground_triangles, 14)

        def edge_function(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
            return (c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])

        v0, v1, v2 = (0.0, 0.0), (10.0, 0.0), (0.0, 10.0)
        area = edge_function(v0, v1, v2)
        self.assertNotEqual(area, 0.0)
        inside = (2.0, 2.0)
        w0 = edge_function(v1, v2, inside) / area
        w1 = edge_function(v2, v0, inside) / area
        w2 = edge_function(v0, v1, inside) / area
        self.assertAlmostEqual(w0 + w1 + w2, 1.0, places=9)
        self.assertTrue(w0 > 0 and w1 > 0 and w2 > 0)

        # Viewport mapping for 640x480: NDC (0,0) -> (320,240), NDC (-1,1) -> (0,0)
        def ndc_to_screen(x: float, y: float, w: int = 640, h: int = 480) -> tuple[float, float]:
            return ((x + 1.0) * 0.5 * w, (1.0 - y) * 0.5 * h)

        self.assertEqual(ndc_to_screen(0.0, 0.0), (320.0, 240.0))
        self.assertEqual(ndc_to_screen(-1.0, 1.0), (0.0, 0.0))

    def test_e1_e2_timing_ratios_and_pixel_counts(self) -> None:
        steps_ms = (37.61, 0.16, 12.55, 0.03, 1296.47)
        total_reported = 1346.81
        self.assertAlmostEqual(sum(steps_ms), total_reported, delta=0.02)
        self.assertAlmostEqual(1296.47 / total_reported * 100.0, 96.3, delta=0.1)

        primary_rays = 320 * 240
        self.assertEqual(primary_rays, 76800)
        self.assertAlmostEqual(4.68 / primary_rays * 1e6, 60.9, delta=0.1)
        self.assertAlmostEqual(169.0 / 1.3, 130.0, places=6)

    def test_ray_sphere_and_moller_trumbore_math(self) -> None:
        def dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
            return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

        def sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
            return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

        def cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
            return (
                a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0],
            )

        # Ray-sphere: origin (0,0,0), dir (0,0,-1), mirror sphere at (0,0,-1.5), r=0.5 -> hit at t=1.0
        origin = (0.0, 0.0, 0.0)
        ray_dir = (0.0, 0.0, -1.0)
        center = (0.0, 0.0, -1.5)
        radius = 0.5
        v = sub(origin, center)
        a = dot(ray_dir, ray_dir)
        b = 2.0 * dot(v, ray_dir)
        c = dot(v, v) - radius * radius
        disc = b * b - 4.0 * a * c
        self.assertGreater(disc, 0.0)
        t_hit = (-b - math.sqrt(disc)) / (2.0 * a)
        self.assertAlmostEqual(t_hit, 1.0, places=9)

        # Moller-Trumbore: triangle on z=-2 containing (0,0,-2) -> hit at t=2.0
        v0, v1, v2 = (-1.0, -1.0, -2.0), (1.0, -1.0, -2.0), (0.0, 1.0, -2.0)
        e1 = sub(v1, v0)
        e2 = sub(v2, v0)
        h = cross(ray_dir, e2)
        det = dot(e1, h)
        self.assertGreater(abs(det), 1e-8)
        inv_det = 1.0 / det
        s = sub(origin, v0)
        u = inv_det * dot(s, h)
        q = cross(s, e1)
        v_bary = inv_det * dot(ray_dir, q)
        t_tri = inv_det * dot(e2, q)
        self.assertTrue(0.0 <= u <= 1.0 and 0.0 <= v_bary <= 1.0 and u + v_bary <= 1.0)
        self.assertAlmostEqual(t_tri, 2.0, places=9)

    def test_groq_lpx_rack_arithmetic(self) -> None:
        # Single chip: 500 MB SRAM, 150 TB/s SRAM BW; LPX rack: 256 LPUs, 128 GB SRAM; tray: 8 LPUs, 1.2 PB/s
        lpus_per_rack = 256
        sram_mb_per_chip = 500
        self.assertEqual(lpus_per_rack * sram_mb_per_chip, 128000)  # 128 GB decimal
        self.assertAlmostEqual(8 * 150 / 1000.0, 1.2, places=9)     # 1.2 PB/s per 8-LPU compute tray
        # Gen 1 TSP (2020 ISCA): 20 tiles x 16 lanes = 320 parallel lanes; 32 east + 32 west = 64 streams
        self.assertEqual(20 * 16, 320)
        self.assertEqual(32 + 32, 64)


class EvidenceParityTests(unittest.TestCase):
    """Confirm decisive numbers in root README Results appear verbatim in source docs/chapters."""

    def test_result_1_numbers_in_explanation_docs(self) -> None:
        en = _read("docs/EXPLANATION.md")
        cn = _read("docs/EXPLANATION_CN.md")
        for token in ("32", "128", "16", "878fff156", "0.3.0", "1979", "2014"):
            self.assertIn(token, en, f"{token} missing in docs/EXPLANATION.md")
            self.assertIn(token, cn, f"{token} missing in docs/EXPLANATION_CN.md")

    def test_result_2_numbers_in_mlir_chapter(self) -> None:
        cn = _read("Tile-Layout-MLIR-Lowering/README-CN.md")
        for token in ("0.3.2", "128", "64", "32", "14", "16", "2026"):
            self.assertIn(token, cn, f"{token} missing in Tile-Layout-MLIR-Lowering/README-CN.md")

    def test_result_3_numbers_in_3d_rendering_chapter(self) -> None:
        en = _read("GPU-3D-Rendering-and-Reconstruction/README.md")
        cn = _read("GPU-3D-Rendering-and-Reconstruction/README-CN.md")
        for token in (
            "640",
            "480",
            "12",
            "14",
            "1346.81",
            "1296.47",
            "96.3%",
            "320",
            "240",
            "76,800",
            "4.68",
            "60.9",
            "169",
            "130x",
            "3577.58",
            "-0.07",
            "38.2%",
            "2.37",
            "7.24",
            "3.0.1",
        ):
            self.assertIn(token, en, f"{token} missing in 3D rendering EN README")
            self.assertIn(token, cn, f"{token} missing in 3D rendering CN README")

    def test_result_4_numbers_in_groq_chapter(self) -> None:
        en = _read("NVIDIA-Groq-LPU-Architecture/README.md")
        cn = _read("NVIDIA-Groq-LPU-Architecture/README-CN.md")
        for token in ("500", "150", "1.2", "98B", "256", "128", "315", "640", "40", "288", "35", "1000+", "100"):
            self.assertIn(token, en, f"{token} missing in Groq LPU EN README")
            self.assertIn(token, cn, f"{token} missing in Groq LPU CN README")

    def test_root_readme_results_numbers_trace_to_sources(self) -> None:
        per_result_sources = (
            ("docs/EXPLANATION.md", "docs/EXPLANATION_CN.md"),
            ("Tile-Layout-MLIR-Lowering/README.md", "Tile-Layout-MLIR-Lowering/README-CN.md"),
            (
                "GPU-3D-Rendering-and-Reconstruction/README.md",
                "GPU-3D-Rendering-and-Reconstruction/README-CN.md",
            ),
            (
                "NVIDIA-Groq-LPU-Architecture/README.md",
                "NVIDIA-Groq-LPU-Architecture/README-CN.md",
            ),
            (
                "H100-PyTorch-Operator-to-Kernel/README.md",
                "H100-PyTorch-Operator-to-Kernel/README-CN.md",
            ),
            (
                "MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README.md",
                "MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md",
            ),
            (
                "MI300X-GEMM-Kernel-Selection-by-Shape/README.md",
                "MI300X-GEMM-Kernel-Selection-by-Shape/README-CN.md",
            ),
            (
                "MI300X-Max-Achievable-FLOPS/README.md",
                "MI300X-Max-Achievable-FLOPS/README-CN.md",
            ),
        )
        per_result_nums = [
            _extract_numbers("\n".join(_read(rel) for rel in paths))
            for paths in per_result_sources
        ]
        for page, heading in (("README.md", "Results"), ("README-CN.md", "实现效果")):
            items = _first_numbered_list_in_section(_read(page), heading)
            self.assertEqual(len(items), 8, f"{page} must list 8 numbered results")
            for idx, (item, allowed) in enumerate(zip(items, per_result_nums), 1):
                missing = sorted(_extract_numbers(item) - allowed)
                self.assertEqual(
                    missing,
                    [],
                    f"{page} result {idx} has numbers absent from its own source chapter: {missing}",
                )


if __name__ == "__main__":
    unittest.main()
