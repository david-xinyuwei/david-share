# Level 5 金标准对齐记录

[English](exemplar-alignment.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

用户选定的历史参考范例为公开仓库 [`Meeting-Agent@f1c72653`](https://github.com/david-xinyuwei/david-share/tree/f1c72653c900dba73cc272ed006dc26add75203f/Agents/Meeting-Agent)。可移植契约包括：单一产品问题、明确的证明条件、可复验实测结果、实测与边界分离的表述、可执行脚本入口，以及证据优先的质量门禁。该范例的双 Agent 实现、浏览器界面、Outlook 交接和会议产物属于其业务领域，本仓库未照搬。

| 槽位 | 范例设置该槽位的原因 | 本仓库对应内容 | 确定性门禁 |
|---|---|---|---|
| S0 | 立即交代范围与实测结论 | 开篇直给外网 `200 → 403` 与私网持续 `200`，紧跟不声称的边界 | 开篇事实与导航检查 |
| S0.5 | 在长文前为读者提供统一入口 | `Purpose` / `目的` 与 `Steps` / `操作步骤` 引导审计、离线测试、生产规划与线上复现 | 首 H2 位于前 80 行内、入口约定、依赖说明与变异检查 |
| S1 | 划清平台责任与客户责任 | 平台与客户两列职责边界表，加收益与代价说明 | 必选表头与双语读者动线门禁 |
| S2 | 将每条能力声明绑定到证据 | 公网基线 200、私网预检 200、公网拦截 403、私网放行 200、恢复后 200 | `connectivity-run.json` 断言 |
| S3 | 展示真实产品界面 | 同批 Foundry 模型、部署类型、状态与加速器界面截图 | 图片 SHA-256 与尺寸校验 |
| S4 | 保证仓库可直接执行 | Bicep 模板、端点探针、带守卫的公网访问切换脚本 | 必选路径检查与单元测试 |
| S5 | 呈现一次完整实测 | 独立非生产账号；五个阶段固定部署、端点、身份与请求体 | 运行合同与场景矩阵 |
| S6 | 只讲理解实测所必需的原理 | DNS 分类、认证响应语义、公网开关控制、客户接入路径与三条常见误解纠偏 | 函数链接、官方 DNS 资料、双语事实台账与退化词门禁 |
| S7 | 将可运行路径放在主 README | 订阅锁定、what-if、部署、私有 IP ACI 预检、关闭并保存原值、公网 `403`、私网 `200`、恢复原值、按条件复测公网 `200` | 有序代码块契约与 CLI 入口测试 |
| S8 | 同时测试拒绝路径与成功路径 | 离线测试说明与 `docs/TESTING.md`；非法 PE/探针变异均执行零 PATCH；证据、规则、读者动线与语言变异均 fail closed | 离线测试契约与变异校验器 |
| S9 | 一键可达兼容性、证据与官方来源 | 兼容性边界、证据分级、自动生成调用记录、UI 哈希、固定文档 commit 与保留资源状态 | 仓库校验器与来源锁 |
| S10 | 每个目录权责明确 | `infra`、`scripts`、`tests`、`evidence`、`images`、`docs` 职责划分 | 标题顺序与路径检查 |

| Meeting-Agent 可移植门禁 | 本仓库应用方式 | 不适用项 |
|---|---|---|
| 双语证据对齐 | 事实台账、命令与图片对等、中文母语审校、2026-09-04 Azure AI Translator 实测回译基线及当前版本数字漂移校验 | 逐句直译或强求段落结构完全一致 |
| 证据完整性 | 原始与派生分离、官方来源锁、图片证据账本、Translator 回执与变异测试 | 会议产物清单与浏览器渲染输出 |
| 公开内容审计 | 专项密钥、标识符、端点与邮箱扫描 | Outlook 防外发审计 |
| 脚本兼容性 | Windows/Linux CI 覆盖 Python 3.11 与 3.13，含编译、单元测试与 Bicep 构建 | Wheel 打包、npm、Playwright 与包依赖审计（本仓库无第三方包与前端界面） |

`READER_ONBOARDING=PASS` 要求中英文入口与全部读者动线变异检查均通过。`AI_NATIVE_CHINESE_AUDIT` 仅在独立的纯中文审校报告零实质问题后登记。

语言审计记录（2026-09-04）：

- `AI_NATIVE_CHINESE_AUDIT=PASS`：独立中文审校，实质问题 `0`。
- `AI_BILINGUAL_SEMANTIC_AUDIT=PASS`：独立事实台账比对，数字漂移 `0`。
- `DETERMINISTIC_BILINGUAL_GATE`：`RUN-014` 校验事实台账、代码块、图片、读者动线、官方术语引入与退化翻译措辞。
- `AZURE_TRANSLATOR_BACK_TRANSLATION=PASS`：Azure AI Translator `TextTranslation/F0/global` 分 2 次 HTTP `200` 调用翻译了 161 个中文段落（10,957 计费字符）；英文↔中文与中文→回译英文数字漂移均为 `0`。Request ID 仅以 SHA-256 摘要保存在 `evidence/translator-back-translation.json`。
