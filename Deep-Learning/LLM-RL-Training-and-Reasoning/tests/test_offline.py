"""Offline unit tests for Deep-Learning/LLM-RL-Training-and-Reasoning.

Runs with the Python standard library only (no GPU, network, Azure, or ML packages).
Verifies repository layout, Python syntax and AST definitions across root scripts and
merged chapters, pure-function behavior extracted without heavy imports, saved notebook
outputs, and numeric parity between the root README pair and underlying evidence files.
"""

from __future__ import annotations

import ast
import json
import math
import pathlib
import re
import struct
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
DOCS_DIR = ROOT / "docs"
BF16_DIR = ROOT / "BF16-FP16-RL"
BUDGET_DIR = ROOT / "Budget-Forcing-Inference"
NOTEBOOK_PATH = (
    BUDGET_DIR
    / "_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb"
)


def _load_pure_symbols(py_path: pathlib.Path, names: set[str]) -> dict:
    """Compile and exec only selected pure AST nodes (assignments + defs) with stdlib imports."""
    source = py_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(py_path))
    selected = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            targets = {
                t.id for t in node.targets if isinstance(t, ast.Name)
            }
            if targets & names:
                selected.append(node)
    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    ns: dict = {"re": re, "math": math}
    exec(compile(mod, str(py_path), "exec"), ns)
    return ns


def _extract_numbered_section(text: str, heading: str) -> list[str]:
    """Return top-level numbered items under an H2 heading."""
    lines = text.splitlines()
    in_sec = False
    items: list[str] = []
    started = False
    for line in lines:
        if re.match(r"^##\s+", line) and not line.startswith("###"):
            if line.strip() == f"## {heading}":
                in_sec = True
                continue
            if in_sec:
                break
        if not in_sec:
            continue
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


class RepositoryStructureTests(unittest.TestCase):
    def test_root_and_docs_pages_exist(self) -> None:
        required = [
            ROOT / "README.md",
            ROOT / "README-CN.md",
            ROOT / "requirements.txt",
            DOCS_DIR / "EXPLANATION.md",
            DOCS_DIR / "EXPLANATION_CN.md",
            DOCS_DIR / "TESTING.md",
            DOCS_DIR / "TESTING_CN.md",
        ]
        for path in required:
            self.assertTrue(path.is_file(), f"Missing required file: {path}")
            self.assertGreater(path.stat().st_size, 0, f"Empty file: {path}")

    def test_merged_chapter_folders_intact(self) -> None:
        bf16_files = [
            BF16_DIR / "README.md",
            BF16_DIR / "README-Chinese.md",
            BF16_DIR / "README-CN.md",
            BF16_DIR / "images" / "1.jpg",
        ]
        budget_files = [
            BUDGET_DIR / "readme.md",
            BUDGET_DIR / "README-CN.md",
            BUDGET_DIR / "requirements.txt",
            NOTEBOOK_PATH,
        ]
        for path in bf16_files + budget_files:
            self.assertTrue(path.is_file(), f"Missing chapter artifact: {path}")

    def test_root_scripts_and_readme_images_exist(self) -> None:
        for name in ("embedded_grpo_train.py", "embedded_infer.py", "run_train.sh"):
            self.assertTrue((SCRIPTS_DIR / name).is_file(), f"Missing script: {name}")
        readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
        img_srcs = re.findall(r'<img\s[^>]*?src="([^"]+)"', readme_text)
        self.assertGreaterEqual(len(img_srcs), 3)
        for src in img_srcs:
            if src.startswith("http"):
                continue
            self.assertTrue((ROOT / src).is_file(), f"Missing README image: {src}")


