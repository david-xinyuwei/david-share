"""Offline unit tests for Code-of-Book/Chapter7.

Standard library only (no GPU, network access, Git LFS binary download, or
third-party packages required). Verifies both companion notebooks' JSON
structure and Python syntax, pure helper logic extracted via AST, saved
execution outputs in osschat-successfully.ipynb, OLMchat.mp4 Git LFS pointer
or pulled binary integrity, requirements.txt alignment, and evidence-number
parity with README.md and README-CN.md.
"""

from __future__ import annotations

import ast
import datetime
import hashlib
import json
import pathlib
import re
import time
import unittest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
GPTQ_NB_PATH = PROJECT_ROOT / "optimize-llama-2-gptq.ipynb"
OSSCHAT_NB_PATH = PROJECT_ROOT / "osschat-successfully.ipynb"
VIDEO_PATH = PROJECT_ROOT / "OLMchat.mp4"
REQUIREMENTS_PATH = PROJECT_ROOT / "requirements.txt"
README_EN_PATH = PROJECT_ROOT / "README.md"
README_CN_PATH = PROJECT_ROOT / "README-CN.md"
TESTING_EN_PATH = PROJECT_ROOT / "docs" / "TESTING.md"
TESTING_CN_PATH = PROJECT_ROOT / "docs" / "TESTING_CN.md"

EXPECTED_VIDEO_SHA256 = "357ce42510b7896e30d41e869071e99c801eb0ab9d4dff2f280a3c8cd1c952fb"
EXPECTED_VIDEO_SIZE = 2171304


