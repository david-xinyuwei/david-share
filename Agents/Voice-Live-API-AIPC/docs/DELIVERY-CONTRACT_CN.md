# 交付契约

[English](DELIVERY-CONTRACT.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

## 参考对齐

参考样例：[`Agents/Meeting-Agent`](https://github.com/david-xinyuwei/david-share/tree/6de8ca0b890a7227143befd4e2daf0b4b5088380/Agents/Meeting-Agent)，固定于提交 `6de8ca0b890a7227143befd4e2daf0b4b5088380`，同时 README 参考布局对齐 `Agents/Foundry-Model-Training-and-Inference`。

本仓库仅参考其阅读动线、证据边界和可执行公开门禁，不照搬其会议纪要流水线、React 界面、托管代理部署或 Outlook 草稿契约。

| 参考槽位 | Voice Live AIPC 实现 | 证据 | 可执行门禁 |
|---|---|---|---|
| 首屏标识 | 六枚事实徽章、作者、双语切换、包含编号问题的目的小节 | `README.md`、`README-CN.md` | `scripts/validate_readmes.py` |
| 真实边界 | 真实云服务与设备执行、调用方自有配置、副作用说明及非声明边界 | README 目的中的能力边界表；`scenario-manifest.json` | `scripts/validate_evidence.py` |
| 产品界面 | 脱敏后的真实应用窗口截图 | `images/voice-live-aipc-ui.png` | `scripts/validate_readmes.py` |
| 责任边界架构 | Azure 语音编排与本机 Windows 工具、外部提供方的分工 | `images/voice-live-aipc-architecture.svg` | `scripts/validate_readmes.py` |
| 可执行资产 | 运行路径与契约位于操作步骤之前 | README 可执行资产表 | 本机链接校验 |
| 实测证据 | 脱敏实测摘要、四张场景截图、六项提供方冒烟检查、发布包自检及明确非声明边界 | `evidence/live-validation.json`、`evidence/scenario-screenshots.json`、`evidence/publication-validation.json` | `scripts/validate_evidence.py` |
| 操作步骤 | 克隆安装、离线门禁、本机配置、实时预检与启动界面，副作用按阶段递增 | README 操作步骤与客户快速开始页 | 双语 README 与客户页校验 |
| 测试与拒绝路径 | 工具注册、一次性确认、重定向 SSRF、可执行文件解析、邮件边界、Graph 缓存 ACL 与原子写入、日志脱敏、打包自检 | `tests/`、`docs/TESTING_CN.md` | 通过 `scripts/pre_delivery_check.py` 运行 `pytest` |
| 公开安全 | 仅占位符配置模板、凭据忽略规则、私密标识扫描 | `.env.example`、`.gitignore`、`PUBLIC-MANIFEST.md` | `scripts/audit_public_content.py` |
| 真实性约束 | 生产工具必须有可执行函数体与真实服务标记，禁止 mock fallback | `src/`、`scenario-manifest.json` | `scripts/demo_code_validator.py` |
| CI 与打包 | 根目录 Windows Python 矩阵测试与 PyInstaller onedir 打包自检 | `../../../.github/workflows/voice-live-aipc-ci.yml` | README 校验脚本与 GitHub Actions |

## 内容台账

| 事实或声明 | 权威位置 | 支撑资产 | 其他位置 |
|---|---|---|---|
| 默认注册 24 个工具；可选生图是第 25 个定义 | README 本机工具面小节 | `tests/test_contracts.py`、`src/tools/` | 其他位置只链接或写验收工具数 |
| Azure 负责语音编排；Windows 本机执行设备工具 | README 架构小节 | 架构 SVG 与源码边界 | 首屏只用一句概括 |
| 实测验证接受 24 个工具并通过六项冒烟检查 | README 实现效果小节 | `evidence/live-validation.json` | 客户页仅保留 24 工具验收条件 |
| 高影响操作必须在后续轮次按原参数精确确认 | README 能力边界与安全说明 | `src/confirmation.py`、`tests/test_confirmation.py` | 安全策略链接到权威实现 |
| 凭据和原始日志不公开 | `PUBLIC-MANIFEST.md` | `.gitignore`、公开内容审计 | README 仅写面向用户的后果 |
| CI 不产生外部副作用 | README 测试与门禁小节 | 工作流文件与确定性门禁 | CONTRIBUTING 仅重复贡献者命令 |

## 声明边界

本仓库展示一套真实、有边界的 Windows 语音代理工作流，不宣称生产认证、服务 SLA、全硬件兼容、外部提供方持续可用或模型质量对比评测结论。
