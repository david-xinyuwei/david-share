# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, what the offline test suite asserts, how the numbers in the README were measured, and what was not tested.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python standard library only | folder and chapter integrity, syntax of all 8 Python scripts, pinned `api-version=2024-10-21` in root benchmarks, IQR outlier-removal and percentile math, chapter request-builder layout and error exits, valid JSON or Git LFS pointer structure under `data/`, and parity between README numbers and the evidence pages | that Azure accepts live requests or that LFS payloads were downloaded locally |
| Fireworks vs Azure Native serverless benchmark | `python scripts/fw_vs_native_benchmark_v2.py --endpoint <url> --api-key <key> --iterations 10 --deployments fw-kimi-k25 kimi-k25-native --output data/my_benchmark.json` | Azure subscription with `Fireworks.EnableDeploy`, deployed serverless models, `openai` package | live TTFT, total latency, all-token TPS (including `reasoning_content`) and content-only TPS after 2 warmup requests and IQR outlier filtering | PTU performance, production SLA, or accuracy |
| BYOW upload and deployment check | `azd ai models custom create ...` followed by `az cognitiveservices account deployment create ...` | Azure subscription, `azd` v1.23.13+, `az` CLI, cleaned full-weight safetensors directory, Fireworks PTU quota | custom full-weight upload, registration validation, and whether `GlobalProvisionedManaged` PTU quota permits deployment | custom model inference throughput when PTU quota is 0 |
| `FW-GLM-5.1` prompt-cache checks | `python scripts/cache_probe.py`, `scripts/verify_glm51_request_parameters.py`, and `scripts/companion_multiturn_loadtest.py` inside [Fireworks-GLM51-Prompt-Cache-on-Azure/](../Fireworks-GLM51-Prompt-Cache-on-Azure/) | Azure AI Foundry `FW-GLM-5.1` deployment, Microsoft Entra token or API key, `aiohttp`, `datasets`, `huggingface_hub` | exact-prefix cache reuse, header/body parameter acceptance (`x-session-affinity`, `prompt_cache_key`, `prompt_cache_isolation_key`), and streaming server TTFT under multi-turn or diverse prompts | custom full-weight PTU cache hit rate or customer production traffic replay |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

Expected ending:

```text
Ran 23 tests in <n>s

OK
```

The 23 tests make no Azure or network calls and install no third-party packages. They inspect the real repository scripts, data files, images, and evidence documents directly.

| Test class | Tests | What it asserts |
|---|---|---|
| `ProjectStructureTests` | 5 | root README files keep exact names `README.md` and `README-CN.md` and cross-link; `docs/RESULTS.md`, `docs/RESULTS_CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` exist and link back to the root README; the merged chapter folder `Fireworks-GLM51-Prompt-Cache-on-Azure/` keeps its READMEs, 6 scripts, and 7 data files; all 5 PNG images carry a valid PNG signature; `requirements.txt` files list the expected dependencies |
| `ScriptSyntaxAndContractTests` | 5 | all 8 Python scripts (2 root + 6 chapter) parse cleanly with `ast.parse`; both root benchmark scripts pin `api_version="2024-10-21"` on `AzureOpenAI`; `TEST_PROMPTS` defines 5 user prompts and `DEPLOYMENTS` lists the 5 `fw-*` and 3 `*-native` deployments; `fw_vs_native_benchmark_v2.py` defines `benchmark_single`, `remove_outliers_iqr`, `warmup`, `run_benchmark`, and `main` with `reasoning_content` capture; `tests/test_offline.py` imports Python standard-library modules only |
| `PureLogicExecutionTests` | 6 | `remove_outliers_iqr` extracted from `scripts/fw_vs_native_benchmark_v2.py` leaves lists shorter than 4 unchanged, removes an extreme spike while preserving normal values, and preserves constant lists; `percentile` extracted from `Fireworks-GLM51-Prompt-Cache-on-Azure/scripts/loadtest_fireworks.py` matches linear interpolation; `cache_friendly_request_example.py` builds the expected URL, `x-session-affinity` header, `prompt_cache_key`, stable system prefix, volatile user tail, and exits on missing endpoint or credentials; `cache_probe.py` and `verify_glm51_request_parameters.py` enforce auth headers and construct stable-prefix test cases |
| `DataAndLfsGracefulTests` | 3 | all 6 JSON files under `data/` and 7 JSON files under `Fireworks-GLM51-Prompt-Cache-on-Azure/data/` exist and are either valid Git LFS pointers (`version`, 64-hex `oid sha256`, positive `size`) or valid JSON matching the expected top-level schema; every LFS pointer declares a non-zero payload larger than 100 bytes |
| `EvidenceParityTests` | 4 | every key benchmark, BYOW, pricing, and PTU number in `README.md` and `README-CN.md` appears verbatim in `docs/RESULTS.md` and `docs/RESULTS_CN.md`; every `FW-GLM-5.1` prompt-cache metric in the root READMEs appears verbatim in `Fireworks-GLM51-Prompt-Cache-on-Azure/README.md` and `README-CN.md`; moved `docs/RESULTS*.md` pages retain all original main sections and images; declared offline test counts match the 23 tests discovered by `unittest` |

