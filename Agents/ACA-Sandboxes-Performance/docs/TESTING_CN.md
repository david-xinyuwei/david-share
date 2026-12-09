# 测试：离线检查和重新测量

[English](TESTING.md) · 返回 [README](../README_CN.md)

检查分两类。离线测试不需要访问 Azure，几秒钟跑完：它们用发布的记录重建每一个发布的数字，并拿页面和这些数字核对。重新测量则用同一个脚本测你自己的订阅，README 的[操作步骤](../README_CN.md#steps)逐步说明。

## 离线测试检查什么

| [`tests/test_offline.py`](../tests/test_offline.py) 里的测试类 | 检查内容 |
|---|---|
| `Helpers` | ID 截短保留前 8 位十六进制；中位数、最小值、最大值和最近秩 P90/P99；1 秒以内的数值个数 |
| `RecordsAndSummary` | 每项测试、每个客户端的记录都在；`results/summary.json` 和两张表能从 `results/raw` 逐字节重建；1,000 个的突发有 1,000 个不同的沙箱、没有失败、没有 HTTP 429；内存模式每个周期都保留了 boot ID 和进程，磁盘模式一个都没有；每个复制体都带着源沙箱的 boot ID 和进程 |
| `NewRun` | 用发布的电脑端记录拼出一次新运行，它在自己的文件夹里得到 `summary.json`、表格和图，客户端用中性名称，缺少的区域内客户端显示“未测”，发布的结果不变；一个文件里有两行 warm-up、两个 run tag、测试缺少 summary 文件、向同一个文件夹第二次导入，都会被拒绝 |
| `Pages` | 两个 README 都包含生成表格的每一行；每个相对链接和图片都存在；每张图都在 `images/SOURCES.json` 里且 SHA-256 一致；引用的每条微软说法、限制和价格都有链接；中英文页面的章节一致 |
| `Privacy` | 任何文本文件里都没有完整 GUID、这次运行的订阅、租户或主体 ID，也没有邮箱地址 |
| `Probe` | guest 状态行解析正确；没装 `azure-containerapps-sandbox` 时跳过 |

## 运行离线测试

在仓库目录下，用 Python 3.12 或更高版本；Python 3.11 解析不了 `build_results.py`。只有画图时才需要 `matplotlib`：

```powershell
python -m unittest discover -s tests -v
```

预期：`Ran 22 tests` 和 `OK`。没装 Azure SDK 时跳过 1 个，显示 `OK (skipped=1)`；没装 `matplotlib` 时再跳过 1 个。2026 年 11 月 29 日用 Python 3.13.15 和 3.12.10 各跑过一遍。

## 从记录重建数字和图

```powershell
python scripts/build_results.py
git status --short
```

预期：输出 `summary.json, tables_en.md, tables_zh.md, time-to-ready-en.png, burst-1000-en.png, time-to-ready-zh.png, burst-1000-zh.png`，`git status` 里没有改动的表格或汇总。换一个 `matplotlib` 版本或字体，PNG 的字节可能不同，但图里的数字来自同一份记录。`python scripts/build_results.py --no-charts` 不画图。

## 核对一次新的测量

新的测量把记录写到 README 步骤里 `--out` 指定的目录，即 `runs/<tag>/raw` 和 `runs/<tag>/raw_inregion`。`python scripts/build_results.py import --raw runs/<tag>` 先检查这些记录确实来自同一次跑完的运行，再截短 ID 复制到 `runs/<tag>/records`；`python scripts/build_results.py build --records runs/<tag>/records --out runs/<tag>/report` 把这次运行的 `summary.json`、`tables_en.md`、`tables_zh.md` 和图写进 `runs/<tag>/report`。发布的记录、结果和图都不动，所以离线测试照旧检查本仓库，你的报告也能和 `results/tables_zh.md` 逐行对照。出于同样的原因，只给 `--records` 不给 `--out` 会被拒绝。2026 年 12 月 9 日在一台 Windows 虚拟机上用 Python 3.13.17 实测，输入是 11 月 28 日已发布记录的副本（两个客户端共 20 个文件）：`import` 和 `build`（含作图）合计 3 次分别用了 2.46 到 2.63 秒。

## 这些测试不覆盖什么

- **对 Azure 的调用。** 创建、停止、恢复、复制、突发和唤醒沙箱，只有真正运行才能测；`results/raw` 里的记录就是 2026 年 11 月 28 日那次运行的证据。README 的操作步骤在 2026 年 11 月 29 日重新走过一遍，哪些跑了、哪些没跑，见 README [操作步骤](../README_CN.md#steps)开头的执行边界。
- **图的外观。** 测试只检查每张图存在、与账本一致，不检查图里画了什么；图是在渲染后的页面上人工看过的。
- **`scripts/inregion.py`。** 它需要一个带托管标识的 sandbox group；它的结果就是区域内的记录，以及 `pull` 打印的带 SHA-256 的文件清单。
