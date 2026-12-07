# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../readme.md)

本页说明本专题目录里每项离线检查证明了什么、用什么命令运行、每个测试类断言什么，以及哪些内容在没有在线 Azure MI300X GPU 时无法验证。

## 三项离线检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 专题根目录离线测试 | `python -m unittest discover -s tests -v` | 只要 Python 3.10+ 标准库 | 根目录双语入口结构（`readme.md` 与 `README-CN.md`）、4 个问题与 4 个结果的对应关系、3 个并入章节及 `docs/` 双语页完整存在、根目录“实现效果”里每个决定性数字与 `docs/GUIDE.md` 和章节原始证据一致、指南核心命令未丢失、所有相对链接和引用的章节脚本存在 | 在线 Azure ND MI300X v5 部署、外部镜像可用性或实机 GPU 吞吐 |
| 第 2 章离线校验套件（MiMo-V2.5-Pro 优化与 RCCL） | `cd LLM-Inference-Optimization-on-Azure-GPU-VMs && python -m unittest discover -s tests -v && python tools/build_evidence.py --check && python tools/build_readme.py --check && python tools/draw_diagrams.py --check && python tools/check_repo.py && python tools/render_launch.py --list` | Python 3.10+（Linux/macOS 会额外跑 5 项 bash 语法与封装检查，Windows 上跳过这 5 项） | 原始日志投影解析、证据清单 SHA-256 完整性、指标重算、启动 profile 渲染与消融开关、架构图台账哈希、双语数字一致以及第 2 章公开脱敏守卫 | 实机 GPU 推理、长期稳定性或重打包容器的 GPU 执行 |
| 第 3 章离线校验套件（宿主机驱动 AllReduce 回归） | `cd MI300X-ROCm-Host-Driver-AllReduce-Regression && python tools/verify_case.py --check && python -m unittest discover -s tests -v` | 只要 Python 3.10+ 标准库（Linux 上额外执行 `bash -n scripts/*.sh` 与 `bash scripts/run_container.sh --help`） | 12 轮原生运行、264 条分阶段测量、44 行前后对照表、驱动隔离诊断、内核启动症状计数、SHA-256 证据清单、双语生成表和第 3 章脱敏守卫全部一致 | 物理宿主机 GIM/固件状态、单退驱动恢复或另一台 VM 的实时 AllReduce 带宽 |

## 专题根目录离线测试

```bash
python -m unittest discover -s tests -v
```

这 15 个测试不调用任何云接口、不启动容器，也不需要 GPU。它们直接读取根目录中英文页面、`docs/` 下的迁移指南，以及三个章节目录中的 JSON、CSV 与原始文本证据。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TopicStructureTests` | 4 | `readme.md`、`README-CN.md`、`docs/GUIDE.md`、`docs/GUIDE_CN.md`、`docs/TESTING.md` 与 `docs/TESTING_CN.md` 存在且文件名和回链正确；3 个并入章节均具备中英文 README；所需章节证据文件与关联目录 `Large-MoE-Precision-and-Deployment-Guide` 存在；中英文入口各有 4 个编号问题且与 4 个带页内锚点的结果一一对应 |
| `GuideEvidenceParityTests` | 3 | 结果 1 的每个决定性数字（`2771.4`、`2031.1`、`2351.2`、`1652.3`、`3554.4601`、`5428.2653`、`1.4027`、`6.52`）原样出现在 `docs/GUIDE.md`、`docs/GUIDE_CN.md` 及双语入口；指南核心部署与压测命令完整保留；结果 2 对比数字（`+24%`、`+39%`、`480.9`、`316.8`、`52%`、`4,574`、`4,176`、`10%`、`1,536`、`1,128`、`36%`）与第 1 章一致 |
| `OptimizationEvidenceParityTests` | 3 | 结果 3 的 64K A/B 数字（`743` → `934`、`+25.65%`）直接由 `ab-64k-bs16.json` 原始采样点重算并与 `measurements.json` 一致；调优 fused-MoE 阶段增量（`16,716` → `20,781`、`+24.32%`；`2,209` → `2,487`、`+12.56%`）与 `measurements.json` 一致；双节点 RCCL 均值及 16 GiB 带宽（`354.57`、`361.31`、`359.24`、`364.28`）与原始 `all_reduce_perf` 日志一致 |
| `HostDriverRegressionParityTests` | 3 | 结果 4 的 1 GiB out-of-place 原生 AllReduce 数字（`314.60` → `41.78`、`86.72%`；`314.81` → `41.74`、`86.74%`）及轮次统计（`12` 轮、`264` 条测量、`44` 行 CSV、`all_data_validation_passed=True`）与 `comparison.csv` 和 `native-summary.json` 一致；加载驱动版本（`6.12.12`、`6.16.13`）及容器对照/隔离值（`321.67`、`37.44`）与 `native-summary.json` 一致；内核症状计数（`0/0/0` 对 `4/4/8`）与 `kernel-symptom-counts.json` 一致 |
| `HubLinksAndCommandsTests` | 2 | `readme.md`、`README-CN.md` 和 `docs/*.md` 中所有相对 Markdown 链接与 `<img>` 路径都指向真实存在的文件或目录；`操作步骤` / `Steps` 中引用的每个章节脚本都在磁盘上存在 |

## 章节 CI 工作流

两个 GitHub Actions 工作流在 `ubuntu-latest` 与 `windows-latest`（Python 3.10 与 3.12）上验证两个包含代码的章节目录：

- [`.github/workflows/llm-inference-optimization-ci.yml`](../../../.github/workflows/llm-inference-optimization-ci.yml) 在 `LLM-Inference-Optimization-on-Azure-GPU-VMs/` 下执行 `compileall`、110 项单元测试（Windows 跳过 5 项 Linux/macOS bash 检查）、证据/README/架构图一致性检查、公开内容审计以及 `render_launch.py --list`。
- [`.github/workflows/mi300x-host-driver-regression-ci.yml`](../../../.github/workflows/mi300x-host-driver-regression-ci.yml) 在 `MI300X-ROCm-Host-Driver-AllReduce-Regression/` 下执行 `verify_case.py --check`、17 项单元测试、Shell 语法检查和幂等重生成检查。

## 离线测试覆盖不到的内容

- 开通 Azure `Standard_ND96isr_MI300X_v5` 虚拟机、配置 8 盘 NVMe RAID0 或拉取外部 ROCm 容器镜像（`rocm/sgl-dev`、`rocm/vllm-dev`）。
- 在真机 GPU 上运行 DeepSeek R1 671B、Qwen3-235B-A22B、Qwen 2.5 72B、Qwen 2.5 VL 7B 或 MiMo-V2.5-Pro 的在线 SGLang、vLLM、EvalScope 压测。
- 在实机节点上复现 AMDGPU `6.12.12` → `6.16.13` 内核驱动升级、重启或单退驱动恢复。
- `MI300X-vs-H200-Inference-Benchmark/` 引用的第三方公开数据（仅与该章 Markdown 核对，不重新联网抓取外部站点）。
