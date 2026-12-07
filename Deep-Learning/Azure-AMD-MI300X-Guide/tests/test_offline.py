"""Offline verification suite for Deep-Learning/Azure-AMD-MI300X-Guide.

Runs with the Python standard library only (no GPU, no Azure login, no network).
Verifies topic-hub structure, chapter presence, evidence parity for every
decisive number in the hub Results list, preserved guide commands, and local links.
"""

from __future__ import annotations

import csv
import json
import pathlib
import re
import statistics
import unittest
import urllib.parse


PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent.parent

HUB_EN = PROJECT_ROOT / "readme.md"
HUB_CN = PROJECT_ROOT / "README-CN.md"
GUIDE_EN = PROJECT_ROOT / "docs" / "GUIDE.md"
GUIDE_CN = PROJECT_ROOT / "docs" / "GUIDE_CN.md"
TESTING_EN = PROJECT_ROOT / "docs" / "TESTING.md"
TESTING_CN = PROJECT_ROOT / "docs" / "TESTING_CN.md"

CH1_DIR = PROJECT_ROOT / "MI300X-vs-H200-Inference-Benchmark"
CH2_DIR = PROJECT_ROOT / "LLM-Inference-Optimization-on-Azure-GPU-VMs"
CH3_DIR = PROJECT_ROOT / "MI300X-ROCm-Host-Driver-AllReduce-Regression"
RELATED_MOE_DIR = PROJECT_ROOT.parent / "Large-MoE-Precision-and-Deployment-Guide"

FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
LINK_RE = re.compile(
    r"!?\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|<img\s[^>]*?src=\"([^\"]+)\"[^>]*>",
    re.IGNORECASE,
)


