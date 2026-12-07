# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page lists each check in the repository, the command to run it, what each offline test class asserts, and what is not tested offline.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | repository layout and chapter folders are intact; all `.py` files and notebook code cells parse cleanly with `ast`; pure functions extracted from `scripts/embedded_grpo_train.py` and `scripts/embedded_infer.py` format prompts, extract C code, and compute format rewards as documented; the Part 4 GRPO and BF16/FP16 worked examples reproduce; saved notebook outputs and README Results numbers match the source files | GPU training convergence, compiler execution, or Hugging Face downloads |
| Quick embedded GRPO smoke run | `cd scripts && ./run_train.sh test` | Linux, 1 NVIDIA H100 or A100 (80 GB recommended), CUDA, `clang`, `cppcheck`, `arm-none-eabi-gcc`, packages in `requirements.txt`, Hugging Face access | `Qwen/Qwen2.5-Coder-7B` loads with Unsloth and runs 10 GRPO steps with format and syntax rewards | accuracy on external STM32 codebases |
| Embedded inference syntax check | `python scripts/embedded_infer.py --model_dir outputs_embedded/embedded_coder_final --task "Initialize GPIO PA5 as output for LED"` | trained checkpoint from the step above and `clang` | the merged checkpoint generates C code and passes `clang -fsyntax-only` against `STM32_STUB_HEADERS` | hardware execution or full `arm-none-eabi-gcc` linking |
| Budget Forcing notebook | run cells in [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](../Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) | Linux, 1 NVIDIA A100 40 GB (or larger), `flash_attn`, `vllm`, `trl`, Hugging Face access | LoRA SFT on `simplescaling/s1K_tokenized` completes and vLLM intercepts stop tokens with `"Wait"` | accuracy improvement when the base model holds an incorrect answer |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 19 tests call no GPU, compiler, network, or cloud service. They use only the Python standard library.

| Test class | Tests | What it asserts |
|---|---|---|
| `RepositoryStructureTests` | 3 | root README pair, `requirements.txt`, and all four `docs/` pages exist and are non-empty; both merged chapter folders (`BF16-FP16-RL/` and `Budget-Forcing-Inference/`) keep all original files; all three root scripts under `scripts/` and all local `<img>` paths in `README.md` exist |
| `ScriptSyntaxAndAstTests` | 4 | every `.py` file under the project parses with `ast.parse`; `scripts/embedded_grpo_train.py` defines all 15 expected functions, 8 `EMBEDDED_TASKS`, and `GPIO_PIN_RESET` / `GPIO_PIN_SET` in `STM32_STUB_HEADERS`; `scripts/embedded_infer.py` defines `chat_template`, `extract_code`, `main`, `--model_dir`, and `--task`; `scripts/run_train.sh` defines all 5 modes (`test`, `sft`, `grpo`, `full`, `full_compile`) and both `requirements.txt` files list expected packages |
| `PureFunctionBehaviorTests` | 4 | `extract_code` extracts code from `<code>` tags, fenced C blocks, and plain C snippets; `reward_format` returns `[4.0, 1.0, 2.0, 0.0]` on complete, short think-only, long think-only fallback (`len > 20`), and empty completions; `build_messages` and `embedded_infer.chat_template` produce the expected role markers; the Part 4 GRPO relative-advantage example (`0.625`, `0.148`, `[-0.169, 1.182, -1.519, 0.507]`) and the `BF16-FP16-RL` logit-rounding example (`[10.231, 10.237, 10.225]`, both 128-step collapse of `10.231`/`10.237` and true IEEE 754 BF16 collapse to `10.25`) reproduce numerically |
| `NotebookArtifactTests` | 3 | the `Budget-Forcing-Inference` notebook is valid JSON with 7 cells whose non-magic Python cells parse with `ast.parse`; Cell 5 saved outputs record `NVIDIA A100-SXM4-40GB`, `1,000` examples, `155` steps, `40,370,176` trainable parameters, `170.49 minutes`, `37.047 GB` (`93.655 %`) peak memory, and loss `0.458100` / `0.484100`; Cell 7 saved outputs record `v0.7.2`, `Qwen/Qwen2.5-7B-Instruct`, `14.2487 GB` weights, `16.91GiB` KV cache, `41.35 seconds` init, `"How many r in raspberry?"`, and at least two `"Wait,"` continuations |
| `EvidenceParityTests` | 5 | the key numbers cited in Results 1 to 4 appear verbatim in `docs/EXPLANATION.md` and `BF16-FP16-RL/README.md`; both `README.md` and `README-CN.md` have 5 numbered questions and 5 numbered results; every multi-digit or decimal number in the `README.md` Results list appears in the project's source files |

## What is not tested offline

- **Live GPU training and inference.** `scripts/embedded_grpo_train.py`, `scripts/embedded_infer.py`, the inline `Qwen3-4B` / `Phi-4` / `Gemma 3 270M` code in `docs/EXPLANATION.md`, and the `Budget-Forcing-Inference` notebook require CUDA GPUs (`40–80 GB` VRAM) and external model weights from Hugging Face.
- **Compiler invocation.** `check_syntax`, `check_compile`, and `run_cppcheck` invoke external Linux binaries (`clang`, `arm-none-eabi-gcc`, `cppcheck`) that are not run during `unittest`.
- **Known script and notebook discrepancies left unchanged.** `scripts/run_train.sh` passes `--no-use_syntax_only` in `full_compile` mode, whereas `scripts/embedded_grpo_train.py` defines `--use_syntax_only` with `action="store_true"`; in the `Budget-Forcing-Inference` notebook, Cell 7 source targets `microsoft/phi-4` while its saved output comes from `Qwen/Qwen2.5-7B-Instruct`. Both files are kept untouched and documented in [`README.md`](../README.md).
