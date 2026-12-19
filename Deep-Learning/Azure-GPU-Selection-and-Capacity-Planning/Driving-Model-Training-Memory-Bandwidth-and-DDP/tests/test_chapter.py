"""Offline tests: the saved run outputs, the arithmetic and the quoted sources (standard library only).

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import roofline  # noqa: E402

RUN = HERE / "runs" / "2026-12-19-cpu"
S = json.loads((HERE / "evidence" / "summary.json").read_text(encoding="utf-8"))
SOURCES = json.loads((HERE / "evidence" / "sources.json").read_text(encoding="utf-8"))["sources"]
PAGES = ("README.md", "README-CN.md")
OUTPUTS = ("01_train_one.txt", "02_train_ddp.txt", "03_split_w.txt", "04_export_onnx.txt", "05_infer.txt",
           "06_quantize_int8.txt")


def output(name: str) -> str:
    """A saved output without its first line, the "$ command" that run_all.sh writes."""
    return (RUN / name).read_text(encoding="utf-8").split("\n", 1)[1].strip()


def quote_texts(source: dict) -> list[str]:
    texts = [q["text"] if isinstance(q, dict) else q for q in source["quotes"]]
    texts += [q["text"] for q in source.get("readme", {}).get("quotes", [])]
    return texts


class ExampleRunTests(unittest.TestCase):
    def test_all_six_programs_exited_0(self) -> None:
        self.assertEqual(S["example_run"]["exit_codes"], ["0"] * 6)

    def test_gradient_by_hand(self) -> None:
        # Mean squared error over 4 frames, pixel 1 under weight i in frame i: gradient i = 2 * (0 - angle_i) * 1 / 4.
        self.assertEqual(S["example_run"]["gradient_step1"], [2 * (0 - a) * 1 / 4 for a in (-20, -10, 10, 20)])

    def test_weights_reach_the_drivers_angles(self) -> None:
        self.assertEqual(S["example_run"]["weights_after_step"]["30"], [-20.0, -10.0, 10.0, 20.0])

    def test_ddp_average_equals_one_process(self) -> None:
        run = S["example_run"]
        self.assertEqual(run["ddp_clips"], [[1, 3], [2, 4]])
        average = [(a + b) / 2 for a, b in zip(*run["ddp_own_gradient"])]
        self.assertEqual(average, run["gradient_step1"])
        self.assertEqual(run["ddp_gradient_after_sync"], [average, average])
        self.assertEqual(run["ddp_weights_after_step30"], [run["weights_after_step"]["30"]] * 2)

    def test_tensor_parallel_halves_add_up(self) -> None:
        run = S["example_run"]
        total = [a + b for a, b in zip(*run["tp_half"])]
        self.assertEqual(run["tp_after_adding"], [total, total])
        self.assertEqual(total, run["ddp_new_frames"][0])

    def test_onnx_and_int8(self) -> None:
        run = S["example_run"]
        self.assertEqual((run["onnx_operator"], run["onnx_weights"]), ("Gemm", [-20.0, -10.0, 10.0, 20.0]))
        self.assertEqual(run["infer_steering"], [10.0, 0.0, -20.0])
        self.assertAlmostEqual(run["int8_scale"], 20 / 127, places=7)
        self.assertEqual(round(10 / run["int8_scale"]), 64)  # 63.5 rounds to 64
        self.assertEqual(run["int8_weights"], [-127, -64, 64, 127])
        self.assertEqual(round(64 * run["int8_scale"], 4), run["int8_steering"][0])

    def test_readmes_show_the_saved_outputs(self) -> None:
        uniad = (HERE / "runs" / "2026-12-19-uniad-checkpoint" / "output.txt").read_text(encoding="utf-8").strip()
        for page in PAGES:
            text = (HERE / page).read_text(encoding="utf-8")
            for name in OUTPUTS:
                self.assertIn(output(name), text, f"{page} lacks the output of {name}")
            self.assertIn(uniad, text, f"{page} lacks the checkpoint count")


class ArithmeticTests(unittest.TestCase):
    def test_summary_is_current(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(roofline.main(["--check"]), 0)

    def test_counting_reproduces_nvidia_table_1(self) -> None:
        self.assertEqual(round(roofline.gemm_flops_per_byte(512, 1024, 4096)), 315)
        self.assertEqual(round(roofline.gemm_flops_per_byte(1, 1024, 4096)), 1)

    def test_lines_and_ratios(self) -> None:
        g, r = S["gpus"], S["ratios"]
        self.assertEqual([g[k]["ops_per_byte_bf16"] for k in ("a100_sxm", "h100_sxm", "h200_sxm")], [153, 295, 206])
        self.assertEqual((r["h100_over_a100"]["bf16_compute"], r["h100_over_a100"]["bandwidth"]), (3.2, 1.6))
        self.assertEqual((r["h200_over_a100"]["bandwidth"], r["h200_over_h100"]["bandwidth"]), (2.4, 1.4))

    def test_bev_encoder_layers(self) -> None:
        i = S["intensity"]
        self.assertEqual((i["bev_cells"], i["bev_linear_256_256"]["bf16"], i["bev_ffn_256_512"]["bf16"]),
                         (40000, 128, 170))
        self.assertEqual((i["bev_linear_256_256"]["fp32"], i["bev_ffn_256_512"]["fp32"]), (64, 85))

    def test_uniad_numbers(self) -> None:
        u = S["uniad"]
        self.assertEqual(sum(u["groups"].values()), u["checkpoint_numbers"])
        self.assertEqual(u["weights_grads_adamw_gb_at_most"], round(u["checkpoint_numbers"] * 16 / 1e9, 1))
        self.assertEqual((u["gb_per_frame_stage1"], u["camera_images_per_step"]), (10, 30))

    def test_readmes_show_the_arithmetic(self) -> None:
        report = roofline.report(S)
        for page in PAGES:
            self.assertIn(report, (HERE / page).read_text(encoding="utf-8"), f"{page} lacks the roofline.py output")


class SourceTests(unittest.TestCase):
    def test_every_number_taken_from_a_source_is_in_its_quotes(self) -> None:
        for s in SOURCES:
            joined = " ".join(quote_texts(s))
            for key, value in s["values"].items():
                if isinstance(value, (int, float)):
                    forms = {str(value), f"{value:g}", f"{value:,}"}
                    self.assertTrue(any(f in joined for f in forms), f"{s['id']}.{key} = {value} not in its quotes")
                elif key in ("license", "sha256"):
                    self.assertIn(value, joined, f"{s['id']}.{key}")

    def test_no_h100_in_the_four_training_sources(self) -> None:
        mentions = {s["id"]: s["h100_mentions"] for s in SOURCES if "h100_mentions" in s}
        self.assertEqual(mentions, {"uniad_train_eval": 0, "vad_paper": 0, "sparsedrive_paper": 0,
                                    "diffusiondrive_paper": 0})

    def test_quotes_in_the_readmes_are_in_the_sources(self) -> None:
        texts = [t for s in SOURCES for t in quote_texts(s)]
        for page in PAGES:
            quoted = re.findall(r"“([^”]+)”", (HERE / page).read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(quoted), 8, page)
            for q in quoted:
                self.assertTrue(any(q in t for t in texts), f"{page}: “{q}” is not in evidence/sources.json")


if __name__ == "__main__":
    unittest.main()