## How the README numbers were measured

- **Serverless FW vs Azure Native benchmarks (2026-04-03, East US 2).** Measured with `scripts/fw_vs_native_benchmark_v2.py` on `DataZoneStandard` (Fireworks) and `GlobalStandard` (Azure Native) deployments using `api-version=2024-10-21`, `max_tokens=512`, `stream=True`, 10 iterations across 5 prompts (50 requests per deployment), 2 warmup requests, `reasoning_content` capture, and IQR outlier removal (`factor=1.5`), leaving N = 39 to 50 valid samples per deployment. Full tables and caveats are in [docs/RESULTS.md](RESULTS.md#7-fw-vs-azure-native-inference-performance-benchmark).
- **BYOW upload and registration (2026-04-01, East US 2).** Measured with `azd` v1.23.13 (`azd ai models custom create`) on 27.5 GB of cleaned `Qwen/Qwen3-14B` safetensors (8 weight shards). Deployment via `az cognitiveservices account deployment create` with `FireworksCustom` and `GlobalProvisionedManaged` capacity 80 failed with `InsufficientQuota` against available capacity 0. Full logs are in [docs/RESULTS.md](RESULTS.md#4-byow-hands-on-validation-full-operation-record).
- **`FW-GLM-5.1` prompt-cache benchmarks (2026-06-23).** Measured on catalog `FW-GLM-5.1` (`DataZoneStandard` PAYGO, 400k TPM / 400 RPM) across 6 groups × 8 sessions × 8 turns = 384 streaming requests (1 complete repeat), 64 Hugging Face UltraChat streaming prompts, a 64-concurrency non-streaming smoke run, and an 8-case exact-prefix probe. Full methodology and tables are in [Fireworks-GLM51-Prompt-Cache-on-Azure/README.md](../Fireworks-GLM51-Prompt-Cache-on-Azure/README.md).

## What is not tested

- **Git LFS JSON payloads offline.** In a sparse or pointer-only checkout, the 13 JSON files under `data/` and `Fireworks-GLM51-Prompt-Cache-on-Azure/data/` are Git LFS pointer files. `tests/test_offline.py` validates pointer syntax and non-zero size when pointers are present, and validates full JSON schema when LFS objects are pulled.
- **Live Fireworks PTU inference and BYOW serving.** PTU quota was 0 on 2026-04-01, so BYOW deployment inference and catalog PTU throughput were not measured.
- **Catalog models added after launch.** `FW-Kimi-K2.6`, `FW-Qwen3.5-122B-A10B`, `FW-Qwen3.5-397B-A17B`, `FW-GLM-4.7`, `FW-Kimi-K2-Instruct-0905`, `FW-Kimi-K2-Thinking`, and `FW-DeepSeek-v3.1` were not benchmarked.
- **Answer quality and production SLA.** Both the root benchmark scripts and the GLM-5.1 companion harness measure latency, throughput, and cache-hit mechanics rather than output accuracy.
