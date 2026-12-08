# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明仓库里四类检查各自证明了什么、离线单元测试验证了哪些逻辑，以及哪些验证需要真实 GPU 或 Azure OpenAI 端点。

## 四类检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 标准库 | 13 个 Python 脚本全部通过语法解析；9 份训练 YAML 配置具备必需字段；35 个 JSON 文件要么为合法 JSON、要么为格式正确的 Git LFS 指针；JSON 提取、F1 评分、base64 编码和延迟汇总等纯函数行为正确；README 实现效果摘要里的每个数字均可在 `docs/RESULTS.md` 中查到；README 引用的本地图片均存在 | vLLM、LLaMA-Factory 或 Azure OpenAI 服务能否接受请求 |
| 公开仓库资产检查 | `python scripts/validate_public_repo.py` | `pillow`、`jsonschema` 以及已通过 `git lfs pull` 拉取的真实 JSON 文件 | 文本文件中不含敏感特征；README 本地链接有效；Markdown 图片分辨率不低于 800 × 500 px；`data/sample_products.jsonl` 符合 `schemas/product_tag.schema.json` | 推理吞吐或业务标签准确率 |
| Q0 看图冒烟检查 | `python scripts/smoke_openai_vlm.py --base-url http://localhost:8000/v1 --model Qwen/Qwen3-VL-8B-Instruct --image data/sample_images/synthetic_jacket.png` | 已启动的 OpenAI 兼容 VLM 端点、`httpx`、`jsonschema` 及实体 schema JSON | HTTP 200 返回值符合 `product_tag.schema.json` 且提及图片中可见的服饰词（`jacket`、`navy`、`collar`、`sleeve`、`formal` 或 `solid`） | 真实商品类目体系上的字段准确率 |
| 质量、推理与跨模型基准 | `scripts/batch_infer_openai_compatible.py`、`scripts/evaluate_predictions_v2.py`、`scripts/run_openai_vlm_bench.py`、`scripts/benchmark_concurrency.py`、`scripts/bench_gpt_vs_qwen.py` | 单张 H100 级别 GPU（vLLM / SGLang）和（或）Azure OpenAI Responses API 端点及 Fashionpedia 验证集图片 | 所测验证集上的大类准确率、Detail F1、Co-garment F1、P50/P95 延迟与请求吞吐 | 客户私有类目体系下的泛化效果（需在客户自有数据上重测） |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 16 项测试不访问网络、GPU 或 Azure 服务，只依赖 Python 标准库。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ScriptsSyntaxAndCli` | 3 | `scripts/` 下全部 13 个 `.py` 脚本通过 `ast.parse` 且定义顶层函数；Shell 脚本包含合法 shebang；仓库文本文件不含敏感特征 |
| `ConfigsAndSchemas` | 4 | 9 份 YAML 训练配置均包含必需 SFT 字段，受控实验配置均冻结视觉塔与投影层且 `max_samples: 200`；`schemas/`、`configs/` 与 `data/` 下全部 35 个 `.json` 文件均为合法 JSON 或符合 3 行 Git LFS 指针格式；`data/sample_products.jsonl` 含 1 条有效样本且对应图片存在；`data/gpt-vs-qwen/*.examples10.jsonl` 分别包含 7、8、10 行可解析打标 JSON |
| `EvaluationAndParsingHelpers` | 6 | `evaluate_tagging.parse_prediction`、`normalize_list`、`prf` 正确处理裸 JSON、代码块 JSON、夹带前缀文本的 JSON 及空集；`evaluate_predictions_v2.extract_json` 与 `prf` 符合 v2 边界约定；`q0_openai_vlm_smoke.image_to_data_url` 无损编码 `synthetic_jacket.png`；`run_openai_vlm_bench.percentile` 与 `summarize` 正确计算分位延迟、吞吐并统计失败请求；`evaluate_predictions_v2.extract_json` 完整解析 `data/gpt-vs-qwen/*.examples10.jsonl` 全部 25 行输出 |
| `EvidenceParityAndAssets` | 3 | `README.md` 5 条实现效果列表中的每个数字都能在 `docs/RESULTS.md` 中找到；中英文根目录 README 与 `docs/` 成对存在，且中文 docs 同时链回 `../README-CN.md` 和 `../README.md`；`README.md` 与 `README-CN.md` 引用的全部 `images/` 文件存在且具备合法 PNG/JPEG 文件头 |

## 离线测试未覆盖的范围

- **未执行 `git lfs pull` 时的 JSON 实体内容**：在只检出指针的工作树中，35 个 `.json` 文件为 128–131 字节的 Git LFS 指针。`ConfigsAndSchemas` 在此状态下校验指针格式，拉取实体后自动切换为完整 JSON 校验。
- **在线 vLLM、SGLang、LLaMA-Factory 与 Azure OpenAI 调用**：GPU 并发吞吐、CUDA Graph 编译、QLoRA / Full LoRA / Full SFT 训练收敛以及 Azure OpenAI Responses API 延迟，均需具备 [README](../README-CN.md#操作步骤) 中列出的硬件与端点。
- **客户私有类目质量**：[docs/RESULTS_CN.md](RESULTS_CN.md) 中全部质量数字来自 50 张公开 Fashionpedia 验证图，生产上线前必须在客户自有类目与样本分布上重跑验收。