class ScriptSyntaxAndAstTests(unittest.TestCase):
    def test_all_python_files_parse_with_ast(self) -> None:
        py_files = sorted(
            p for p in ROOT.rglob("*.py")
            if "__pycache__" not in p.parts
        )
        self.assertGreaterEqual(len(py_files), 3)
        for py_path in py_files:
            source = py_path.read_text(encoding="utf-8")
            ast.parse(source, filename=str(py_path))

    def test_embedded_grpo_train_ast_contract(self) -> None:
        path = SCRIPTS_DIR / "embedded_grpo_train.py"
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        funcs = {
            n.name for n in tree.body if isinstance(n, ast.FunctionDef)
        }
        expected_funcs = {
            "get_args",
            "chat_template",
            "extract_code",
            "check_syntax",
            "check_compile",
            "run_cppcheck",
            "reward_format",
            "reward_syntax",
            "reward_compile",
            "reward_static_analysis",
            "make_debug",
            "build_messages",
            "create_sft_dataset",
            "create_grpo_dataset",
            "main",
        }
        self.assertTrue(expected_funcs <= funcs, f"Missing funcs: {expected_funcs - funcs}")
        ns = _load_pure_symbols(
            path,
            {"EMBEDDED_TASKS", "STM32_STUB_HEADERS", "CODE_START", "CODE_END", "THINK_START", "THINK_END"},
        )
        self.assertEqual(len(ns["EMBEDDED_TASKS"]), 8)
        self.assertIn("GPIO_PIN_RESET", ns["STM32_STUB_HEADERS"])
        self.assertIn("GPIO_PIN_SET", ns["STM32_STUB_HEADERS"])

    def test_embedded_infer_ast_contract(self) -> None:
        path = SCRIPTS_DIR / "embedded_infer.py"
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"chat_template", "extract_code", "main"} <= funcs)
        self.assertIn("--model_dir", source)
        self.assertIn("--task", source)

    def test_run_train_sh_and_requirements_contents(self) -> None:
        sh_text = (SCRIPTS_DIR / "run_train.sh").read_text(encoding="utf-8")
        for mode in ('"test")', '"sft")', '"grpo")', '"full")', '"full_compile")'):
            self.assertIn(mode, sh_text)
        self.assertIn("embedded_grpo_train.py", sh_text)

        req_root = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        for pin in ("torch==2.7.0", "transformers==4.52.4", "trl==0.19.0", "unsloth==2025.6.3", "vllm==0.9.1"):
            self.assertIn(pin, req_root)

        req_budget = (BUDGET_DIR / "requirements.txt").read_text(encoding="utf-8")
        for pkg in ("datasets", "peft", "torch", "transformers", "trl", "vllm"):
            self.assertIn(pkg, req_budget)


class PureFunctionBehaviorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.train_ns = _load_pure_symbols(
            SCRIPTS_DIR / "embedded_grpo_train.py",
            {
                "CODE_START",
                "CODE_END",
                "THINK_START",
                "THINK_END",
                "SYSTEM_PROMPT",
                "chat_template",
                "extract_code",
                "reward_format",
                "build_messages",
            },
        )
        self.infer_ns = _load_pure_symbols(
            SCRIPTS_DIR / "embedded_infer.py",
            {
                "CODE_START",
                "CODE_END",
                "THINK_START",
                "THINK_END",
                "SYSTEM_PROMPT",
                "chat_template",
                "extract_code",
            },
        )

    def test_extract_code_handles_tags_fences_and_plain_c(self) -> None:
        extract = self.train_ns["extract_code"]
        tagged = "<think>init PA5</think>\n<code>\nvoid f(void) { return; }\n</code>"
        self.assertEqual(extract(tagged), "void f(void) { return; }")

        fenced = "Here is code:\n```c\nint main(void) { return 0; }\n```"
        self.assertEqual(extract(fenced), "int main(void) { return 0; }")

        plain = "Note:\nvoid LED_Init(void) {\n    return;\n}"
        self.assertIn("void LED_Init(void)", extract(plain))

    def test_reward_format_scores_complete_partial_and_empty_outputs(self) -> None:
        reward_format = self.train_ns["reward_format"]
        good = (
            "<think>Configure GPIOA pin 5.</think>\n"
            "<code>\nvoid GPIO_Init(void) { __HAL_RCC_GPIOA_CLK_ENABLE(); }\n</code>"
        )
        short_think = "<think>hi</think>"
        long_think_fallback = "<think>Only thinking without code tags</think>"
        empty = ""
        scores = reward_format([
            [{"content": good}],
            [{"content": short_think}],
            [{"content": long_think_fallback}],
            [{"content": empty}],
        ])
        # extract_code falls back to full text when no tags or C keywords appear,
        # so text longer than 20 chars also earns the +1.0 non-empty bonus.
        self.assertEqual(scores, [4.0, 1.0, 2.0, 0.0])

    def test_build_messages_and_infer_chat_template(self) -> None:
        msgs = self.train_ns["build_messages"](
            "Initialize GPIO PA5", "void f(void) {}", "Enable clock first."
        )
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant"])
        self.assertIn("<code>", msgs[2]["content"])
        self.assertIn("<think>", msgs[2]["content"])

        prompt = self.infer_ns["chat_template"](msgs[:2])
        self.assertTrue(prompt.startswith("<|system|>"))
        self.assertTrue(prompt.endswith("<|assistant|><think>"))

    def test_grpo_and_bf16_worked_examples_reproduce(self) -> None:
        # Part 4 GRPO worked example: rewards [0.6, 0.8, 0.4, 0.7]
        rewards = [0.6, 0.8, 0.4, 0.7]
        mean = sum(rewards) / len(rewards)
        std = math.sqrt(sum((r - mean) ** 2 for r in rewards) / len(rewards))
        advs = [(r - mean) / std for r in rewards]
        self.assertAlmostEqual(mean, 0.625, places=6)
        self.assertAlmostEqual(std, 0.148, places=3)
        self.assertAlmostEqual(advs[0], -0.169, places=2)
        self.assertAlmostEqual(advs[1], 1.182, places=1)
        self.assertAlmostEqual(advs[2], -1.519, places=1)
        self.assertAlmostEqual(advs[3], 0.507, places=2)

        # BF16-FP16-RL worked logits [10.231, 10.237, 10.225]:
        # 1) Fixed-step simulation in BF16-FP16-RL/README.md collapses 10.231 and 10.237
        #    to 10.234375 under 128-step rounding while preserving all 3 under 1024-step.
        true_logits = [10.231, 10.237, 10.225]
        fp16_sim = [round(x * 1024) / 1024 for x in true_logits]
        bf16_sim = [round(x * 128) / 128 for x in true_logits]
        self.assertEqual(len(set(fp16_sim)), 3)
        self.assertGreater(fp16_sim[1], fp16_sim[0])
        self.assertGreater(fp16_sim[0], fp16_sim[2])
        self.assertEqual(bf16_sim[0], bf16_sim[1])
        self.assertAlmostEqual(bf16_sim[0], 10.234375, places=6)

        # 2) True IEEE 754 BF16 round-to-nearest-even collapses all 3 logits to 10.25.
        def to_bf16(x: float) -> float:
            u32 = struct.unpack(">I", struct.pack(">f", x))[0]
            lsb = (u32 >> 16) & 1
            rounded = (u32 + 0x7FFF + lsb) & 0xFFFF0000
            return struct.unpack(">f", struct.pack(">I", rounded))[0]

        true_bf16 = [to_bf16(x) for x in true_logits]
        self.assertEqual(true_bf16, [10.25, 10.25, 10.25])


class NotebookArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))

    def test_notebook_structure_and_code_cells_parse(self) -> None:
        cells = self.nb["cells"]
        self.assertEqual(len(cells), 7)
        for idx, cell in enumerate(cells):
            if cell["cell_type"] != "code":
                continue
            lines = [
                line for line in cell["source"]
                if not line.lstrip().startswith("!")
            ]
            if lines:
                ast.parse("".join(lines), filename=f"{NOTEBOOK_PATH.name}#cell{idx}")

    def test_s1k_training_cell_saved_metrics(self) -> None:
        cell5 = self.nb["cells"][4]
        blob = "\n".join(
            "".join(out.get("text", []))
            for out in cell5.get("outputs", [])
            if "text" in out
        )
        html_blob = "\n".join(
            "".join(out.get("data", {}).get("text/html", []))
            for out in cell5.get("outputs", [])
        )
        for token in (
            "NVIDIA A100-SXM4-40GB",
            "Num examples = 1,000",
            "Total optimization steps = 155",
            "40,370,176",
            "10229.2039 seconds",
            "170.49 minutes",
            "37.047 GB",
            "93.655 %",
        ):
            self.assertIn(token, blob)
        self.assertIn("0.458100", html_blob)
        self.assertIn("0.484100", html_blob)

    def test_budget_forcing_cell_saved_output(self) -> None:
        cell7 = self.nb["cells"][6]
        blob = "\n".join(
            "".join(out.get("text", []))
            for out in cell7.get("outputs", [])
            if "text" in out
        )
        for token in (
            "v0.7.2",
            "Qwen/Qwen2.5-7B-Instruct",
            "14.2487 GB",
            "16.91GiB",
            "41.35 seconds",
            "How many r in raspberry?",
            "With budget forcing:",
        ):
            self.assertIn(token, blob)
        self.assertGreaterEqual(blob.count("Wait,"), 2)


class EvidenceParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.expl = (DOCS_DIR / "EXPLANATION.md").read_text(encoding="utf-8")
        cls.bf16 = (BF16_DIR / "README.md").read_text(encoding="utf-8")
        cls.budget_nb = NOTEBOOK_PATH.read_text(encoding="utf-8")
        cls.readme_en = (ROOT / "README.md").read_text(encoding="utf-8")
        cls.readme_cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")

    def test_result1_architecture_and_paper_numbers(self) -> None:
        for token in ("0.625", "0.148", "83.3%", "73.8%", "98.3%", "118/120", "TRL >= 0.20", "TRL 0.19.1", "2025-07-30"):
            self.assertIn(token, self.expl)

    def test_result2_embedded_sft_grpo_numbers(self) -> None:
        for token in ("Qwen2.5-Coder-7B", "1.36", "0.03", "-98%", "44 seconds", "333 seconds", "1.75", "4.95", "3.88", "0.39"):
            self.assertIn(token, self.expl)

    def test_result3_qwen3_phi4_gemma3_numbers(self) -> None:
        for token in ("5.049", "4.0272", "156", "56", "41927MiB", "81920MiB", "Parsed answer: 19", "30,000", "72149MiB", "2.23"):
            self.assertIn(token, self.expl)

    def test_result4_bf16_vs_fp16_numbers(self) -> None:
        for token in ("2510.26788", "7.64", "0.32", "24×", "150–600", "1,460", "1024", "128", "8.322", "8.254", "11.029", "16.426"):
            self.assertIn(token, self.bf16)

    def test_readme_questions_results_and_number_parity(self) -> None:
        q_en = _extract_numbered_section(self.readme_en, "Purpose")
        r_en = _extract_numbered_section(self.readme_en, "Results")
        q_cn = _extract_numbered_section(self.readme_cn, "目的")
        r_cn = _extract_numbered_section(self.readme_cn, "实现效果")
        self.assertEqual(len(q_en), 5)
        self.assertEqual(len(r_en), 5)
        self.assertEqual(len(q_cn), 5)
        self.assertEqual(len(r_cn), 5)

        evidence_corpus = "\n".join([
            self.expl,
            self.bf16,
            self.budget_nb,
            (SCRIPTS_DIR / "embedded_grpo_train.py").read_text(encoding="utf-8"),
            (SCRIPTS_DIR / "run_train.sh").read_text(encoding="utf-8"),
        ])
        num_re = re.compile(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])")
        corpus_nums = {n.replace(",", "") for n in num_re.findall(evidence_corpus)}
        for item in r_en:
            cleaned = re.sub(r"\]\([^)]*\)", "]", item)
            for n in num_re.findall(cleaned):
                norm = n.replace(",", "")
                if re.fullmatch(r"[1-9]", norm):
                    continue
                self.assertIn(
                    norm,
                    corpus_nums,
                    f"Number {n} in README Results list not found in source evidence files",
                )


if __name__ == "__main__":
    unittest.main()
