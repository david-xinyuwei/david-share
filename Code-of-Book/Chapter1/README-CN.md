# 第 1 章 认识大语言模型：配套视频与 Git LFS 资源检查

[![图书：机械工业出版社 2024](https://img.shields.io/badge/%E5%9B%BE%E4%B9%A6-%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202024-0078D4)](#目的)
[![资源：1 个 Git LFS 视频（1.6 MB）](https://img.shields.io/badge/%E8%B5%84%E6%BA%90-1%20%E4%B8%AA%20Git%20LFS%20%E8%A7%86%E9%A2%91%201.6%20MB-0078D4)](#实现效果)
[![离线测试：14 项 unittest](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-14%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)
[![许可证：MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

作者：魏新宇 · [English](README.md)

## 目的

本目录存放《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》（魏新宇、白雪冰、周博洋编著，机械工业出版社，2024 年 9 月，272 页，ISBN `978-7-111-76235-5`；出版方简介见[豆瓣页面](https://book.douban.com/subject/37196036/)）第 1 章“认识大语言模型”的配套文件。全书共 7 章，其中 6 章配有文件，第 2 章没有配套文件。由于第 1 章的视频存放在 Git LFS 中，克隆仓库后若未执行 `git lfs pull`，磁盘上只有 132 字节的文本指针，视频播放器无法打开。本目录回答两个问题：

1. 第 1 章包含哪些配套文件，在仓库中如何存储？
2. 如何在离线状态下核实磁盘上的 `GPT-4V视频.mp4` 是 Git LFS 指针，还是已经拉取下来的完整视频？

两个问题的答案在[实现效果](#实现效果)。要拉取视频并运行本地检查，按[操作步骤](#操作步骤)操作。离线测试的检查范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

开始之前要知道三点：该书出版于 2024 年 9 月，本目录首次提交于 2024 年 9 月 1 日（[`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a)，在标签 [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1) 保留的早期历史中），当前分支历史从 2026 年 6 月 15 日的 `0f9ffd4b` 开始；配套文件名 `GPT-4V视频.mp4` 与书中印刷路径一致，保持不变；2026 年 12 月 8 日核验的当前检出目录里仅包含 132 字节的 Git LFS 指针，未拉取视频本体，因此视频时长、分辨率、编码格式和画面内容未在本页记录。

## 实现效果

按工作的先后顺序，两个结果：

1. [第 1 章包含 1 个由 Git LFS 托管的配套视频](#结果-1第-1-章包含-1-个由-git-lfs-托管的配套视频)：共 1 个媒体文件（`GPT-4V视频.mp4`），由 Git LFS 托管，目标体积 1,583,080 字节（1.6 MB）。
2. [离线脚本可区分 132 字节指针与 1,583,080 字节视频](#结果-2离线脚本可区分-132-字节指针与-1583080-字节视频)：`examples/inspect_companion_asset.py` 可离线校验 132 字节指针与拉取后文件的摘要，配有 14 项 `unittest` 测试。

数据来源：书目信息来自上级索引 [../README_CN.md](../README_CN.md) 与出版方[豆瓣页面](https://book.douban.com/subject/37196036/)；Git LFS 追踪规则来自 [../../.gitattributes](../../.gitattributes)（`*.mp4 filter=lfs`）；指针字节数与 SHA-256 摘要来自 2026 年 12 月 8 日直接读取 [`GPT-4V视频.mp4`](GPT-4V%E8%A7%86%E9%A2%91.mp4) 以及运行 [`examples/inspect_companion_asset.py`](examples/inspect_companion_asset.py) 和 [`tests/test_offline.py`](tests/test_offline.py)（测试范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。

### 结果 1：第 1 章包含 1 个由 Git LFS 托管的配套视频

| 文件 | 内容 | 大小 |
|---|---|---|
| [`GPT-4V视频.mp4`](GPT-4V%E8%A7%86%E9%A2%91.mp4) | GPT-4V 演示视频 | 1,583,080 字节（1.6 MB），存放在 Git LFS |

仓库根目录的 [../../.gitattributes](../../.gitattributes) 将所有 `*.mp4` 文件纳入 Git LFS 管理（`filter=lfs diff=lfs merge=lfs -text`）。执行 `git lfs pull` 之前，磁盘上的 [`GPT-4V视频.mp4`](GPT-4V%E8%A7%86%E9%A2%91.mp4) 是一个 132 字节的 UTF-8 Git LFS v1 指针文件（`https://git-lfs.github.com/spec/v1`，指针自身 SHA-256 为 `172f9f4e7f5574b9592dbe7e988269493887414442015a11d5606d83af2dfad7`），指向目标 SHA-256 `ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2`、目标大小 1,583,080 字节（1.6 MB）的视频本体。局限：2026 年 12 月 8 日的离线核验未拉取二进制视频本体，因此视频时长、分辨率、编码格式与画面内容未记录。

### 结果 2：离线脚本可区分 132 字节指针与 1,583,080 字节视频

2026 年 12 月 8 日对工作树中的指针文件运行 [`examples/inspect_companion_asset.py`](examples/inspect_companion_asset.py)，退出码为 0，输出如下：

```text
File: GPT-4V视频.mp4
Status: lfs_pointer
Disk size: 132 bytes
Disk SHA-256: 172f9f4e7f5574b9592dbe7e988269493887414442015a11d5606d83af2dfad7
LFS spec: https://git-lfs.github.com/spec/v1
Target size: 1,583,080 bytes (1.6 MB)
Target SHA-256: ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2
Metadata matches chapter record: yes
Next step: run `git lfs pull --include "Code-of-Book/Chapter1/**"` from the repository root.
```

加上 `--require-hydrated` 后，同一指针文件以退出码 2 退出，并在 `stderr` 打印拉取命令。执行 `git lfs pull` 后，脚本会校验磁盘文件是否为 1,583,080 字节、SHA-256 是否匹配 `ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2`，以及文件头是否包含 MP4 `ftyp` 签名（匹配时输出 `Status: hydrated`，退出码为 0）。[`tests/test_offline.py`](tests/test_offline.py) 中的全部 14 项测试已在 Python 3.13.17（Windows 11）上通过，详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线单元测试（第 1 步：`python -m unittest discover -s tests`，14 项测试） | 本机；实测环境为 Windows 11、Python 3.13.17 | 不到 1 秒 | 不产生 Azure 费用 |
| 本地文件状态检查（第 2 步：`python examples/inspect_companion_asset.py`） | 本机 | 未记录 | 不产生 Azure 费用 |
| 从 Git LFS 拉取视频（第 3 步：`git lfs pull --include "Code-of-Book/Chapter1/**"`） | 本机的仓库根目录，从 GitHub LFS 存储下载 | 未记录 | 不产生 Azure 费用 |
| 拉取后视频校验（第 4 步：`python examples/inspect_companion_asset.py --require-hydrated`） | 本机 | 未记录 | 不产生 Azure 费用 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日的实测值。在本目录用 Windows 11 和 Python 3.13.17 把 `python -m unittest discover -s tests` 运行了 3 次，每次跑完 [`tests/test_offline.py`](tests/test_offline.py) 的 14 项测试，连同 Python 启动都不到 1 秒（测试范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。本目录没有文件记录第 2 到第 4 步的耗时；2026 年 12 月 8 日的核验没有拉取视频，所以不知道下载这个 1,583,080 字节的文件要多久。所有步骤都不创建 Azure 资源，因此不涉及 Azure 目录价（Azure Retail Prices API，Linux 按需付费）。表中数字不包括第 1 步的克隆和稀疏检出、第 3 步下载视频的网络传输，以及用播放器打开视频的时间。

## 操作步骤

按以下步骤获取本章目录、运行离线测试、拉取 Git LFS 视频并校验磁盘文件。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 获取本章目录并运行 14 项离线测试 | `git clone --filter=blob:none --sparse`、`git sparse-checkout set Code-of-Book/Chapter1`、`python -m unittest discover -s tests` | 未记录 |
| 2 | 本机 | 拉取 LFS 前检查本地文件状态 | `python examples/inspect_companion_asset.py` | 未记录 |
| 3 | 仓库根目录 | 从 Git LFS 拉取 1,583,080 字节视频 | `git lfs pull --include "Code-of-Book/Chapter1/**"` | 未记录 |
| 4 | 本机 | 校验已拉取的视频并用播放器打开 | `python examples/inspect_companion_asset.py --require-hydrated` | 未记录 |

前置条件：

- **Git 与 Git LFS。** 用于克隆仓库并从 Git LFS 存储下载 `1.6` MB 的 MP4 文件。
- **Python。** 仅需 Python 3 标准库，无需安装第三方包。已在 Windows 11 的 Python 3.13.17 上测试，未在 Linux 和 macOS 上测试。
- **视频播放器。** 完成第 3 步后，使用任意支持 `.mp4` 格式的本地播放器打开视频。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter1
cd Code-of-Book/Chapter1
python -m unittest discover -s tests
```

最后一条测试命令不需要网络连接，结束时输出：

```text
Ran 14 tests in <n>s

OK
```

### 2. 检查本地文件并拉取 Git LFS 视频

先在 `Code-of-Book/Chapter1` 内检查本地文件状态，再回到仓库根目录拉取视频，最后校验文件已落盘：

```bash
python examples/inspect_companion_asset.py
cd ../..
git lfs pull --include "Code-of-Book/Chapter1/**"
cd Code-of-Book/Chapter1
python examples/inspect_companion_asset.py --require-hydrated
```

执行 `git lfs pull` 之前，第一条命令输出 `Status: lfs_pointer` 与 `Disk size: 132 bytes`（退出码 0）。执行 `git lfs pull` 之后，最后一条命令输出 `Status: hydrated`、`Disk size: 1,583,080 bytes` 与 `MP4 ftyp header: yes`（退出码 0）。随后用本地视频播放器打开 `GPT-4V视频.mp4`。

### 某一步停下来时

| 看到报错 | 处理方法 |
|---|---|
| `ERROR: companion file is still a Git LFS pointer (132 bytes)`（退出码 2） | 在仓库根目录运行 `git lfs pull --include "Code-of-Book/Chapter1/**"`，再重新执行 `python examples/inspect_companion_asset.py --require-hydrated` |
| `ERROR: file not found:` | 在 `Code-of-Book/Chapter1` 目录下运行命令，或显式传入 `GPT-4V视频.mp4` 的路径 |
| `ERROR: invalid Git LFS pointer` | 先用 Git 恢复指针文件（`git checkout -- "Code-of-Book/Chapter1/GPT-4V视频.mp4"`），再用 Git LFS 拉取 |
| `ERROR: size mismatch` | 重新运行 `git lfs pull --include "Code-of-Book/Chapter1/**"`，补全未下载完整的文件 |
| `ERROR: SHA-256 mismatch` | 删除损坏的本地副本，重新运行 `git lfs pull --include "Code-of-Book/Chapter1/**"` 后再次校验 |
| 视频播放器无法打开 `GPT-4V视频.mp4` | 运行 `python examples/inspect_companion_asset.py`：132 字节说明磁盘上仍是 Git LFS 指针，不是 1.6 MB 的视频本体 |
