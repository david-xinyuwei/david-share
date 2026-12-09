# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明本目录每项离线 CI 检查与测试套件证明了什么、如何在无 GPU 与离线环境下运行它们，以及哪些范围不在离线验证之内。MI300X 逐次尝试日志与当前验证状态总表见 [VALIDATION_CN.md](../VALIDATION_CN.md)。

## 四项离线 CI 检查

GitHub Actions 工作流 `.github/workflows/large-moe-precision-guide-ci.yml` 在 `ubuntu-latest` 和 `windows-latest` 上使用 Node.js 22 运行以下四条命令（无 npm 依赖；需要通过 Git LFS 拉取 `data/` 下的 JSON 文件）：

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 元数据复算 | `node tools/inspect.mjs` | Node.js 20+、`data/model-evidence.json` | 6 个固定版本的张量字节、GB 与 GiB 可从逐 dtype 元素计数无误复算，且保留源数据异常（Nemotron BF16 的 `metadata_total_matches=false`） | 峰值显存、完整下载大小或 GPU 实际运行 |
| 逐张量文件头普查 | `node tools/census.mjs --table` | Node.js 20+、`data/tensor-census/*.json`、`data/model-evidence.json` | Nemotron 与 Inkling BF16 快照的全部 safetensors 文件头均归入已知组件、未分类模式为 0，且总字节与 API 复算值逐字节相等 | 计算 dtype、内核选择或运行时缓存精度 |
| 每卡权重预算 | `node tools/budget.mjs --table` | Node.js 20+、`data/deployment-budget.json`、`data/tensor-census/*.json` | 按实测张量字节与发布方卡数算出的每卡平均权重及扣除权重后的 HBM 余量在算术上一致 | 可用上下文长度、并发能力或并行拓扑支持 |
| 离线测试套件 | `node --test tests/inspect.test.mjs tests/census.test.mjs tests/mi300x.test.mjs tests/mxfp4.test.mjs` | Node.js 20+、已拉取 LFS 的 `data/` 文件，以及 README 链接的三个相关背景目录 | 下文全部 24 项断言通过：矩阵结构、双语引用与相对链接对齐、表格版式守卫、普查一致性、MI300X BF16 / MXFP4 / 五布局 / RCCL 证据一致与图源哈希 | 在线推理、回答质量回归、长上下文或全新 VM 回放 |

## 离线测试套件

在 `Deep-Learning/Large-MoE-Precision-and-Deployment-Guide` 目录执行全部四套测试：

```bash
node --test tests/inspect.test.mjs tests/census.test.mjs tests/mi300x.test.mjs tests/mxfp4.test.mjs
```

24 项测试不发起网络请求，不需要 GPU，直接读取已保存快照、公开投影记录、SVG/PNG 图形与 Markdown 页面进行核对。2026-12-09 在一台 Windows 虚拟机上用 Node.js 24.19.0 实测：四项 CI 检查（README 第 1 步）3 次分别用了 2.10 到 2.16 秒。

| 测试文件 | 数量 | 断言内容 |
|---|---:|---|
| `tests/inspect.test.mjs` | 9 | 覆盖全部 6 个原厂 BF16/NVFP4 版本与 3 个伙伴 FP8 版本；校验三张完整 25 行四列组件精度表的双语引用标记一致、相对链接与图片路径可解析、拓扑 SVG 与源文件哈希一致；执行 2026-11-02 表格版式守卫（两版 README 中全部 6 张对比表保持完整列数，不允许 `<br>` 切断 `<code>` 标识、空 `<code>` 标签或两列堆叠表）；检查打包 U8 字节计算、6 组张量负载、保留 Muse HTTP 401、Nemotron 路由排除与 NVFP4/FP8 专家规则、未知 dtype 拒收、在线刷新清空旧配置核验以及 HTTP 错误不静默回退旧快照 |
| `tests/census.test.mjs` | 4 | 校验两份 BF16 safetensors 文件头普查（`nemotron3ultra_bf16_77df655d.json`、`inkling_bf16_828496ee.json`）与 API 复算字节逐字节相等且无未分类张量模式；核对关键组件 dtype 与张量数（Nemotron 48 个 F32 路由校正偏置、49,152 个路由专家张量；Inkling 128 个融合专家张量、`[2, 6144, 6144]` 共享专家、264 个短卷积核与 128 个 F32 标量）；拒绝未分类组件或被篡改的总量 |
| `tests/mi300x.test.mjs` | 9 | 从公开投影逐条重算全部 4 组五布局运行（Muse 2026-11-03、Qwen 初轮与 3,810 条请求恢复轮、Muse 2026-11-04 网站可选策略 2,286 条请求）的请求计数、结束原因、TTFT/E2E 中位数与 P95、解码中位数、分轮吞吐、单位成本、双节点资源统计、布局对比、跨机 InfiniBand 速率、单 token 时间账与 README 表格一致；校验 `data/mi300x-run/summary.json` 溯源与私密标识脱敏；核对第 2 轮速度探针表值与单位、Nemotron 与 Inkling 引述数字、Muse v0.33.0 通过数字、越界宣称守卫、跨机 RCCL 探针（`2.4 ms`、`52.4 GB/s`、`NCCL_NET_GDR_LEVEL=0`、默认 RDMA `PROBE_EXIT=124`）以及并行布局图 SVG/PNG 与 Azure 图标 SHA-256 |
| `tests/mxfp4.test.mjs` | 2 | 校验第 3 轮 `data/mi300x-mxfp4/summary.json` 可溯源至 `lightseekorg/Inkling-MXFP4` 与在线量化 Nemotron BF16 的 `launch.json`、`first_response.json`、`08_perf.json` 与服务日志（两者均使用 `EMULATION` / `OCP_MXQuantizationEmulationTritonExperts`），无私密标识残留；核对两版 README 精确引述全部 MXFP4 数字、保留 Muse 两次拒绝原文（`got quantization 'online'`、`requires the AITER_MXFP4_MXFP4 backend`）且将 Muse MXFP4 标为失败，NVFP4 单专家探针仅限定在 `VALIDATION.md` / `VALIDATION_CN.md` 内 |

## 在线刷新公开元数据（不在离线 CI 中执行）

```bash
node tools/inspect.mjs --live
```

该可选命令调用公开 Hugging Face 模型 API 读取 6 个模型 ID 的最新元数据，不下载权重也不需要凭据。若任一请求失败则非零退出，不会回退复用旧快照；若 revision 变化，会清空旧量化配置核验记录。

## 本测试不覆盖的范围

- **GPU 实机执行与全新 VM 回放：** 离线测试核对已保存投影与图表，不替代在全新 Azure `Standard_ND96isr_MI300X_v5` 上执行 vLLM 启动或端到端回放 `scripts/mi300x/`。
- **未运行的精度路径：** 3 个伙伴 FP8 版本与全模型原厂 NVFP4 权重未在本项目中加载到任何 GPU。
- **生产验收：** 业务任务准确率、MXFP4 相对 BF16 的质量回归、真实 32K 长上下文输入、Muse 多模态输入、GPU Direct RDMA 调优与自动 Spot 驱逐恢复均未验证；详见 [VALIDATION_CN.md](../VALIDATION_CN.md#当前验证状态)。
