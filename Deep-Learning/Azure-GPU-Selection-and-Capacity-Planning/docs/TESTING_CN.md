# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明本专题目录中的离线检查验证了什么，以及哪些内容未在离线检查中覆盖。

## 检查清单

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 专题离线测试 | `python -m unittest discover -s tests -v` | Python 3.8+（仅标准库） | 三个章节目录与双语 README 均存在，专题 README 引用的核心数字与对应章节原文一致，且全部章节 Python 脚本语法可解析 | Azure GPU 虚拟机在线实测性能或 Azure App Service 部署成功 |
| 第 2 章证据校验与单元测试 | `cd OSS-Model-Capacity-Planning-on-NVIDIA-GPUs && python tools/validate_evidence.py && python -m unittest discover -s tests -v` | Python 3.8+ 且已拉取 Git LFS 对象 | 三次 AIConfigurator 运行的 SHA-256 哈希、Top-N CSV 算术、README 链接及公开边界全部通过 | AIConfigurator 模型预测与在线推理实测的偏差 |

2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：第 2 章单元测试（`python -m unittest discover -s tests`，10 个测试，OK）3 次分别用了 4.95 到 5.32 秒。

## 专题离线测试

```bash
python -m unittest discover -s tests -v
```

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ChapterStructureTests` | 2 | 三个章节目录及中英文 README、专题顶层文档（`README.md`、`README_CN.md`、`docs/TESTING.md`、`docs/TESTING_CN.md`）齐全 |
| `EvidenceParityTests` | 3 | 专题 README 引用的关键数值与入口（`9,860` → `16,309` tok/s、`+65.4%`、`1,777` → `2,235` tok/s、`+25.8%`、`4.75x`、AIConfigurator `0.11.0`、`src/cli_estimator.py`）均原样存在于源章节文件中 |
| `ChapterPythonSyntaxTests` | 1 | 专题与各章节全部 `.py` 脚本均可通过 `ast.parse` 语法解析 |

## 离线测试未覆盖的范围

- 第 1 章的 Azure NC/ND GPU 虚拟机实测需实际开通对应机型并运行 vLLM。
- 第 2 章从头复跑 NVIDIA AIConfigurator `0.11.0` 需安装 `OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/requirements-repro.txt`。
- 第 3 章启动 Streamlit 界面或部署到 Azure App Service 需安装 `streamlit` 并使用 Azure 凭据。
