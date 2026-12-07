"""Offline standard-library unit tests for Deep-Learning/Phi-Model-Family.

Runs without network access, GPU hardware, Azure sign-in, or model downloads.
Verifies the worked architecture/memory calculations in examples/phi_model_specs.py
and cross-checks the documented numbers in docs/EXPLANATION.md and the README pair.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import unittest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "examples"))

import phi_model_specs as specs  # noqa: E402


EXPLANATION_EN = PROJECT_ROOT / "docs" / "EXPLANATION.md"
EXPLANATION_CN = PROJECT_ROOT / "docs" / "EXPLANATION_CN.md"
README_EN = PROJECT_ROOT / "readme.md"
README_CN = PROJECT_ROOT / "README-CN.md"


class TestPhi35MoEArchitecture(unittest.TestCase):
    """Exact parameter counts computed from Phi-3.5-MoE-instruct config.json."""

    def test_total_and_active_parameters_match_published_figures(self) -> None:
        res = specs.compute_moe_parameter_counts(specs.PHI_35_MOE_CONFIG)
        self.assertEqual(res["head_dim"], 128)
        self.assertEqual(res["kv_dim"], 1024)
        self.assertEqual(res["total_params"], 41_873_153_344)
        self.assertEqual(res["active_params"], 6_640_999_744)
        self.assertEqual(round(res["total_params"] / 1e9, 1), 41.9)
        self.assertEqual(round(res["active_params"] / 1e9, 1), 6.6)

    def test_config_values_exist_in_explanation_doc(self) -> None:
        text = EXPLANATION_EN.read_text(encoding="utf-8")
        expected_pairs = [
            ("hidden_size", "4096"),
            ("intermediate_size", "6400"),
            ("num_hidden_layers", "32"),
            ("num_attention_heads", "32"),
            ("num_key_value_heads", "8"),
            ("num_local_experts", "16"),
            ("num_experts_per_tok", "2"),
            ("max_position_embeddings", "131072"),
            ("vocab_size", "32064"),
        ]
        for key, value in expected_pairs:
            pattern = rf"{re.escape(key)}.*?{re.escape(value)}"
            self.assertRegex(text, pattern, f"Missing {key}={value} in docs/EXPLANATION.md")

    def test_invalid_moe_configs_raise_value_error(self) -> None:
        bad_heads = specs.MoEArchitectureConfig(
            name="bad-heads",
            hidden_size=4096,
            intermediate_size=6400,
            num_hidden_layers=32,
            num_attention_heads=30,
            num_key_value_heads=8,
            num_local_experts=16,
            num_experts_per_tok=2,
            vocab_size=32064,
        )
        with self.assertRaises(ValueError):
            specs.compute_moe_parameter_counts(bad_heads)

        bad_experts = specs.MoEArchitectureConfig(
            name="bad-experts",
            hidden_size=4096,
            intermediate_size=6400,
            num_hidden_layers=32,
            num_attention_heads=32,
            num_key_value_heads=8,
            num_local_experts=4,
            num_experts_per_tok=8,
            vocab_size=32064,
        )
        with self.assertRaises(ValueError):
            specs.compute_moe_parameter_counts(bad_experts)


class TestQuantizationMemory(unittest.TestCase):
    """Static weight-memory estimates across BF16 and 4-bit group quantization."""

    def test_phi4_bf16_and_autoround_4bit_weights(self) -> None:
        bf16 = specs.estimate_weight_memory(specs.MODEL_PARAM_COUNTS["microsoft/phi-4"], bits=16)
        q4 = specs.estimate_weight_memory(
            specs.MODEL_PARAM_COUNTS["microsoft/phi-4"], bits=4, group_size=128, symmetric=True
        )
        self.assertEqual(bf16["gb_decimal"], 28.0)
        self.assertEqual(q4["effective_bits_per_param"], 4.125)
        self.assertEqual(q4["gb_decimal"], 7.22)
        # Theoretical 4-bit weights sit below the 8.5107 GB logged by vLLM (which keeps non-4bit layers)
        self.assertLess(q4["gb_decimal"], specs.PHI4_VLLM_LOG["weights_gb_logged"])

    def test_phi35_moe_bf16_exceeds_80gb_and_awq_4bit_fits(self) -> None:
        moe_params = specs.MODEL_PARAM_COUNTS["microsoft/Phi-3.5-MoE-instruct"]
        bf16 = specs.estimate_weight_memory(moe_params, bits=16)
        awq4 = specs.estimate_weight_memory(moe_params, bits=4, group_size=128, symmetric=False)
        self.assertGreater(bf16["gb_decimal"], 80.0)
        self.assertEqual(awq4["effective_bits_per_param"], 4.15625)
        self.assertLess(awq4["gb_decimal"], 26.5)

    def test_phi35_mini_weight_estimates(self) -> None:
        mini_params = specs.MODEL_PARAM_COUNTS["microsoft/Phi-3.5-mini-instruct"]
        bf16 = specs.estimate_weight_memory(mini_params, bits=16)
        awq4 = specs.estimate_weight_memory(mini_params, bits=4, group_size=128, symmetric=False)
        self.assertEqual(bf16["gb_decimal"], 7.64)
        self.assertEqual(awq4["gb_decimal"], 1.98)

    def test_invalid_memory_arguments_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            specs.estimate_weight_memory(0, bits=4)
        with self.assertRaises(ValueError):
            specs.estimate_weight_memory(1_000_000, bits=5)
        with self.assertRaises(ValueError):
            specs.estimate_weight_memory(1_000_000, bits=4, group_size=0)


class TestPhi4VllmLogParity(unittest.TestCase):
    """Cross-check vLLM memory profiling and batch throughput against docs/EXPLANATION.md."""

    def test_vllm_memory_budget_matches_component_sum(self) -> None:
        v = specs.verify_phi4_vllm_log()
        self.assertEqual(v["budget_gib"], specs.PHI4_VLLM_LOG["budget_gib_logged"])
        self.assertEqual(v["memory_components_sum_gib"], specs.PHI4_VLLM_LOG["budget_gib_logged"])

    def test_vllm_token_totals_and_throughput_reproduce_logged_values(self) -> None:
        v = specs.verify_phi4_vllm_log()
        self.assertEqual(v["input_tokens_sum"], 104)
        self.assertEqual(v["output_tokens_sum"], 1048)
        self.assertEqual(v["total_tokens"], 1152)
        self.assertEqual(v["throughput_req_s"], specs.PHI4_VLLM_LOG["throughput_req_s_logged"])
        self.assertEqual(v["tokens_per_sec"], specs.PHI4_VLLM_LOG["tokens_per_sec_logged"])

    def test_logged_vllm_lines_present_verbatim_in_explanation(self) -> None:
        text = EXPLANATION_EN.read_text(encoding="utf-8")
        pairs = re.findall(r"Input tokens:\s*(\d+),\s*Output tokens:\s*(\d+)", text)
        self.assertEqual(len(pairs), 7)
        self.assertEqual([int(a) for a, _ in pairs], specs.PHI4_VLLM_LOG["input_tokens"])
        self.assertEqual([int(b) for _, b in pairs], specs.PHI4_VLLM_LOG["output_tokens"])
        for snippet in (
            "Loading model weights took 8.5107 GB",
            "total_gpu_memory (79.25GiB) x gpu_memory_utilization (0.15) = 11.89GiB",
            "model weights take 8.51GiB; non_torch_memory takes 0.26GiB; PyTorch activation peak memory takes 0.94GiB; the rest of the memory reserved for KV Cache is 2.18GiB.",
            "# GPU blocks: 715, # CPU blocks: 1310",
            "Total time: 4.4306 seconds",
            "Throughput: 1.58 requests/sec",
            "Total tokens: 1152",
            "Tokens per second: 260.01 tokens/sec",
        ):
            self.assertIn(snippet, text)


class TestFineTuningAndCli(unittest.TestCase):
    """Fine-tuning summaries, Phi-3 loss log parity, and worked-example CLI execution."""

    def test_phi4_data_mix_and_pretrain_compute(self) -> None:
        ft = specs.summarize_finetuning()
        self.assertEqual(ft["phi4_data_mix_sum_pct"], 100)
        self.assertEqual(ft["phi4_pretrain_gpu_days"], 40320)
        self.assertEqual(ft["phi35_moe_qlora_effective_batch"], 32)
        self.assertEqual(ft["phi35_mini_code_effective_batch"], 128)

    def test_phi3_qlora_loss_table_matches_explanation_and_decreases(self) -> None:
        text = EXPLANATION_EN.read_text(encoding="utf-8")
        rows = re.findall(r"^(100|200|300|400)\s+(\d+\.\d+)\s+(\d+\.\d+)\s*$", text, re.M)
        self.assertEqual(len(rows), 4)
        parsed = [
            {"step": int(s), "training_loss": float(t), "validation_loss": float(v)}
            for s, t, v in rows
        ]
        self.assertEqual(parsed, specs.PHI3_QLORA_LOSS_LOG)
        train_losses = [r["training_loss"] for r in parsed]
        val_losses = [r["validation_loss"] for r in parsed]
        self.assertEqual(train_losses, sorted(train_losses, reverse=True))
        self.assertEqual(val_losses, sorted(val_losses, reverse=True))

    def test_cli_text_and_json_modes_exit_zero(self) -> None:
        script = str(PROJECT_ROOT / "examples" / "phi_model_specs.py")
        proc_txt = subprocess.run([sys.executable, script], capture_output=True, text=True, check=False)
        self.assertEqual(proc_txt.returncode, 0, proc_txt.stderr)
        self.assertIn("41,873,153,344 total params", proc_txt.stdout)
        self.assertIn("260.01 tokens/sec", proc_txt.stdout)

        proc_json = subprocess.run([sys.executable, script, "--json"], capture_output=True, text=True, check=False)
        self.assertEqual(proc_json.returncode, 0, proc_json.stderr)
        payload = json.loads(proc_json.stdout)
        self.assertEqual(payload["phi35_moe_params"]["total_params"], 41_873_153_344)
        self.assertEqual(payload["phi4_vllm_log"]["total_tokens"], 1152)


class TestReadmeEvidenceParity(unittest.TestCase):
    """Ensure exact root filenames are preserved and summary numbers trace to docs/EXPLANATION.md."""

    def test_exact_root_filenames_and_docs_exist(self) -> None:
        entries = {p.name for p in PROJECT_ROOT.iterdir()}
        self.assertIn("readme.md", entries)
        self.assertIn("README-CN.md", entries)
        self.assertTrue(EXPLANATION_EN.is_file())
        self.assertTrue(EXPLANATION_CN.is_file())

    def test_key_numbers_in_readme_results_appear_in_explanation(self) -> None:
        readme_text = README_EN.read_text(encoding="utf-8")
        expl_text = EXPLANATION_EN.read_text(encoding="utf-8")
        key_tokens = [
            "8.5107",
            "11.89",
            "260.01",
            "4.4306",
            "1152",
            "100,352",
            "16,000",
            "250,000",
            "1,920",
            "41.9",
            "131072",
            "3.82",
            "checkpoint-393",
            "1.269000",
            "1.162900",
            "1.282623",
            "1.262569",
        ]
        for token in key_tokens:
            self.assertIn(token, expl_text, f"{token} missing from docs/EXPLANATION.md")
            norm_token = token.replace(",", "")
            self.assertIn(norm_token, readme_text.replace(",", ""), f"{token} missing from readme.md")

    def test_chinese_readme_preserves_key_numbers(self) -> None:
        cn_text = README_CN.read_text(encoding="utf-8").replace(",", "")
        for token in (
            "8.5107",
            "11.89",
            "260.01",
            "4.4306",
            "1152",
            "100352",
            "16000",
            "250000",
            "1920",
            "41.9",
            "131072",
            "3.82",
            "checkpoint-393",
            "1.269000",
            "1.162900",
            "1.282623",
            "1.262569",
        ):
            self.assertIn(token, cn_text, f"{token} missing from README-CN.md")


if __name__ == "__main__":
    unittest.main()