def read_text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def prose_lines(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    fence: str | None = None
    for idx, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * 3
            continue
        if fence is not None:
            if line.strip().startswith(fence) and line.strip().strip(fence[0]) == "":
                fence = None
            continue
        out.append((idx, line))
    return out


def section_lines(text: str, heading: str) -> list[str]:
    lines = [line for _, line in prose_lines(text)]
    start = None
    for i, line in enumerate(lines):
        if line.strip() == f"## {heading}":
            start = i + 1
            break
    if start is None:
        return []
    out: list[str] = []
    for line in lines[start:]:
        if line.startswith("## ") and not line.startswith("###"):
            break
        out.append(line)
    return out


def first_numbered_list(lines: list[str]) -> list[str]:
    items: list[str] = []
    started = False
    for line in lines:
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


class TopicStructureTests(unittest.TestCase):
    def test_hub_pages_and_docs_twins_exist(self) -> None:
        for path in (HUB_EN, HUB_CN, GUIDE_EN, GUIDE_CN, TESTING_EN, TESTING_CN):
            self.assertTrue(path.is_file(), f"Missing required page: {path}")
            self.assertGreater(path.stat().st_size, 200, f"Page unexpectedly small: {path}")

        self.assertEqual(HUB_EN.name, "readme.md")
        self.assertEqual(HUB_CN.name, "README-CN.md")

        for doc in (GUIDE_EN, TESTING_EN):
            self.assertIn("(../readme.md)", read_text(doc))
        for doc in (GUIDE_CN, TESTING_CN):
            text = read_text(doc)
            self.assertIn("(../README-CN.md)", text)
            self.assertIn("(../readme.md)", text)

    def test_three_merged_chapters_exist_with_bilingual_readmes(self) -> None:
        expected = [
            CH1_DIR / "README.md",
            CH1_DIR / "README-CN.md",
            CH2_DIR / "README.md",
            CH2_DIR / "README_CN.md",
            CH3_DIR / "README.md",
            CH3_DIR / "README_CN.md",
        ]
        for path in expected:
            self.assertTrue(path.is_file(), f"Missing chapter README: {path}")

    def test_chapter_evidence_files_and_related_guide_exist(self) -> None:
        required_files = [
            CH2_DIR / "evidence" / "runs.json",
            CH2_DIR / "evidence" / "measurements.json",
            CH2_DIR / "evidence" / "raw" / "ab-64k-bs16.json",
            CH2_DIR / "evidence" / "rccl" / "runs.json",
            CH2_DIR / "evidence" / "rccl" / "raw" / "host-performance.txt",
            CH2_DIR / "evidence" / "rccl" / "raw" / "container-performance.txt",
            CH2_DIR / "images" / "test-topology-en.png",
            CH2_DIR / "images" / "test-topology-cn.png",
            CH3_DIR / "data" / "native-summary.json",
            CH3_DIR / "data" / "comparison.csv",
            CH3_DIR / "data" / "kernel-symptom-counts.json",
        ]
        for path in required_files:
            self.assertTrue(path.is_file(), f"Missing evidence file: {path}")
        self.assertTrue(RELATED_MOE_DIR.is_dir(), f"Missing related sibling guide: {RELATED_MOE_DIR}")

    def test_hub_four_questions_match_four_results_in_both_languages(self) -> None:
        for path, purpose_h, results_h in (
            (HUB_EN, "Purpose", "Results"),
            (HUB_CN, "目的", "实现效果"),
        ):
            text = read_text(path)
            questions = first_numbered_list(section_lines(text, purpose_h))
            results = first_numbered_list(section_lines(text, results_h))
            self.assertEqual(len(questions), 4, f"{path.name}: expected 4 questions")
            self.assertEqual(len(results), 4, f"{path.name}: expected 4 results")
            for idx, item in enumerate(results, 1):
                self.assertRegex(item, r"\]\(#[^)]+\)", f"{path.name}: result {idx} lacks anchor link")


class GuideEvidenceParityTests(unittest.TestCase):
    def test_result_1_deepseek_and_qwen_numbers_match_guide(self) -> None:
        hub_en = read_text(HUB_EN)
        hub_cn = read_text(HUB_CN)
        guide_en = read_text(GUIDE_EN)
        guide_cn = read_text(GUIDE_CN)

        decisive_tokens = [
            "2771.4",
            "2031.1",
            "2351.2",
            "1652.3",
            "3554.4601",
            "5428.2653",
            "1.4027",
            "6.52",
        ]
        for token in decisive_tokens:
            self.assertIn(token, guide_en, f"{token} missing in docs/GUIDE.md")
            self.assertIn(token, guide_cn, f"{token} missing in docs/GUIDE_CN.md")
            self.assertIn(token, hub_en, f"{token} missing in readme.md")
            self.assertIn(token, hub_cn, f"{token} missing in README-CN.md")

    def test_guide_key_commands_and_models_preserved(self) -> None:
        guide_en = read_text(GUIDE_EN)
        guide_cn = read_text(GUIDE_CN)
        required_snippets = [
            "Standard_ND96isr_MI300X_v5",
            "microsoft-dsvm:ubuntu-hpc:2204-rocm:22.04.2025030701",
            "rocm/sgl-dev:upstream_20250312_v1",
            "python3 -m sglang.launch_server --model deepseek-ai/DeepSeek-R1 --tp 8",
            "rocm/vllm-dev:nightly_main_20250423",
            "vllm serve Qwen/Qwen3-235B-A22B",
            "vllm serve Qwen/Qwen2.5-72B-Instruct",
            "evalscope perf",
            "benchmark_latency.py",
        ]
        for snippet in required_snippets:
            self.assertIn(snippet, guide_en, f"Command missing in docs/GUIDE.md: {snippet}")
            self.assertIn(snippet, guide_cn, f"Command missing in docs/GUIDE_CN.md: {snippet}")

    def test_result_2_mi300x_vs_h200_numbers_match_chapter_1(self) -> None:
        ch1_en = read_text(CH1_DIR / "README.md")
        ch1_cn = read_text(CH1_DIR / "README-CN.md")
        hub_en = read_text(HUB_EN)
        hub_cn = read_text(HUB_CN)

        for token in ("+24%", "+39%", "480.9", "316.8", "52%", "4,574", "4,176", "10%", "1,536", "1,128", "36%"):
            self.assertIn(token, ch1_en, f"{token} missing in Chapter 1 README.md")
            self.assertIn(token, hub_en, f"{token} missing in hub readme.md")
            self.assertIn(token, hub_cn, f"{token} missing in hub README-CN.md")
        for token in ("480.9", "316.8", "4,574", "4,176", "1,536", "1,128"):
            self.assertIn(token, ch1_cn, f"{token} missing in Chapter 1 README-CN.md")


class OptimizationEvidenceParityTests(unittest.TestCase):
    def test_result_3_ab_64k_recomputes_from_raw_samples(self) -> None:
        raw = json.loads(read_text(CH2_DIR / "evidence" / "raw" / "ab-64k-bs16.json"))
        meas = json.loads(read_text(CH2_DIR / "evidence" / "measurements.json"))["ab_ck_unified_verify_64k"]

        base_means = [statistics.mean(run) for run in raw["baseline"]["runs"]]
        opt_means = [statistics.mean(run) for run in raw["optimized"]["runs"]]
        base_avg = statistics.mean(base_means)
        opt_avg = statistics.mean(opt_means)
        delta_pct = (opt_avg - base_avg) / base_avg * 100.0

        self.assertAlmostEqual(base_avg, meas["baseline_mean_tok_s"], places=2)
        self.assertAlmostEqual(opt_avg, meas["optimized_mean_tok_s"], places=2)
        self.assertAlmostEqual(delta_pct, meas["throughput_delta_pct"], places=2)
        self.assertEqual(round(base_avg), 743)
        self.assertEqual(round(opt_avg), 934)

        for text in (read_text(HUB_EN), read_text(HUB_CN)):
            for token in ("743", "934", "+25.65%"):
                self.assertIn(token, text)

    def test_result_3_tuned_moe_stage_matches_measurements(self) -> None:
        meas = json.loads(read_text(CH2_DIR / "evidence" / "measurements.json"))["tuned_moe_stage"]

        prefill_8k = next(row for row in meas["prefill"] if row["input_tokens"] == 8192)
        self.assertEqual(round(prefill_8k["before_input_tok_s"]), 16716)
        self.assertEqual(round(prefill_8k["after_input_tok_s"]), 20781)
        self.assertAlmostEqual(prefill_8k["input_tok_s_delta_pct"], 24.32, places=2)

        decode_c128 = next(row for row in meas["decode"] if row["concurrency"] == 128)
        self.assertEqual(round(decode_c128["before_output_tok_s"]), 2209)
        self.assertEqual(round(decode_c128["after_output_tok_s"]), 2487)
        self.assertAlmostEqual(decode_c128["output_tok_s_delta_pct"], 12.56, places=2)

        for text in (read_text(HUB_EN), read_text(HUB_CN)):
            for token in ("16,716", "20,781", "+24.32%", "2,209", "2,487", "+12.56%"):
                self.assertIn(token, text)

    def test_result_3_rccl_bandwidth_matches_evidence(self) -> None:
        host_log = read_text(CH2_DIR / "evidence" / "rccl" / "raw" / "host-performance.txt")
        cont_log = read_text(CH2_DIR / "evidence" / "rccl" / "raw" / "container-performance.txt")

        self.assertIn("Avg bus bandwidth    : 354.57", host_log)
        self.assertIn("17179869184", host_log)
        self.assertIn("361.31", host_log)
        self.assertIn("Avg bus bandwidth    : 359.24", cont_log)
        self.assertIn("17179869184", cont_log)
        self.assertIn("364.28", cont_log)

        for text in (read_text(HUB_EN), read_text(HUB_CN)):
            for token in ("354.57", "361.31", "359.24", "364.28"):
                self.assertIn(token, text)


class HostDriverRegressionParityTests(unittest.TestCase):
    def test_result_4_native_allreduce_regression_matches_csv_and_json(self) -> None:
        summary = json.loads(read_text(CH3_DIR / "data" / "native-summary.json"))
        self.assertEqual(summary["primary_run_count"], 12)
        self.assertEqual(summary["primary_measurement_count"], 264)
        self.assertTrue(summary["all_data_validation_passed"])

        with (CH3_DIR / "data" / "comparison.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 44)

        single_1g = next(
            r for r in rows if r["layout"] == "single" and r["size_bytes"] == "1073741824" and r["phase"] == "out_of_place"
        )
        mpi_1g = next(
            r for r in rows if r["layout"] == "mpi" and r["size_bytes"] == "1073741824" and r["phase"] == "out_of_place"
        )

        self.assertEqual(f"{float(single_1g['before_bus_bw_gb_s']):.2f}", "314.60")
        self.assertEqual(f"{float(single_1g['after_bus_bw_gb_s']):.2f}", "41.78")
        self.assertEqual(f"{abs(float(single_1g['change_percent'])):.2f}", "86.72")

        self.assertEqual(f"{float(mpi_1g['before_bus_bw_gb_s']):.2f}", "314.81")
        self.assertEqual(f"{float(mpi_1g['after_bus_bw_gb_s']):.2f}", "41.74")
        self.assertEqual(f"{abs(float(mpi_1g['change_percent'])):.2f}", "86.74")

        for text in (read_text(HUB_EN), read_text(HUB_CN)):
            for token in ("314.60", "41.78", "86.72%", "314.81", "41.74", "86.74%"):
                self.assertIn(token, text)

    def test_result_4_container_control_and_driver_isolation_match_summary(self) -> None:
        summary = json.loads(read_text(CH3_DIR / "data" / "native-summary.json"))
        self.assertEqual(summary["before"]["loaded_amdgpu_version"], "6.12.12")
        self.assertEqual(summary["after"]["loaded_amdgpu_version"], "6.16.13")

        iso = summary["driver_isolation_diagnostics"]
        rocm72_oop = next(r for r in iso if r["userspace_rocm"] == "7.2.4" and r["phase"] == "out_of_place")
        rocm64_oop = next(r for r in iso if r["userspace_rocm"] == "6.4.4" and r["phase"] == "out_of_place")

        self.assertEqual(f"{rocm72_oop['old_driver_6_12_12_bus_bw_gb_s']:.2f}", "321.67")
        self.assertEqual(f"{rocm64_oop['new_driver_6_16_13_bus_bw_gb_s']:.2f}", "37.44")

        for text in (read_text(HUB_EN), read_text(HUB_CN)):
            for token in ("6.12.12", "6.16.13", "321.67", "37.44"):
                self.assertIn(token, text)

    def test_result_4_kernel_symptom_counts_match_json(self) -> None:
        counts = json.loads(read_text(CH3_DIR / "data" / "kernel-symptom-counts.json"))
        self.assertEqual(counts["before"]["xgmi_connected_port_num"], 0)
        self.assertEqual(counts["before"]["psp_xgmi_get_topology_info"], 0)
        self.assertEqual(counts["before"]["INVOKE_CMD(0x3) failed"], 0)
        self.assertEqual(counts["after"]["xgmi_connected_port_num"], 4)
        self.assertEqual(counts["after"]["psp_xgmi_get_topology_info"], 4)
        self.assertEqual(counts["after"]["INVOKE_CMD(0x3) failed"], 8)


class HubLinksAndCommandsTests(unittest.TestCase):
    def test_hub_and_docs_relative_links_resolve(self) -> None:
        pages = [HUB_EN, HUB_CN, GUIDE_EN, GUIDE_CN, TESTING_EN, TESTING_CN]
        for page in pages:
            for line_no, line in prose_lines(read_text(page)):
                for m in LINK_RE.finditer(line):
                    raw = (m.group(2) or m.group(3) or "").strip()
                    if not raw or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.IGNORECASE):
                        continue
                    rel_path, _, _ = raw.partition("#")
                    if not rel_path:
                        continue
                    target = (page.parent / urllib.parse.unquote(rel_path.split("?")[0])).resolve()
                    self.assertTrue(
                        target.exists(),
                        f"Broken relative link in {page.relative_to(PROJECT_ROOT)}:{line_no} -> {raw}",
                    )

    def test_hub_steps_cite_existing_chapter_scripts(self) -> None:
        cited_scripts = [
            CH2_DIR / "tools" / "build_evidence.py",
            CH2_DIR / "tools" / "build_readme.py",
            CH2_DIR / "tools" / "draw_diagrams.py",
            CH2_DIR / "tools" / "check_repo.py",
            CH2_DIR / "tools" / "render_launch.py",
            CH2_DIR / "docker" / "run-role.sh",
            CH3_DIR / "tools" / "verify_case.py",
            CH3_DIR / "scripts" / "run_container.sh",
            CH3_DIR / "scripts" / "run_native.sh",
        ]
        for script in cited_scripts:
            self.assertTrue(script.is_file(), f"Cited chapter script missing: {script}")

        for hub in (HUB_EN, HUB_CN):
            text = read_text(hub)
            for token in (
                "python -m unittest discover -s tests",
                "tools/build_evidence.py --check",
                "tools/verify_case.py --check",
                "tools/render_launch.py",
                "scripts/run_container.sh",
                "scripts/run_native.sh",
            ):
                self.assertIn(token, text, f"{hub.name} missing expected step command token: {token}")


if __name__ == "__main__":
    unittest.main()
