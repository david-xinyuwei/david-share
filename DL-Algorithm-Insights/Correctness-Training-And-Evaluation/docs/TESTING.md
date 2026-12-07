# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, what each offline test class asserts, how the chapter scripts run, and what is not tested.

## The three checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all root pages, docs pages, 2 chapter folders, 41 overview/source figures, 8 chapter figures, and the CoDeC result artifact exist; the CoDeC Python script and embedded `LLM-Judgment` code block parse with `ast.parse` and keep their documented constants and CLI defaults; the deterministic worked arithmetic (499-task audit, EP32 vs 4-replica KV memory, CoDeC spreads and averages, `LLM-Judgment` win rates, Router flip) matches the pages; every number in the root `README.md` Results list traces to its source doc or chapter | that GPU scripts or Azure APIs succeed in a live environment |
| CoDeC contamination experiment | `python3 -u scripts/codec_experiment.py --models "Qwen/Qwen2.5-3B-Instruct" "microsoft/phi-2" "google/gemma-3-4b-it" "meta-llama/Llama-3.2-3B-Instruct" --benchmarks wikipedia gsm8k mmlu_pro humaneval aime --max-samples 200 --output data/codec_results.json` (inside `Benchmark-Contamination-Detection/`) | CUDA GPU (tested on Azure `Standard_NC40ads_H100_v5`, 1× NVIDIA H100 NVL 95 GB), `torch`, `transformers`, `datasets`, `numpy`, and `HF_TOKEN` for gated Gemma and Llama models | per-model CoDeC scores across 4 models × 5 benchmarks (20 runs, about 5 minutes of GPU time excluding downloads) | definitive proof of training-data contamination (high CoDeC is neither sufficient nor necessary) |
| LLM-as-Judge pairwise run | Run the Python script embedded in `LLM-Judgment/readme.md` | CUDA GPU with `vllm`, `torch`, `datasets`, `openai`, `aiohttp`, `nest_asyncio`, `matplotlib`, plus an Azure OpenAI `gpt-4` deployment (`2024-02-15-preview`) | pairwise `GPT-4` preferences between `HuggingFaceTB/SmolLM-135M-Instruct` and `microsoft/Phi-3.5-mini-instruct` on `fka/awesome-chatgpt-prompts` | unbiased human preference or position-invariant ranking (the script does not swap Model 0 / Model 1 positions) |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 18 tests require no GPU, no network access, and no third-party Python package.

| Test class | Tests | What it asserts |
|---|---:|---|
| `ProjectStructureTests` | 5 | root `README.md` and `README-CN.md`, `docs/EXPLANATION.md`, `docs/EXPLANATION_CN.md`, `docs/TESTING.md`, `docs/TESTING_CN.md`, both chapter folders (`Benchmark-Contamination-Detection/` and `LLM-Judgment/`) with their bilingual READMEs, all 6 overview figures plus 35 source-detail figures (41 root images), all 6 CoDeC paper figures plus both `LLM-Judgment` screenshots, and `Benchmark-Contamination-Detection/data/codec_results.json` (valid Git LFS pointer of 4,007 bytes or valid JSON) exist |
| `ChapterScriptAstTests` | 4 | all `.py` files inside the 2 chapter folders match `Benchmark-Contamination-Detection/scripts/codec_experiment.py` and pass `ast.parse`; `get_logprobs` (`max_length=2048`), `codec_score` (`num_context=1`, `skip_tokens=10`, `max_samples=200`), `load_benchmark` (six named benchmarks plus `ValueError` on unknown names), and `main` CLI defaults (`--models`, `--benchmarks`, `--max-samples=200`, `--output="/root/codec_results.json"`) match the documented code; the single embedded Python code block in `LLM-Judgment/readme.md` passes `ast.parse` and defines `model_a`, `model_b`, `generate_model_outputs`, `get_judgments`, and `call_openai_api` |
| `WorkedFormulaTests` | 5 | Source #6 `366 + 133 = 499` and `366 / 499 = 73.35%`; Source #12 DeepSeek-V3 `671B` FP8 arithmetic (`32 × 141 = 4,512 GB`, 4 replicas `2,684 GB` weights / `1,828 GB` KV `41%` vs EP32 `671 GB` weights / `3,841 GB` KV `85%`, `2,013 GB` gap, `2.1×`; `32 × 192 = 6,144 GB` 4 replicas `3,460 GB` KV vs `32 × 141 GB` EP32 `27%` less total memory and `11%` more KV); CoDeC sample rule, GSM8K `62.5`-point spread, MMLU-Pro `17.5`-point spread, and per-model averages (`50%`, `19%`, `15%`, `35%`); `LLM-Judgment` screenshot win-rate arithmetic (`13 + 156 = 169`, `7.69%`, `92.31%`); Source #3 Router `0.0002` flip and BF16 (`2` B) vs FP8 (`1` B) ratio |
| `EvidenceParityTests` | 4 | decisive numbers for Result 1 appear verbatim in both `docs/EXPLANATION.md` and `docs/EXPLANATION_CN.md`; decisive numbers for Result 2 appear verbatim in both `Benchmark-Contamination-Detection/README.md` and `README-CN.md`; model IDs, parameters, API version, and screenshot filenames for Result 3 appear verbatim in both `LLM-Judgment/readme.md` and `README-CN.md`; every multi-digit or decimal number in the 3 numbered items of `README.md` `## Results` traces to its corresponding source document, chapter README, or verified chapter screenshot |

## What is not tested offline

- **GPU inference and Hugging Face downloads.** `Benchmark-Contamination-Detection/scripts/codec_experiment.py` requires `torch`, `transformers`, `datasets`, `numpy`, and a CUDA GPU (originally tested on Azure `Standard_NC40ads_H100_v5` with 1× NVIDIA H100 NVL 95 GB), plus `HF_TOKEN` for gated Gemma and Llama models. It was not re-run during folder consolidation.
- **Git LFS payload contents when LFS objects are not pulled.** In a lightweight checkout, `Benchmark-Contamination-Detection/data/codec_results.json` is a 4,007-byte Git LFS pointer; the offline suite checks pointer format or JSON validity, while numeric parity is checked against the chapter README tables.
- **Live ROCm / SGLang, Agent Lightning, and Microsoft Foundry runs.** `docs/EXPLANATION.md` documents public source commits (`sammysun0711/sglang` `878fff156` and `b0f860b8`, `ROCm/aiter` `3f4ab482`, `microsoft/agent-lightning` `d2c4d1f`, and the public Foundry Custom Code Training commit `2a73df5e`) plus deterministic arithmetic; `tests/test_offline.py` does not launch SGLang servers or Foundry jobs.
- **Live Azure OpenAI GPT-4 and vLLM execution for `LLM-Judgment/`.** The chapter's experiment script is embedded inside `LLM-Judgment/readme.md` and requires local `vllm` generation plus an Azure OpenAI `gpt-4` endpoint; the win counts (`13` vs `156` out of `169`) come from the chapter's saved screenshot `LLM-Judgment/images/wx-f383bce18bd4.webp`.
