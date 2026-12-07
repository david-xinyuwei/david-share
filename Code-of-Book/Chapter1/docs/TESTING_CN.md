# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book/Chapter1` 中每项检查证明了什么、如何运行，以及哪些内容无法在离线环境下验证。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | Git LFS 指针解析、MP4 `ftyp` 文件头检测、大小和 SHA-256 不一致报错、命令行退出码（`0`、`1`、`2`）、`GPT-4V视频.mp4` 路径保留，以及 README 数据一致性 | Git LFS 远端存储是否可达，或本地播放器能否解码视频 |
| 本地文件状态检查 | `python examples/inspect_companion_asset.py` | 仅需 Python 3 标准库 | 磁盘上的 `GPT-4V视频.mp4` 是 132 字节的 Git LFS 指针还是 1,583,080 字节的视频文件，以及元数据或摘要是否与本章记录一致 | 视频时长、编解码兼容性或播放效果 |
| 拉取后视频校验 | `python examples/inspect_companion_asset.py --require-hydrated` | 执行 `git lfs pull --include "Code-of-Book/Chapter1/**"` 后运行 Python 3 | `GPT-4V视频.mp4` 不再是 132 字节指针，文件大小等于 `1,583,080` 字节，SHA-256 等于 `ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2`，且包含 MP4 `ftyp` 文件头 | 本地视频播放器是否支持容器内的全部音视频流 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

全部 14 项测试不需要网络、不需要拉取 Git LFS，也不需要第三方 Python 包。测试在 Python 3.13.17（Windows 11）上运行通过；无论磁盘上的 `GPT-4V视频.mp4` 是 132 字节指针还是已拉取的 1,583,080 字节文件，测试都能正常执行。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `ParseLfsPointerTests` | 3 | 正确解析 Git LFS v1 指针的 `version`、`oid`、`size` 字段；包含 `ftyp` 盒子的二进制 MP4 数据返回 `None`；`oid` 格式错误或 `size` 非正整数时抛出 `ValueError` |
| `InspectAssetTests` | 5 | 仓库中的 `GPT-4V视频.mp4` 在 `lfs_pointer` 状态（132 字节、指针 SHA-256、目标 `1,583,080` 字节 / 1.6 MB）或 `hydrated` 状态下均通过校验；模拟的已拉取 MP4 判定为 `hydrated`；字节数或 SHA-256 不匹配时返回 `mismatch`；文件缺失时抛出 `FileNotFoundError` |
| `CliTests` | 3 | 指针文件下默认文本输出和 `--json` 输出以退出码 `0` 结束；指针文件下 `--require-hydrated` 以退出码 `2` 退出并提示拉取命令；匹配期望大小和 SHA-256 的 MP4 文件在 `--require-hydrated` 下以退出码 `0` 通过 |
| `EvidenceParityTests` | 3 | `GPT-4V视频.mp4` 保留书中印刷路径；`README.md` 与 `README-CN.md` 均包含 `GPT-4V视频.mp4`、`132`、`1,583,080`、`1.6`、`2024`、`272` 及 ISBN `978-7-111-76235-5`；`docs/TESTING.md` 与 `docs/TESTING_CN.md` 均链接回 README |

## 离线环境下未测试的内容

- **Git LFS 远端拉取。** 运行 `git lfs pull --include "Code-of-Book/Chapter1/**"` 依赖访问 GitHub LFS 存储，不在 `tests/test_offline.py` 中执行。
- **视频播放与媒体参数。** 当前检出目录中保存的是 132 字节指针文件，因此视频时长、分辨率、帧率和播放器解码未在离线测试中验证。
