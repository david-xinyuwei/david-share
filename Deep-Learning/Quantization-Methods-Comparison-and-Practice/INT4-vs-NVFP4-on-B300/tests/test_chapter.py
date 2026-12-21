"""Offline checks of the chapter: standard library only, no GPU, no network.

  python -m unittest discover -s tests -v
"""
import ast
import hashlib
import importlib.util
import json
import pathlib
import re
import unittest
import urllib.parse

CH = pathlib.Path(__file__).resolve().parent.parent
RUNS = CH / "runs"
RUN = RUNS / "2026-12-20_cpu"
README = (CH / "README.md").read_text(encoding="utf-8")
README_CN = (CH / "README_CN.md").read_text(encoding="utf-8")
SUMMARY = json.loads((RUNS / "summary.json").read_text(encoding="utf-8"))
SOURCES = json.loads((RUNS / "sources.json").read_text(encoding="utf-8"))["sources"]


def load_make_summary():
    spec = importlib.util.spec_from_file_location("make_summary", RUNS / "make_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RunFiles(unittest.TestCase):
    def test_published_files_match_their_hashes(self):
        lines = (RUN / "published_files.sha256").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 31)
        for line in lines:
            digest, rel = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((RUN / rel).read_bytes()).hexdigest(), digest, rel)

    def test_programs_parse(self):
        for p in sorted(RUN.glob("*.py")):
            ast.parse(p.read_text(encoding="utf-8"), filename=p.name)

    def test_every_log_ends_with_exit_0(self):
        for p in sorted((RUN / "out").glob("*.log")):
            self.assertTrue(p.read_text(encoding="utf-8").rstrip().endswith("exit=0"), p.name)

    def test_summary_is_what_the_logs_give(self):
        built = json.dumps(load_make_summary().build(), ensure_ascii=False, indent=1) + "\n"
        self.assertEqual(built, (RUNS / "summary.json").read_text(encoding="utf-8"))


class Findings(unittest.TestCase):
    def test_no_int4_kind_on_b200_or_b300(self):
        rows = {(r["kind"], r["chip"]): r for r in SUMMARY["tcgen05"]["fp4_kinds"]}
        for chip in ("B200", "B300"):
            self.assertFalse(rows[("kind::i4", chip)]["compiles"])
            self.assertEqual(rows[("kind::i4", chip)]["error"], "Unknown modifier '.kind::i4'")
            self.assertTrue(rows[("kind::mxf4", chip)]["compiles"])
            self.assertTrue(rows[("kind::mxf4nvf4", chip)]["compiles"])
        self.assertEqual(rows[("kind::mxf4nvf4", "B300")]["sass"], {"UTCOMMA.BLOCK16": 2})
        old = SUMMARY["mma_sync"]["INT4"]
        self.assertEqual(old["A100"], {"compiles": True, "sass": "IMMA.16864.S4.S4", "count": 1})
        for chip in ("H100", "B200", "GB300"):
            self.assertEqual(old[chip], {"compiles": True, "sass": "IMMA.16832.S8.S8", "count": 2}, chip)
        i8 = {(r["kind"], r["chip"]): r["compiles"] for r in SUMMARY["tcgen05"]["i8_kinds"]}
        self.assertEqual(i8, {("kind::f8f6f4", "B200"): True, ("kind::f8f6f4", "GB300"): True,
                              ("kind::i8", "B200"): True, ("kind::i8", "GB300"): False})

    def test_w4a16_multiplies_bf16_on_gb300(self):
        k = SUMMARY["isa"]["kernels"]
        self.assertEqual(k["W4A16(INT4)"]["GB300"]["mma"], {"UTCHMMA": 16})
        self.assertEqual(k["BF16"]["GB300"]["mma"], {"UTCHMMA": 16})
        self.assertEqual(k["MXFP4"]["GB300"]["mma"], {"UTCOMMA": 2})
        self.assertEqual(k["FP8(E4M3)"]["GB300"]["mma"], {"UTCQMMA": 8})
        self.assertIn("kind::f16", next(iter(k["W4A16(INT4)"]["GB300"]["ptx"])))
        self.assertEqual(SUMMARY["isa"]["gb300_w4a16_minus_bf16"], {"LOP3": 1340 - 581, "PRMT": 1154 - 448})

    def test_machine_code_files_hold_the_counted_instructions(self):
        # count whole instruction names the way probe_isa.py does: an opcode with all its suffixes is one name
        for case, mma in (("BF16", "UTCHMMA"), ("FP8(E4M3)", "UTCQMMA"), ("W4A16(INT4)", "UTCHMMA"), ("MXFP4", "UTCOMMA")):
            text = (RUN / "out" / "isa" / f"GB300_{case}.txt").read_text(encoding="utf-8")
            names = re.findall(r"\b(?:UTC\w*MMA|LOP3|PRMT)[\w.]*", text)
            row = SUMMARY["isa"]["kernels"][case]["GB300"]
            self.assertEqual(names.count(mma), row["mma"][mma], case)
            self.assertEqual(names.count("LOP3.LUT"), row["convert"]["LOP3.LUT"], f"{case} LOP3")
            self.assertEqual(names.count("PRMT"), row["convert"]["PRMT"], f"{case} PRMT")

    def test_fp8_scale_after_the_multiply(self):
        f = SUMMARY["fp8_example"]
        t = f["per_tensor"]
        self.assertEqual(t["y_scale_after"], t["y_dequantize_first"])
        self.assertAlmostEqual(t["fp8_products_sum"] * t["sx"] * t["sw"], t["y_scale_after"], delta=2e-4)
        g = f["per_16"]
        self.assertEqual(g["y_scale_after"], g["y_dequantize_first"])
        approx = t["sx"] * (g["fp8_products_sums"][0] * g["sw_group1"] + g["fp8_products_sums"][1] * g["sw_group2"])
        self.assertAlmostEqual(approx, g["y_scale_after"], delta=1e-3)  # sw of group 2 is printed with 6 decimals
        self.assertEqual(SUMMARY["int8_vs_fp8"]["fp8_segments"]["256-448"], {"values": 7, "step": 32.0})

    def test_checkpoint_bytes_add_up(self):
        mp = SUMMARY["model_parts"]
        for repo, total, bits in (("Qwen/Qwen3-8B-AWQ", 6.10, 4.156), ("RedHatAI/Qwen3-8B-quantized.w4a16", 6.10, 4.156),
                                  ("nvidia/Qwen3-8B-NVFP4", 6.40, 4.5), ("RedHatAI/Qwen3-8B-NVFP4", 6.40, 4.5)):
            m = mp[repo]
            self.assertAlmostEqual(sum(m["parts_gb"].values()), total, delta=0.006, msg=repo)
            self.assertEqual(m["bits_per_weight"], bits)
            self.assertEqual(m["linear_weights_billion"], 6.946)
        p = SUMMARY["projection"]
        self.assertEqual(p["decode_bytes_per_token_gb"], {"int4": 4.854, "nvfp4": 5.152})

    def test_spec_arithmetic(self):
        s = SUMMARY["spec"]
        b300 = s["b300_per_gpu_with_sparsity_unless_dense"]
        self.assertEqual((b300["fp4_sparse"], b300["fp8_fp6"], b300["bf16"], b300["fp4_dense"]), (18.0, 9.0, 4.5, 13.5))
        gb300 = s["gb300_per_gpu_with_sparsity_unless_dense"]
        self.assertEqual((gb300["fp4_sparse"], gb300["fp8_fp6"], gb300["bf16"], gb300["fp4_dense"]), (20.0, 10.0, 5.0, 15.0))
        self.assertEqual((s["b300_fp8_over_int8"], s["gb300_fp8_over_int8"], s["b200_fp8_over_int8"]), (24.0, 30.0, 1.0))
        self.assertEqual((s["b300_fp4_over_bf16"], s["gb300_fp4_over_bf16"]), (4.0, 4.0))

    def test_layout_bits_round_to_the_logged_bits(self):
        r = SUMMARY["real_weights_4bit"]
        for k, v in r["bits_per_weight_from_layout"].items():
            self.assertAlmostEqual(v, r["bits_per_weight"][k], delta=0.006, msg=k)


