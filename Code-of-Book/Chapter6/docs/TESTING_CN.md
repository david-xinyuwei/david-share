# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book/Chapter6` 中每项检查证明了什么、如何运行，以及哪些内容无法在离线环境下验证。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | Git LFS 指针解析、OOXML ZIP 文件头检测、字节数与 SHA-256 不一致报错、命令行退出码（`0`、`1`、`2`）、两份 BikeBee 文件路径保留，以及 README 数据一致性 | Git LFS 远端存储是否可达，或 Word 与 PowerPoint 打开时是否有警告 |
| 本地文件状态检查 | `python examples/inspect_companion_assets.py` | 仅需 Python 3 标准库 | 磁盘上的 `BikeBee - The Ultimate Bike Locking Solution.docx` 与 `BikeBee - The Ultimate Bike Locking Solution.pptx` 是 131 字节和 132 字节的 Git LFS 指针，还是已拉取的 153,088 字节和 3,554,816 字节文件，以及元数据或摘要是否与本章记录一致 | 文档页数、幻灯片页数、版式或 Office 内渲染效果 |
| 拉取后文件校验 | `python examples/inspect_companion_assets.py --require-hydrated` | 执行 `git lfs pull --include "Code-of-Book/Chapter6/**"` 后运行 Python 3 | 两份文件都不再是 Git LFS 指针，字节数分别匹配 `153,088` 与 `3,554,816`（合计 `3,707,904` 字节），SHA-256 摘要匹配记录的 OID，且两份文件均以 `PK\x03\x04` OOXML ZIP 文件头开头 | Microsoft Word 或 PowerPoint 渲染字体、幻灯片或内嵌媒体的实际表现 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

全部 16 项测试不需要网络、不需要拉取 Git LFS，也不需要第三方 Python 包。测试在 Python 3.13.17（Windows 11）上运行通过；无论磁盘上的两份 BikeBee 文件仍是 131 字节和 132 字节的指针，还是已拉取为 153,088 字节和 3,554,816 字节的完整文档，测试都能通过。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `ParseLfsPointerTests` | 4 | 正确解析 Git LFS v1 指针的 `version`、`oid`、`size` 字段；OOXML ZIP 二进制字节（`PK\x03\x04`）返回 `None` 且通过 `has_zip_header`；非法 `oid`、非正整数 `size` 以及未知 `version` 均抛出 `ValueError` |
| `InspectAssetTests` | 6 | 仓库中的两份 BikeBee 文件在 `lfs_pointer` 状态（131 字节和 132 字节、指针 SHA-256、目标大小 `153,088` 字节与 `3,554,816` 字节、合计 `3,707,904` 字节 / 3.7 MB）或 `hydrated` 状态下均通过校验；MB 格式化输出 `0.15 MB`、`3.6 MB` 与 `3.7 MB`；模拟已拉取的 OOXML 文件返回 `hydrated`；字节数或 SHA-256 不匹配时返回 `mismatch`；文件缺失时抛出 `FileNotFoundError` |
| `CliTests` | 3 | 指针目录下默认文本输出与 `--json` 输出均以退出码 `0` 结束；指针目录下 `--require-hydrated` 以退出码 `2` 退出并在 `stderr` 打印拉取命令；两份匹配的模拟 OOXML 文件返回 `hydrated_count=2` 且输出 `OOXML ZIP header: yes` |
| `EvidenceParityTests` | 3 | `BikeBee - The Ultimate Bike Locking Solution.docx` 与 `BikeBee - The Ultimate Bike Locking Solution.pptx` 保留书中印刷路径；`README.md` 与 `README-CN.md` 均包含两份文件名、`131`、`132`、`263`、`153,088`、`0.15`、`3,554,816`、`3.6`、`3,707,904`、`3.7`、`2024`、`272` 及 ISBN `978-7-111-76235-5`；`docs/TESTING.md` 与 `docs/TESTING_CN.md` 均链接回 README |

## 离线环境下未测试的内容

- **Git LFS 远端拉取。** 运行 `git lfs pull --include "Code-of-Book/Chapter6/**"` 依赖访问 GitHub LFS 存储，不在 `tests/test_offline.py` 中执行。
- **文档与幻灯片内容。** 2026 年 12 月 8 日核验的当前检出目录仅包含 131 字节和 132 字节的 Git LFS 指针，因此正文内容、页数、幻灯片页数、版式与 Office 渲染未在离线测试中验证。
