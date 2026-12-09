# 第 6 章 Copilot应用开发实践：BikeBee 配套文件与 Git LFS 检查

[![图书：机械工业出版社 2024](https://img.shields.io/badge/%E5%9B%BE%E4%B9%A6-%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202024-0078D4)](../README_CN.md)
[![资源：2 个 Git LFS Office 文件（3.7 MB）](https://img.shields.io/badge/%E8%B5%84%E6%BA%90-2%20%E4%B8%AA%20Git%20LFS%20Office%20%E6%96%87%E4%BB%B6%203.7%20MB-0078D4)](#实现效果)
[![离线测试：16 项 unittest](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)
[![许可证：MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

作者：魏新宇 · [English](README.md)

## 目的

本目录存放《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》（魏新宇、白雪冰、周博洋编著，机械工业出版社，2024 年 9 月，272 页，ISBN `978-7-111-76235-5`；出版方简介见[豆瓣页面](https://book.douban.com/subject/37196036/)）第 6 章“Copilot应用开发实践”的配套文件。全书共 7 章，其中 6 章配有文件，第 2 章没有配套文件。第 6 章的两份 BikeBee 示例 Office 文件均存放在 Git LFS 中，克隆仓库后若未执行 `git lfs pull`，磁盘上只有 131 字节和 132 字节的文本指针，Word 和 PowerPoint 无法打开。本目录回答两个问题：

1. 第 6 章包含哪些配套文件，在仓库中如何存储？
2. 如何在离线状态下核实磁盘上的两份 BikeBee Office 文件是 Git LFS 指针，还是已经拉取下来的完整文档？

两个问题的答案在[实现效果](#实现效果)。要拉取文件并运行本地检查，按[操作步骤](#操作步骤)操作。离线测试的检查范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

开始之前要知道三点：该书出版于 2024 年 9 月，本目录首次提交于 2024 年 9 月 1 日（[`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a)，在标签 [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1) 保留的早期历史中），当前分支历史从 2026 年 6 月 15 日的 `0f9ffd4b` 开始；两份配套文件的路径（`BikeBee - The Ultimate Bike Locking Solution.docx` 与 `BikeBee - The Ultimate Bike Locking Solution.pptx`）与书中一致，保持不变；2026 年 12 月 8 日核验的当前检出目录仅包含 131 字节和 132 字节的 Git LFS 指针，未拉取文档本体，因此文档页数、幻灯片页数、正文内容与 Office 渲染效果未在本页记录。

## 实现效果

按工作的先后顺序，两个结果：

1. [第 6 章包含 2 个由 Git LFS 托管的配套 Office 文件](#结果-1第-6-章包含-2-个由-git-lfs-托管的配套-office-文件)：共 2 个文件（`BikeBee - The Ultimate Bike Locking Solution.docx` 为 153,088 字节 / 0.15 MB，`BikeBee - The Ultimate Bike Locking Solution.pptx` 为 3,554,816 字节 / 3.6 MB），由 Git LFS 托管，合计 3,707,904 字节（3.7 MB）。
2. [离线脚本可区分 263 字节指针与 3,707,904 字节文档](#结果-2离线脚本可区分-263-字节指针与-3707904-字节文档)：`examples/inspect_companion_assets.py` 可离线校验 131 字节 `.docx` 指针、132 字节 `.pptx` 指针及拉取后的 OOXML 文件摘要，配有 16 项 `unittest` 测试。

数据来源：书目信息来自上级索引 [../README_CN.md](../README_CN.md) 与出版方[豆瓣页面](https://book.douban.com/subject/37196036/)；Git LFS 追踪规则来自 [../../.gitattributes](../../.gitattributes)（`*.docx filter=lfs` 与 `*.pptx filter=lfs`）；指针字节数与 SHA-256 摘要来自 2026 年 12 月 8 日直接读取 [`BikeBee - The Ultimate Bike Locking Solution.docx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.docx) 与 [`BikeBee - The Ultimate Bike Locking Solution.pptx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.pptx)，以及运行 [`examples/inspect_companion_assets.py`](examples/inspect_companion_assets.py) 和 [`tests/test_offline.py`](tests/test_offline.py)（测试范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。

### 结果 1：第 6 章包含 2 个由 Git LFS 托管的配套 Office 文件

| 文件 | 内容 | 大小 |
|---|---|---|
| [`BikeBee - The Ultimate Bike Locking Solution.docx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.docx) | 自行车锁 BikeBee 的产品文档 | 153,088 字节（0.15 MB），存放在 Git LFS |
| [`BikeBee - The Ultimate Bike Locking Solution.pptx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.pptx) | 同一产品的演示文稿 | 3,554,816 字节（3.6 MB），存放在 Git LFS |

仓库根目录的 [../../.gitattributes](../../.gitattributes) 将所有 `*.docx` 与 `*.pptx` 文件纳入 Git LFS 管理（`filter=lfs diff=lfs merge=lfs -text`）。执行 `git lfs pull` 之前，磁盘上的两份文件都是 UTF-8 Git LFS v1 指针（`https://git-lfs.github.com/spec/v1`，合计 263 字节）：

- [`BikeBee - The Ultimate Bike Locking Solution.docx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.docx)：131 字节指针（指针自身 SHA-256 为 `b34b1b72543d09cb756279ca82516c39f015cc889f7568feadd9a7569e74c525`），指向目标 SHA-256 `2d815a85b73429ab708f0c2b521ba17c8a37f048bb994bf1a644466eaf506f3f`、目标大小 153,088 字节（0.15 MB）的文档本体。
- [`BikeBee - The Ultimate Bike Locking Solution.pptx`](BikeBee%20-%20The%20Ultimate%20Bike%20Locking%20Solution.pptx)：132 字节指针（指针自身 SHA-256 为 `5c1079f80563fef7bdffebe0d8b1a9438a7581d70f498c5d38dcdeaed2cf8599`），指向目标 SHA-256 `11be03b07c885fb58cde4dbef1fee92fe6643fbe703dcf6cfa0a8444e69ed5ae`、目标大小 3,554,816 字节（3.6 MB）的演示文稿本体。

两份目标文件合计 3,707,904 字节（3.7 MB）。局限：2026 年 12 月 8 日的离线核验未拉取二进制 Office 本体，因此正文内容、页数、幻灯片页数与版式未记录。

### 结果 2：离线脚本可区分 263 字节指针与 3,707,904 字节文档

2026 年 12 月 8 日对工作树中的指针文件运行 [`examples/inspect_companion_assets.py`](examples/inspect_companion_assets.py)，退出码为 0，输出如下：

```text
File: BikeBee - The Ultimate Bike Locking Solution.docx
Status: lfs_pointer
Disk size: 131 bytes
Disk SHA-256: b34b1b72543d09cb756279ca82516c39f015cc889f7568feadd9a7569e74c525
LFS spec: https://git-lfs.github.com/spec/v1
Target size: 153,088 bytes (0.15 MB)
Target SHA-256: 2d815a85b73429ab708f0c2b521ba17c8a37f048bb994bf1a644466eaf506f3f
Metadata matches chapter record: yes

File: BikeBee - The Ultimate Bike Locking Solution.pptx
Status: lfs_pointer
Disk size: 132 bytes
Disk SHA-256: 5c1079f80563fef7bdffebe0d8b1a9438a7581d70f498c5d38dcdeaed2cf8599
LFS spec: https://git-lfs.github.com/spec/v1
Target size: 3,554,816 bytes (3.6 MB)
Target SHA-256: 11be03b07c885fb58cde4dbef1fee92fe6643fbe703dcf6cfa0a8444e69ed5ae
Metadata matches chapter record: yes

Summary: 2 files (2 lfs_pointer, 0 hydrated, 0 mismatch)
Total disk size: 263 bytes
Total target size: 3,707,904 bytes (3.7 MB)
All metadata matches chapter record: yes
Next step: run `git lfs pull --include "Code-of-Book/Chapter6/**"` from the repository root.
```

加上 `--require-hydrated` 后，同一组指针文件以退出码 2 退出，并在 `stderr` 打印拉取命令。执行 `git lfs pull` 后，脚本会校验磁盘上的两份文件是否分别为 153,088 字节与 3,554,816 字节、SHA-256 是否匹配记录的摘要，以及文件头是否包含 `PK\x03\x04` OOXML ZIP 签名（全部匹配时输出 `Status: hydrated`，退出码为 0）。[`tests/test_offline.py`](tests/test_offline.py) 中的全部 16 项测试已在 Python 3.13.17（Windows 11）上通过，详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线单元测试（第 1 步：`python -m unittest discover -s tests`，16 项测试） | 本机；实测环境为 Windows 11、Python 3.13.17 | 不到 1 秒 | 不产生 Azure 费用 |
| 本地文件状态检查（第 2 步：`python examples/inspect_companion_assets.py`） | 本机 | 未记录 | 不产生 Azure 费用 |
| 从 Git LFS 拉取两份 Office 文件（第 3 步：`git lfs pull --include "Code-of-Book/Chapter6/**"`） | 本机的仓库根目录，从 GitHub LFS 存储下载 | 未记录 | 不产生 Azure 费用 |
| 拉取后文件校验（第 4 步：`python examples/inspect_companion_assets.py --require-hydrated`） | 本机 | 未记录 | 不产生 Azure 费用 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日的实测值。在本目录用 Windows 11 和 Python 3.13.17 把 `python -m unittest discover -s tests` 运行了 3 次，每次跑完 [`tests/test_offline.py`](tests/test_offline.py) 的 16 项测试，连同 Python 启动都不到 1 秒（测试范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。本目录没有文件记录第 2 到第 4 步的耗时；2026 年 12 月 8 日的核验没有拉取这两份 Office 文件，所以不知道下载这 3,707,904 字节要多久。所有步骤都不创建 Azure 资源，因此不涉及 Azure 目录价（Azure Retail Prices API，Linux 按需付费，2026 年 12 月 8 日读取）。表中数字不包括第 1 步的克隆和稀疏检出、第 3 步的网络传输，以及用 Word 和 PowerPoint 打开文件的时间。

## 操作步骤

按以下步骤获取本章目录、运行离线测试、拉取两份 Git LFS Office 文件并校验磁盘文件。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 获取本章目录并运行 16 项离线测试 | `git clone --filter=blob:none --sparse`、`git sparse-checkout set Code-of-Book/Chapter6`、`python -m unittest discover -s tests` | 未记录 |
| 2 | 本机 | 拉取 LFS 前检查两份本地文件状态 | `python examples/inspect_companion_assets.py` | 未记录 |
| 3 | 仓库根目录 | 从 Git LFS 拉取合计 3,707,904 字节的 `.docx` 与 `.pptx` 文件 | `git lfs pull --include "Code-of-Book/Chapter6/**"` | 未记录 |
| 4 | 本机 | 校验已拉取的文件并用 Word 与 PowerPoint 打开 | `python examples/inspect_companion_assets.py --require-hydrated` | 未记录 |

前置条件：

- **Git 与 Git LFS。** 用于克隆仓库并从 Git LFS 存储下载 `0.15` MB 的 `.docx` 与 `3.6` MB 的 `.pptx` 文件（合计 `3.7` MB）。
- **Python。** 仅需 Python 3 标准库，无需安装第三方包。已在 Windows 11 的 Python 3.13.17 上测试，未在 Linux 和 macOS 上测试。
- **Word 与 PowerPoint。** 完成第 3 步后，使用 Microsoft Word 与 Microsoft PowerPoint（或兼容的 Office 软件）打开两份文件。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter6
cd Code-of-Book/Chapter6
python -m unittest discover -s tests
```

最后一条测试命令不需要网络连接，结束时输出：

```text
Ran 16 tests in <n>s

OK
```

### 2. 检查本地文件并拉取 Git LFS 文档

先在 `Code-of-Book/Chapter6` 内检查本地文件状态，再回到仓库根目录拉取两份 Office 文件，最后校验文件已落盘：

```bash
python examples/inspect_companion_assets.py
cd ../..
git lfs pull --include "Code-of-Book/Chapter6/**"
cd Code-of-Book/Chapter6
python examples/inspect_companion_assets.py --require-hydrated
```

执行 `git lfs pull` 之前，第一条命令对两份文件均输出 `Status: lfs_pointer` 且 `Total disk size: 263 bytes`（退出码 0）。执行 `git lfs pull` 之后，最后一条命令输出 `Status: hydrated`、`OOXML ZIP header: yes` 与 `Total disk size: 3,707,904 bytes`（退出码 0）。随后用 Word 打开 `BikeBee - The Ultimate Bike Locking Solution.docx`，用 PowerPoint 打开 `BikeBee - The Ultimate Bike Locking Solution.pptx`。

### 某一步停下来时

| 看到报错 | 处理方法 |
|---|---|
| `ERROR: 2 companion file(s) are still Git LFS pointers (263 bytes on disk)`（退出码 2） | 在仓库根目录运行 `git lfs pull --include "Code-of-Book/Chapter6/**"`，再重新执行 `python examples/inspect_companion_assets.py --require-hydrated` |
| `ERROR: file not found:` | 在 `Code-of-Book/Chapter6` 目录下运行命令，或显式传入包含两份 BikeBee 文件的目录路径 |
| `ERROR: invalid Git LFS pointer` | 先用 Git 恢复两份指针文件（`git checkout -- "Code-of-Book/Chapter6/BikeBee - The Ultimate Bike Locking Solution.docx" "Code-of-Book/Chapter6/BikeBee - The Ultimate Bike Locking Solution.pptx"`），再用 Git LFS 拉取 |
| `ERROR: ... size mismatch` | 重新运行 `git lfs pull --include "Code-of-Book/Chapter6/**"`，补全未下载完整的文件 |
| `ERROR: ... SHA-256 mismatch` | 删除损坏的本地副本，重新运行 `git lfs pull --include "Code-of-Book/Chapter6/**"` 后再次校验 |
| Word 或 PowerPoint 打开任一 BikeBee 文件时提示损坏 | 运行 `python examples/inspect_companion_assets.py`：只有 130 字节左右（131 字节和 132 字节）说明磁盘上仍是 Git LFS 指针，不是 0.15 MB 文档与 3.6 MB 演示文稿 |