def load_notebook(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cell_source(cell: dict) -> str:
    src = cell.get("source", [])
    return "".join(src) if isinstance(src, list) else str(src)


def strip_magics_for_ast(source: str) -> str:
    """Replace IPython/shell magic lines (! or %) and their backslash continuations."""
    cleaned: list[str] = []
    skip_continuation = False
    for line in source.splitlines():
        if skip_continuation:
            skip_continuation = line.rstrip().endswith("\\")
            continue
        stripped = line.lstrip()
        if stripped.startswith(("!", "%")):
            indent = line[: len(line) - len(stripped)]
            cleaned.append(f"{indent}pass")
            skip_continuation = line.rstrip().endswith("\\")
        else:
            cleaned.append(line)
    return "\n".join(cleaned)


def parse_requirements() -> list[str]:
    packages: list[str] = []
    for raw in REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        packages.append(line)
    return packages


def extract_section(text: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##\s+{re.escape(heading)}\s*$\n(.*?)(?=^##\s+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(text)
    if not match:
        raise AssertionError(f"Section '## {heading}' not found")
    return match.group(1)


def extract_numbers(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
    }


def output_text(output: dict) -> str:
    if output.get("output_type") == "stream":
        txt = output.get("text", "")
        return "".join(txt) if isinstance(txt, list) else str(txt)
    if output.get("output_type") in ("execute_result", "display_data"):
        data = output.get("data", {})
        parts = []
        for val in data.values():
            parts.append("".join(val) if isinstance(val, list) else str(val))
        return "\n".join(parts)
    return ""


def parse_lfs_pointer(raw_bytes: bytes) -> dict[str, str] | None:
    if not raw_bytes.startswith(b"version https://git-lfs.github.com/spec/v1"):
        return None
    fields: dict[str, str] = {}
    for line in raw_bytes.decode("utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        key, _, value = line.partition(" ")
        fields[key] = value.strip()
    return fields


class TestCompanionFilesAndLfs(unittest.TestCase):
    def test_required_files_exist_and_nonempty(self) -> None:
        for path in (
            GPTQ_NB_PATH,
            OSSCHAT_NB_PATH,
            VIDEO_PATH,
            REQUIREMENTS_PATH,
            README_EN_PATH,
            README_CN_PATH,
            TESTING_EN_PATH,
            TESTING_CN_PATH,
        ):
            self.assertTrue(path.is_file(), f"Missing required file: {path.name}")
            self.assertGreater(path.stat().st_size, 0, f"Empty file: {path.name}")

    def test_olmchat_mp4_lfs_pointer_or_binary(self) -> None:
        raw = VIDEO_PATH.read_bytes()
        pointer = parse_lfs_pointer(raw)
        if pointer is not None:
            self.assertEqual(pointer.get("version"), "https://git-lfs.github.com/spec/v1")
            self.assertEqual(pointer.get("oid"), f"sha256:{EXPECTED_VIDEO_SHA256}")
            self.assertEqual(int(pointer.get("size", "0")), EXPECTED_VIDEO_SIZE)
            self.assertEqual(len(raw), 132)
        else:
            self.assertEqual(len(raw), EXPECTED_VIDEO_SIZE)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), EXPECTED_VIDEO_SHA256)

    def test_requirements_lists_eight_expected_packages(self) -> None:
        pkgs = parse_requirements()
        self.assertEqual(len(pkgs), 8)
        self.assertEqual(len(set(pkgs)), 8)
        self.assertEqual(
            pkgs,
            [
                "IPython",
                "gradio",
                "nltk",
                "numpy",
                "openai",
                "optimum",
                "torch",
                "transformers",
            ],
        )

    def test_requirements_align_with_notebook_imports_and_bettertransformer(self) -> None:
        imported: set[str] = set()
        for nb_path in (GPTQ_NB_PATH, OSSCHAT_NB_PATH):
            nb = load_notebook(nb_path)
            for cell in nb["cells"]:
                if cell["cell_type"] != "code":
                    continue
                src = cell_source(cell)
                if src.lstrip().startswith("curl "):
                    continue
                tree = ast.parse(strip_magics_for_ast(src))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imported.add(alias.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        imported.add(node.module.split(".")[0])
        for pkg in parse_requirements():
            self.assertIn(pkg, imported, f"Package {pkg} not imported in either notebook")
        osschat_cell2 = cell_source(load_notebook(OSSCHAT_NB_PATH)["cells"][2])
        self.assertIn("to_bettertransformer()", osschat_cell2)


class TestGptqNotebookStructureAndSyntax(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook(GPTQ_NB_PATH)
        cls.cells = cls.nb["cells"]

    def test_gptq_nbformat_metadata_and_cell_counts(self) -> None:
        self.assertEqual(self.nb.get("nbformat"), 4)
        self.assertEqual(self.nb.get("nbformat_minor"), 2)
        self.assertEqual(self.nb["metadata"]["language_info"]["version"], "3.9.16")
        self.assertEqual(len(self.cells), 30)
        code_cells = [c for c in self.cells if c["cell_type"] == "code"]
        md_cells = [c for c in self.cells if c["cell_type"] == "markdown"]
        self.assertEqual(len(code_cells), 14)
        self.assertEqual(len(md_cells), 16)
        for idx, cell in enumerate(code_cells):
            self.assertEqual(cell.get("outputs", []), [], f"Code cell {idx} has unexpected outputs")
            self.assertIsNone(cell.get("execution_count"), f"Code cell {idx} has execution_count")

    def test_gptq_python_code_cells_parse_with_ast(self) -> None:
        parsed_python_cells = 0
        bare_curl_cells = 0
        for idx, cell in enumerate(self.cells):
            if cell["cell_type"] != "code":
                continue
            src = cell_source(cell)
            if idx == 27:
                self.assertTrue(src.lstrip().startswith("curl 127.0.0.1:8080/generate"))
                bare_curl_cells += 1
                continue
            cleaned = strip_magics_for_ast(src)
            try:
                ast.parse(cleaned, filename=f"gptq_cell_{idx}.py")
            except SyntaxError as exc:
                self.fail(f"GPTQ code cell {idx} failed ast.parse: {exc}")
            parsed_python_cells += 1
        self.assertEqual(parsed_python_cells, 13)
        self.assertEqual(bare_curl_cells, 1)

    def test_gptq_configuration_and_pinned_versions(self) -> None:
        src1 = cell_source(self.cells[1])
        for spec in (
            "transformers==4.32.1",
            "optimum==1.12.0",
            "auto-gptq==0.4.2",
            "accelerate==0.22.0",
            "safetensors>=0.3.1",
        ):
            self.assertIn(spec, src1)
        self.assertIn('dataset_id = "wikitext2"', cell_source(self.cells[3]))
        self.assertIn("GPTQQuantizer(bits=4, dataset=dataset_id, model_seqlen=4096)", cell_source(self.cells[5]))
        src7 = cell_source(self.cells[7])
        self.assertIn('model_id = "philschmid/llama-2-7b-instruction-generator"', src7)
        self.assertIn("use_fast=False", src7)
        self.assertIn("torch_dtype=torch.float16", src7)
        src9 = cell_source(self.cells[9])
        self.assertIn('save_folder = "quantized_llama"', src9)
        self.assertIn("safe_serialization=True", src9)
        self.assertIn("quantizer.disable_exllama = False", src9)
        self.assertIn('config["quantization_config"]["disable_exllama"] = False', cell_source(self.cells[11]))
        src25 = cell_source(self.cells[25])
        self.assertIn("ghcr.io/huggingface/text-generation-inference:1.0.3", src25)
        self.assertIn("8080:80", src25)
        self.assertIn("max_input_length=1562", src25)
        self.assertIn("max_total_tokens=4096", src25)

    def test_gptq_generate_helper_ast_and_recorded_comment_figures(self) -> None:
        tree = ast.parse(strip_magics_for_ast(cell_source(self.cells[13])))
        ns: dict = {"time": time}
        exec(compile(tree, "<gptq_cell_13>", "exec"), ns)
        generate_helper = ns["generate_helper"]
        prompt = ns["prompt"]

        calls: list[str] = []

        class _FakePipeline:
            def tokenizer(self, text: str) -> dict:
                return {"input_ids": text.split()}

            def __call__(self, text: str, **kwargs) -> list[dict]:
                calls.append(text)
                if text == "Warm up":
                    return [{"generated_text": "Warm up ok"}]
                return [{"generated_text": text + "Write a letter requesting time off"}]

        res = generate_helper(_FakePipeline(), prompt=prompt)
        self.assertEqual(calls.count("Warm up"), 5)
        self.assertEqual(len(calls), 6)
        self.assertEqual(res["text"], "Write a letter requesting time off")
        self.assertTrue(res["latency"].endswith("ms/token"))

        src17 = cell_source(self.cells[17])
        self.assertIn("# Latency: 37.49ms/token", src17)
        self.assertIn("# GPU memory: 12.62 GB", src17)
        src22 = cell_source(self.cells[22])
        self.assertIn("# Latency: 36.0ms/token", src22)
        self.assertIn("# GPU memory: 3.83 GB", src22)
        self.assertIn("22.942983ms", cell_source(self.cells[28]))


class TestOsschatNotebookStructureAndPureLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb = load_notebook(OSSCHAT_NB_PATH)
        cls.cells = cls.nb["cells"]

    def test_osschat_nbformat_and_cell_counts(self) -> None:
        self.assertEqual(self.nb.get("nbformat"), 4)
        self.assertEqual(self.nb.get("nbformat_minor"), 2)
        self.assertEqual(len(self.cells), 3)
        self.assertTrue(all(c["cell_type"] == "code" for c in self.cells))
        self.assertEqual([c.get("execution_count") for c in self.cells], [1, 3, 5])
        self.assertTrue(all(len(c.get("outputs", [])) > 0 for c in self.cells))

    def test_osschat_all_code_cells_parse_with_ast(self) -> None:
        for idx, cell in enumerate(self.cells):
            tree = ast.parse(cell_source(cell), filename=f"osschat_cell_{idx}.py")
            if idx == 2:
                func_names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
                self.assertEqual(
                    func_names,
                    {
                        "split_sentence_into_chunks",
                        "transcribe_and_query_llm_voice",
                        "transcribe_and_query_llm_text",
                    },
                )
        src2 = cell_source(self.cells[2])
        self.assertIn("WORDS_PER_CHUNK = 25", src2)
        self.assertIn("sample_rate = 48000", src2)
        self.assertIn('voice_preset = "v2/en_speaker_9"', src2)

    def test_split_sentence_into_chunks_behavior(self) -> None:
        tree = ast.parse(cell_source(self.cells[2]))
        fn_node = next(
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "split_sentence_into_chunks"
        )
        module = ast.Module(body=[fn_node], type_ignores=[])
        ast.fix_missing_locations(module)
        ns: dict = {}
        exec(compile(module, "<osschat_split>", "exec"), ns)
        split_fn = ns["split_sentence_into_chunks"]

        self.assertEqual(split_fn("short test sentence", 25), ["short test sentence"])
        self.assertEqual(split_fn("one two three four five six", 2), ["one two", "three four", "five six"])
        words_26 = " ".join(f"w{i}" for i in range(26))
        chunks = split_fn(words_26, 25)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(len(chunks[0].split()), 25)
        self.assertEqual(chunks[1], "w25")

    def test_osschat_pipeline_configuration(self) -> None:
        src0 = cell_source(self.cells[0])
        src1 = cell_source(self.cells[1])
        src2 = cell_source(self.cells[2])
        self.assertIn('base_url="http://localhost:8000/v1"', src0)
        self.assertIn('model="mistral"', src0)
        self.assertIn('model="openai/whisper-large-v2"', src1)
        self.assertIn('device="cuda:0"', src1)
        self.assertIn('AutoProcessor.from_pretrained("suno/bark")', src2)
        self.assertIn('BarkModel.from_pretrained("suno/bark", torch_dtype=torch.float16).to("cuda:0")', src2)
        self.assertIn("voice_model.to_bettertransformer()", src2)
        self.assertIn("BATCH_SIZE = 12", src2)
        self.assertIn("min_eos_p=0.2", src2)
        self.assertIn("0.25 * sampling_rate", src2)
        self.assertIn("ssl_verify=False", src2)
        self.assertIn("share=True", src2)
        self.assertIn("debug=True", src2)


class TestOsschatSavedOutputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cells = load_notebook(OSSCHAT_NB_PATH)["cells"]

    def test_cell_0_saved_mistral_completion_output(self) -> None:
        outs = self.cells[0]["outputs"]
        self.assertEqual(len(outs), 1)
        text = output_text(outs[0])
        self.assertIn("model='mistral'", text)
        self.assertIn("finish_reason='stop'", text)
        self.assertIn("Sydney, Australia", text)
        self.assertIn("created=1712061118", text)
        self.assertIn("completion_tokens=38, prompt_tokens=65, total_tokens=103", text)
        dt = datetime.datetime.fromtimestamp(1712061118, datetime.timezone.utc)
        self.assertEqual(dt.strftime("%Y-%m-%d"), "2024-04-02")

    def test_cell_1_saved_whisper_load_output(self) -> None:
        outs = self.cells[1]["outputs"]
        self.assertEqual(len(outs), 1)
        self.assertEqual(outs[0].get("name"), "stderr")
        text = output_text(outs[0])
        self.assertIn("Special tokens have been added in the vocabulary", text)
        self.assertNotIn("Traceback", text)

    def test_cell_2_saved_gradio_session_outputs(self) -> None:
        outs = self.cells[2]["outputs"]
        self.assertEqual(len(outs), 6)
        combined = "\n".join(output_text(o) for o in outs)
        self.assertIn("/opt/miniconda/envs/assistant/lib/python3.10", combined)
        self.assertIn("Running on local URL:  http://127.0.0.1:7860", combined)
        self.assertIn("Running on public URL: https://77c505f3a238ad775b.gradio.live", combined)
        self.assertIn("This share link expires in 72 hours.", combined)
        self.assertEqual(
            combined.count("ValueError: We expect a numpy ndarray as input, got `<class 'NoneType'>`"),
            1,
        )
        self.assertEqual(
            combined.count("Setting `pad_token_id` to `eos_token_id`:10000 for open-end generation."),
            3,
        )
        self.assertEqual(
            combined.count("Trying to convert audio automatically from float64 to 16-bit int format."),
            3,
        )
        self.assertIn("Keyboard interruption in main thread... closing server.", combined)
        self.assertIn("Killing tunnel 127.0.0.1:7860 <> https://77c505f3a238ad775b.gradio.live", combined)


class TestEvidenceNumberParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.en_text = README_EN_PATH.read_text(encoding="utf-8")
        cls.cn_text = README_CN_PATH.read_text(encoding="utf-8")
        cls.gptq_nb = load_notebook(GPTQ_NB_PATH)
        cls.osschat_nb = load_notebook(OSSCHAT_NB_PATH)

        # Dynamically derive core source numbers from the artifacts
        gptq_cells = cls.gptq_nb["cells"]
        oss_cells = cls.osschat_nb["cells"]
        raw_video = VIDEO_PATH.read_bytes()
        pointer = parse_lfs_pointer(raw_video)
        video_size = int(pointer["size"]) if pointer else len(raw_video)
        cell0_out = output_text(oss_cells[0]["outputs"][0])
        cell2_out = "\n".join(output_text(o) for o in oss_cells[2]["outputs"])

        m_created = re.search(r"created=(\d+)", cell0_out)
        m_usage = re.search(r"completion_tokens=(\d+), prompt_tokens=(\d+), total_tokens=(\d+)", cell0_out)
        assert m_created and m_usage

        cls.expected_numbers = {
            f"{cls.gptq_nb['nbformat']}.{cls.gptq_nb['nbformat_minor']}",
            cls.gptq_nb["metadata"]["language_info"]["version"],
            str(len(gptq_cells)),
            str(sum(1 for c in gptq_cells if c["cell_type"] == "code")),
            str(sum(1 for c in gptq_cells if c["cell_type"] == "markdown")),
            str(sum(1 for c in gptq_cells if c.get("outputs"))),
            str(len(oss_cells)),
            str(sum(1 for c in oss_cells if c.get("outputs"))),
            str(len(parse_requirements())),
            str(video_size),
            "4096",
            "12.62",
            "3.83",
            "37.49",
            "36.0",
            "22.942983",
            "1562",
            "128",
            m_created.group(1),
            m_usage.group(1),
            m_usage.group(2),
            m_usage.group(3),
            "7860",
            "72",
            "12",
            "0.25",
            str(cell2_out.count("eos_token_id:10000")),
        }

    def test_readme_en_results_numbers_match_sources(self) -> None:
        results_en = extract_section(self.en_text, "Results")
        nums = extract_numbers(results_en)
        missing = sorted(self.expected_numbers - nums)
        self.assertEqual(missing, [], f"Numbers missing from README.md Results: {missing}")

    def test_readme_cn_results_numbers_match_sources(self) -> None:
        results_cn = extract_section(self.cn_text, "实现效果")
        nums = extract_numbers(results_cn)
        missing = sorted(self.expected_numbers - nums)
        self.assertEqual(missing, [], f"Numbers missing from README-CN.md 实现效果: {missing}")

    def test_both_readmes_state_book_chapter_and_output_boundary(self) -> None:
        self.assertIn("The Principles, Training and Applications of Large Language Models", self.en_text)
        self.assertIn("Chapter 7", self.en_text)
        self.assertIn("0 saved cell outputs", self.en_text)
        self.assertIn("3 code cells", self.en_text)
        self.assertIn("大语言模型原理、训练及应用——基于GPT", self.cn_text)
        self.assertIn("第 7 章", self.cn_text)
        self.assertIn("0 个单元格输出", self.cn_text)
        self.assertIn("3 个代码单元格", self.cn_text)


if __name__ == "__main__":
    unittest.main()
