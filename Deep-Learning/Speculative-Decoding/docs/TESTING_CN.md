# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明仓库中每项离线检查验证什么、CI 运行哪些命令、各个测试类断言什么，以及离线检查未覆盖的范围。

## 五项离线检查

以下命令都在 `Deep-Learning/Speculative-Decoding` 目录运行，仅需 Python 3.10 及以上版本与标准库，不需要 GPU、网络、凭据或模型下载。

| 检查项 | 命令 | 证明什么 | 不证明什么 |
|---|---|---|---|
| 顶层离线测试套件 | `python -m unittest discover -s tests -v` | 纯函数计算、留出集提示 JSONL 的行数与哈希、请求样例哈希、已保存 JSON 汇总与 `README.md` / `README_CN.md` 4 条编号结果的逐项对齐，以及两个实验的报告校验门禁 | 新的 GPU 服务运行、在线训练或重新评分 |
| 推理对比报告门禁 | `python experiments/20260906-qwen38/validate_report.py` | `data/summary.json` 与 `data/groups.json` 重算一致，运行与各阶段耗时及源码哈希与 `evidence/run.json` 一致，README 中 4 个生成块（`DECISION_TABLE`、`RESULT_TABLE`、`LATENCY_TABLE`、`COUNTEREXAMPLE`）与重算结果一致，结果图 SHA-256 与链接有效，已废弃断言与术语未回流，`evidence/files.json` 与全部已发布文件一致 | 全量题集阶段 F（未执行）或统计学非劣效 |
| 推理对比拒绝路径测试 | `python -m unittest discover -s experiments/20260906-qwen38 -p "test_*.py" -v` | 向证据 JSON、源码快照、请求载荷、生成表格、徽章、启动参数、页内锚点、结果图及废弃术语注入缺陷时，每项缺陷都被对应错误拒绝 | 运行时 GPU 行为或引擎 kernel 耗时 |
| 再适配报告门禁 | `python experiments/20260909-drafter-adaptation/validate_report.py` | `data/summary.json` 与 Round 3–6 逐请求记录重算一致，成对 bootstrap 仅在逐字相同的目标回答上运行，训练日志窗口与完整 history 一致，公开 JSON/JSONL/log 不含私有 IP/UUID/路径，README 中生成块（`ADAPTATION_TABLE`、`TRAINING_LOSS`）与 `train_drafter.py` 损失函数摘录一致，`evidence/files.json` 与全部已发布文件一致 | 医疗回答正确率（未评分）或 thinking 模式再适配收益（未验证） |
| 再适配拒绝路径测试 | `python -m unittest discover -s experiments/20260909-drafter-adaptation -p "test_*.py" -v` | 向命中数、vLLM token/吞吐记录、退化筛查结论、Round 5 重复极差、Round 6 逐块增益、thinking 模式空文本检测、私有标识扫描、训练历史与 README 表格注入漂移时均被拒绝 | 随机初始化从零收敛或跨 GPU 迁移效果 |

工作流 `.github/workflows/speculative-decoding-ci.yml` 在 `ubuntu-latest` 与 `windows-latest` 的 Python 3.10 和 3.12 环境下运行上述四项实验检查。

## 顶层离线测试（`tests/test_offline.py`）

```bash
python -m unittest discover -s tests -v
```

预期结尾输出：

```text
Ran 14 tests in <n>s

OK
```

| 测试类 | 测试数 | 断言内容 |
|---|---|---|
| `PureFunctionTests` | 4 | `draft_metrics.py` 中的 `leading_correct_count` 与 `repetition_statistics`（含拒绝 `ngram_size <= 0`）；`experiments/20260906-qwen38/analyze_results.py` 的 UTC `Z` 时间戳解析；`experiments/20260909-drafter-adaptation/analyze_results.py` 的首尾 10% 训练 loss 窗口统计；回答哈希不一致时成对评估拒绝并返回 `NOT_PAIRED` |
| `PublishedDataTests` | 4 | `experiments/20260906-qwen38/evidence/request-examples.json` 覆盖 `humaneval_plus` 与 `math_500` 且每条匹配 `request_sha256`；`eval_prompts_en200.jsonl` 与 `eval_prompts_zh200.jsonl` 各含 200 条非空有效 JSONL 提示且文件 SHA-256 匹配 `split_manifest_{en,zh}.json`；两份已发布的 `data/summary.json` 均与现场离线重算一致 |
| `ReadmeEvidenceParityTests` | 4 | `README.md` 与 `README_CN.md` 4 条编号结果中的每项核心数字（MTP7 与 DFlash 2-7 吞吐、加速比与 TPOT；并发 4、seed 20260908 反例耗时与正常答对比值 `0.8713` 和 `0.9635`；设置 A 与 B 的命中率、联合前缀接受长度与 vLLM 并发 1 吞吐；Round 5 复测增益、Round 6 五块均值与单块最小值 `+2.1%` 及 `20`–`24` 逐字一致数）均与已保存数据重算值一致 |
| `ReportGateIntegrationTests` | 2 | `experiments/20260906-qwen38/validate_report.py` 返回 8 条 `PASS` 规则（`REPORT_GATE=PASS`）；`experiments/20260909-drafter-adaptation/validate_report.py` 返回 9 条 `PASS` 规则（`ADAPTATION_GATE=PASS`） |

## 独立重算汇总

在不改动已发布文件的前提下，将 `experiments/20260906-qwen38/data/summary.json` 重新聚合到独立目录：

```bash
python experiments/20260906-qwen38/analyze_results.py \
  --groups experiments/20260906-qwen38/data/groups.json \
  --output experiments/20260906-qwen38/regenerated
```

将 `experiments/20260906-qwen38/regenerated/summary.json` 与 `experiments/20260906-qwen38/data/summary.json` 逐项比对。

## 离线未覆盖项

- 在 H100 NVL 上启动 vLLM 0.28.0、加载 `Qwen/Qwen3.8-27B` 或 `incoai/Qwen3.8-27B-DFlash2` 及发送实时流式请求（2026-09-15 逐字复现记录见 `experiments/20260906-qwen38/evidence/readme-replay-20260915/`）。
- 对原始模型回答重新运行 EvalPlus 或 Math-Verify 评分器（离线仅核对已保存评分记录，不重新执行答案代码）。
- 目标模型 LoRA 微调与 draft model / selector 继续训练的 GPU 执行（`train_drafter.py` 在 95,830 MiB H100 NVL 上峰值显存约 86 GiB）。
- 使用 `tools/make_readme_figures.py` 重新渲染 PNG 图片（需要 `experiments/20260906-qwen38/requirements-figures.txt` 指定的 Matplotlib 与中文字体）。