class Pages(unittest.TestCase):
    def test_quotes_are_on_the_pages_as_recorded(self):
        for q in ("Marlin always runs with 16-bit activations.",
                  "On GPUs without a supported native FP4 GEMM kernel, vLLM falls back to weight-only (W4A16) execution via Marlin and logs a warning",
                  "Turing/Ampere GPUs are supported for W8A16 (weight-only FP8) utilizing Marlin kernels.",
                  "INT4 AWQ and GPTQ with FP8 activations require SM >= 89.",
                  "All Tensor Core specifications are with sparsity unless otherwise noted.",
                  "Specification in Sparse. Dense is ½ sparse spec shown.",
                  "By reducing the group size from 32 elements to 16 values per block, NVFP4 enables finer-grained scaling than MXFP4."):
            self.assertIn(q, README, q)
            self.assertTrue(any(q in s for src in SOURCES for s in src["quotes"]), q)

    def test_key_numbers_in_both_languages(self):
        for n in ("6.10", "6.40", "4.156", "4.5", "1,340", "1,154", "581", "448", "249", "176", "759", "706", "UTCOMMA.BLOCK16",
                  "kind::i4", "1.47", "1.26", "1.04", "1.22", "0.8524", "0.4133", "3.8848", "3.9155", "3.8747", "67,600", "4.854",
                  "5.152", "6.1%", "99.5%", "81.82%", "13.5", "1/24", "1/30"):
            self.assertIn(n, README, f"README.md misses {n}")
            self.assertIn(n, README_CN, f"README_CN.md misses {n}")

    def test_relative_links_resolve_and_figures_match_their_ledger(self):
        ledger = json.loads((CH / "images" / "SOURCES.json").read_text(encoding="utf-8"))["files"]
        for name, meta in ledger.items():
            self.assertEqual(hashlib.sha256((CH / "images" / name).read_bytes()).hexdigest(), meta["sha256"], name)
            self.assertIn(f"images/{name}", README, name)
            self.assertIn(f"images/{name}", README_CN, name)
        for name, text in (("README.md", README), ("README_CN.md", README_CN)):
            body = re.sub(r"```.*?```", "", text, flags=re.S)
            for m in re.finditer(r"\]\(([^)\s]+)\)|<img\s[^>]*?src=\"([^\"]+)\"", body):
                target = m.group(1) or m.group(2)
                if re.match(r"^[a-z]+:|^#", target):
                    continue
                path = urllib.parse.unquote(target.split("#", 1)[0])
                self.assertTrue((CH / path).exists(), f"{name}: {target}")


if __name__ == "__main__":
    unittest.main()
