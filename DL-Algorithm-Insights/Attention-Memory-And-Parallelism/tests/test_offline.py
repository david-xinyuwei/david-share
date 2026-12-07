"""Offline verification suite for DL-Algorithm-Insights/Attention-Memory-And-Parallelism.

Uses Python standard library only (no GPU, no network, no third-party packages).
Verifies:
  1. Chapter folder layout, bilingual READMEs, docs pages, figures, and result artifacts.
  2. Python syntax (ast.parse) and documented configuration constants in chapter scripts.
  3. Deterministic worked formulas from the articles (KV cache size, SHUFFLE 5D addressing,
     MiMo-V2.5-Pro asymmetric 192/128 padding and TP8 FP8 scale blocks, TP/EP teaching model,
     and CSA/HCA compression ratios).
  4. Evidence-number parity between the root README summary and the underlying source docs/chapters.
"""

from __future__ import annotations

import ast
import json
import math
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

CHAPTERS = (
    "KV-Cache-5D-Layout",
    "Long-Context-Efficient-Attention",
    "Gated-DeltaNet-Linear-Attention",
)

CHAPTER_SCRIPTS = (
    "KV-Cache-5D-Layout/scripts/make_figures.py",
    "Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py",
    "Long-Context-Efficient-Attention/scripts/generate_csa_diagrams.py",
    "Gated-DeltaNet-Linear-Attention/scripts/gdn_kernel_benchmark.py",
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
    """Verify root pages, docs pages, chapter folders, scripts, and key figures exist."""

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

    def test_chapter_folders_and_readmes_exist(self) -> None:
        for chapter in CHAPTERS:
            cdir = ROOT / chapter
            self.assertTrue(cdir.is_dir(), f"missing chapter folder {chapter}")
            for fname in ("README.md", "README-CN.md", "requirements.txt"):
                fpath = cdir / fname
                self.assertTrue(fpath.is_file(), f"missing {chapter}/{fname}")
                self.assertGreater(fpath.stat().st_size, 0, f"empty {chapter}/{fname}")

    def test_chapter_scripts_exist(self) -> None:
        for rel in CHAPTER_SCRIPTS:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing script {rel}")
            self.assertGreater(path.stat().st_size, 200, f"unexpectedly small {rel}")

    def test_overview_and_chapter_figures_exist(self) -> None:
        figures = (
            "images/m02_fig1_five_axes.png",
            "images/m02_fig2_mimo_shape.png",
            "images/m02_fig3_paged_5d_flash.png",
            "images/m02_fig4_tp_dp_ep.png",
            "images/m02_fig5_tp8_dp4_ep32.png",
            "images/m02_fig6_token_journey.png",
            "KV-Cache-5D-Layout/images/fig1-four-layers.png",
            "KV-Cache-5D-Layout/images/fig2-nhd-vs-5d.png",
            "KV-Cache-5D-Layout/images/fig3-vector-width.png",
            "KV-Cache-5D-Layout/images/fig4-k-vs-v.png",
            "KV-Cache-5D-Layout/images/fig5-wrong-layout.png",
            "Long-Context-Efficient-Attention/images/benchmark_forward_time.png",
            "Gated-DeltaNet-Linear-Attention/images/transformer-full-pipeline.png",
        )
        for rel in figures:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing figure {rel}")
            self.assertGreater(path.stat().st_size, 0, f"empty figure {rel}")

    def test_benchmark_result_artifacts_present(self) -> None:
        artifacts = (
            "Long-Context-Efficient-Attention/data/csa_benchmark_results.json",
            "Gated-DeltaNet-Linear-Attention/results/benchmark_results.json",
        )
        for rel in artifacts:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing result artifact {rel}")
            raw = path.read_text(encoding="utf-8")
            if raw.startswith("version https://git-lfs.github.com/spec/v1"):
                m = re.search(r"^size\s+(\d+)$", raw, re.MULTILINE)
                self.assertIsNotNone(m, f"invalid LFS pointer in {rel}")
                self.assertGreater(int(m.group(1)), 0)
            else:
                parsed = json.loads(raw)
                self.assertTrue(parsed, f"empty JSON in {rel}")


class ChapterScriptAstTests(unittest.TestCase):
    """Parse all chapter Python scripts with ast.parse and verify documented constants."""

    def test_all_chapter_python_files_parse(self) -> None:
        found = sorted(
            p.relative_to(ROOT).as_posix()
            for chapter in CHAPTERS
            for p in (ROOT / chapter).rglob("*.py")
        )
        self.assertEqual(found, sorted(CHAPTER_SCRIPTS))
        for rel in found:
            tree = ast.parse(_read(rel), filename=rel)
            self.assertIsInstance(tree, ast.Module)

    def test_kv_cache_5d_script_constants(self) -> None:
        tree = ast.parse(_read("KV-Cache-5D-Layout/scripts/make_figures.py"))
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name in (
            "fig1_layers",
            "fig2_nhd_vs_5d",
            "fig3_vector_width",
            "fig4_k_vs_v",
            "fig5_wrong_layout",
        ):
            self.assertIn(name, funcs)
        tdx = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                t = node.targets[0]
                if isinstance(t, ast.Tuple) and [e.id for e in t.elts if isinstance(e, ast.Name)] == ["T", "D", "X"]:
                    tdx = ast.literal_eval(node.value)
        self.assertEqual(tdx, (4, 4, 2))

    def test_csa_benchmark_script_classes_and_defaults(self) -> None:
        tree = ast.parse(_read("Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py"))
        classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
        for cname in ("StandardAttention", "CompressedSparseAttention", "HeavilyCompressedAttention"):
            self.assertIn(cname, classes)

        def init_defaults(cls_node: ast.ClassDef) -> dict[str, object]:
            for item in cls_node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "__init__":
                    args = item.args.args[1:]  # skip self
                    defs = item.args.defaults
                    offset = len(args) - len(defs)
                    return {
                        args[offset + i].arg: ast.literal_eval(defs[i])
                        for i in range(len(defs))
                    }
            return {}

        self.assertEqual(init_defaults(classes["StandardAttention"]), {"dim": 512, "n_heads": 8})
        self.assertEqual(
            init_defaults(classes["CompressedSparseAttention"]),
            {"dim": 512, "n_heads": 8, "compress_ratio": 4, "topk": 64},
        )
        self.assertEqual(
            init_defaults(classes["HeavilyCompressedAttention"]),
            {"dim": 512, "n_heads": 8, "compress_ratio": 64},
        )

    def test_gdn_benchmark_script_constants_and_functions(self) -> None:
        tree = ast.parse(_read("Gated-DeltaNet-Linear-Attention/scripts/gdn_kernel_benchmark.py"))
        consts: dict[str, object] = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    consts[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, SyntaxError):
                    pass
        self.assertEqual(consts["SEQ_LENS"], [1024, 4096, 16384, 32768, 65536, 131072])
        self.assertEqual(consts["NUM_HEADS"], 16)
        self.assertEqual(consts["HEAD_DIM"], 128)
        self.assertEqual(consts["BATCH_SIZE"], 1)
        self.assertEqual(consts["WARMUP_ITERS"], 5)
        self.assertEqual(consts["BENCH_ITERS"], 20)
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue(
            {"benchmark_flash_attention", "benchmark_gdn_chunk", "benchmark_gdn_fused_recurrent"} <= funcs
        )


class WorkedFormulaTests(unittest.TestCase):
    """Recompute deterministic formulas and worked examples cited across the chapters."""

    def test_kv_cache_capacity_example(self) -> None:
        # Source #1 / KV-Cache-5D-Layout: 32 layers, 128K tokens, 8 KV heads, head_dim=128
        layers, tokens, kv_heads, head_dim = 32, 128 * 1024, 8, 128
        bf16_bytes = layers * tokens * 2 * kv_heads * head_dim * 2
        fp8_bytes = layers * tokens * 2 * kv_heads * head_dim * 1
        gib = 1024 ** 3
        self.assertEqual(bf16_bytes / gib, 16.0)
        self.assertEqual(fp8_bytes / gib, 8.0)

    def test_shuffle_5d_vector_width_and_shapes(self) -> None:
        # X = 16 / bytes_per_element
        self.assertEqual(16 // 1, 16)  # FP8
        self.assertEqual(16 // 2, 8)   # BF16 / FP16
        page_size, head_dim, x_fp8 = 64, 192, 16
        k_shape = (head_dim // x_fp8, page_size, x_fp8)
        v_shape = (page_size // x_fp8, head_dim, x_fp8)
        self.assertEqual(k_shape, (12, 64, 16))
        self.assertEqual(v_shape, (4, 192, 16))
        self.assertEqual(math.prod(k_shape), head_dim * page_size)
        self.assertEqual(math.prod(v_shape), head_dim * page_size)

    def test_minimal_5d_address_mapping_and_wrong_read(self) -> None:
        # Minimal example: T=4 tokens, D=4 head_dim, X=2
        t_count, d_size, x = 4, 4, 2
        nhd = [(t, d) for t in range(t_count) for d in range(d_size)]
        five_d = [
            (t, db * x + i)
            for db in range(d_size // x)
            for t in range(t_count)
            for i in range(x)
        ]
        self.assertEqual(len(nhd), 16)
        self.assertEqual(len(five_d), 16)
        self.assertEqual(set(nhd), set(five_d))
        # Reading addresses 0..3 of a 5D buffer as NHD pulls in token 1's d0 and d1
        self.assertEqual(nhd[:4], [(0, 0), (0, 1), (0, 2), (0, 3)])
        self.assertEqual(five_d[:4], [(0, 0), (0, 1), (1, 0), (1, 1)])

    def test_mimo_asymmetric_padding_and_tp8_scale_blocks(self) -> None:
        # Source #13: K=192, V=128 -> padding V to 192
        k_dim, v_dim = 192, 128
        self.assertAlmostEqual((k_dim - v_dim) / k_dim * 100.0, 33.33, places=2)
        self.assertEqual(k_dim + k_dim, 384)
        self.assertEqual(k_dim + v_dim, 320)
        self.assertAlmostEqual((384 - 320) / 384 * 100.0, 16.67, places=2)

        # Source #14: MiMo-V2.5-Pro TP8/DP4/EP32
        q_heads, kv_heads, tp, ep, experts = 128, 8, 8, 32, 384
        self.assertEqual(q_heads // tp, 16)
        self.assertEqual(kv_heads // tp, 1)
        fused_qkv_rows = (q_heads // tp) * k_dim + (kv_heads // tp) * k_dim + (kv_heads // tp) * v_dim
        self.assertEqual(fused_qkv_rows, 3392)
        block = 128
        tp8_scale_rows = tp * math.ceil(fused_qkv_rows / block)
        flattened_scale_rows = math.ceil((fused_qkv_rows * tp) / block)
        self.assertEqual(tp8_scale_rows, 216)
        self.assertEqual(flattened_scale_rows, 212)
        self.assertEqual(experts // ep, 12)

    def test_tp_ep_teaching_model_and_ring_allreduce(self) -> None:
        # Source #5: per-rank ring AllReduce send volume 2A * (P-1)/P
        expected = {2: 1.0, 4: 1.5, 8: 1.75, 16: 1.875}
        for ranks, coeff in expected.items():
            self.assertAlmostEqual(2.0 * (ranks - 1) / ranks, coeff, places=6)
        # Teaching model EP / TP = k / 2 crosses over at k = 2
        self.assertEqual(2 / 2, 1.0)
        self.assertEqual(8 / 2, 4.0)

    def test_csa_hca_compression_and_kv_bytes_formula(self) -> None:
        # 1M token compressed entries
        n_1m = 1_000_000
        self.assertEqual(n_1m // 4, 250_000)
        self.assertEqual(n_1m // 64, 15_625)

        # Standalone benchmark KV cache formula at seq_len=128K, dim=512, heads=8, BF16
        seq_len, n_heads, head_dim = 131_072, 8, 64
        mha_bytes = 2 * n_heads * seq_len * head_dim * 2
        csa_bytes = (seq_len // 4) * head_dim * 2
        hca_bytes = (seq_len // 64) * head_dim * 2
        self.assertEqual(mha_bytes // csa_bytes, 64)
        self.assertEqual(mha_bytes // hca_bytes, 1024)
        self.assertAlmostEqual(mha_bytes / 1e6, 268.44, places=2)
        self.assertAlmostEqual(csa_bytes / 1e6, 4.19, places=2)
        self.assertAlmostEqual(hca_bytes / 1e6, 0.26, places=2)


class EvidenceParityTests(unittest.TestCase):
    """Verify key numbers in the root README appear verbatim in their source docs/chapters."""

    def test_result_1_numbers_in_explanation_docs(self) -> None:
        en = _read("docs/EXPLANATION.md")
        cn = _read("docs/EXPLANATION_CN.md")
        for token in ("16 GiB", "8 GiB", "192", "128", "16.67%", "33.33%", "3392", "216", "212", "384", "1.75"):
            self.assertIn(token, en, f"{token} missing in docs/EXPLANATION.md")
            self.assertIn(token, cn, f"{token} missing in docs/EXPLANATION_CN.md")

    def test_result_2_numbers_in_kv_5d_chapter(self) -> None:
        en = _read("KV-Cache-5D-Layout/README.md")
        cn = _read("KV-Cache-5D-Layout/README-CN.md")
        for token in ("878fff156", "16 GiB", "8 GiB", "[B, H, 12, 64, 16]", "[B, H, 4, 192, 16]", "t1d0"):
            self.assertIn(token, en, f"{token} missing in KV-Cache-5D-Layout/README.md")
            self.assertIn(token, cn, f"{token} missing in KV-Cache-5D-Layout/README-CN.md")

    def test_result_3_numbers_in_csa_hca_chapter(self) -> None:
        en = _read("Long-Context-Efficient-Attention/README.md")
        cn = _read("Long-Context-Efficient-Attention/README-CN.md")
        for token in ("73.4", "0.93", "2.67", "78.9", "27.5", "4.19", "0.26", "250,000", "15,625", "93%", "90%"):
            self.assertIn(token, en, f"{token} missing in Long-Context-Efficient-Attention/README.md")
            self.assertIn(token, cn, f"{token} missing in Long-Context-Efficient-Attention/README-CN.md")

    def test_result_4_numbers_in_gdn_chapter(self) -> None:
        en = _read("Gated-DeltaNet-Linear-Attention/README.md")
        cn = _read("Gated-DeltaNet-Linear-Attention/README-CN.md")
        for token in ("0.078", "0.306", "7.133", "3.357", "35.656", "6.786", "15.571", "5.3", "514.0", "2,115.0", "65,536"):
            self.assertIn(token, en, f"{token} missing in Gated-DeltaNet-Linear-Attention/README.md")
            self.assertIn(token, cn, f"{token} missing in Gated-DeltaNet-Linear-Attention/README-CN.md")

    def test_root_readme_results_numbers_backed_by_sources(self) -> None:
        root_en = _read("README.md")
        items = _first_numbered_list_in_section(root_en, "Results")
        self.assertEqual(len(items), 4, f"expected 4 numbered results, got {len(items)}")
        source_corpus = "\n".join(
            _read(p)
            for p in (
                "docs/EXPLANATION.md",
                "KV-Cache-5D-Layout/README.md",
                "Long-Context-Efficient-Attention/README.md",
                "Gated-DeltaNet-Linear-Attention/README.md",
            )
        )
        source_nums = _extract_numbers(source_corpus)
        for idx, item in enumerate(items, 1):
            missing = sorted(_extract_numbers(item) - source_nums)
            self.assertEqual(missing, [], f"Result {idx} has numbers absent from sources: {missing}")


if __name__ == "__main__":
    unittest.main()
