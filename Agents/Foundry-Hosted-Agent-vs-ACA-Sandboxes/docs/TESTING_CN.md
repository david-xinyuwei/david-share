# 测试说明：离线检查和重新运行

[项目 README](../README_CN.md) · [详细结果](RESULTS_CN.md) · [English](TESTING.md)

检查分两种。离线测试不需要登录 Azure，几秒就跑完：它启动测试程序，核对脚本会发出的每个请求，从原始记录重新算出公布的数字，再和页面对照。重新运行则是用同一套脚本测你自己的订阅，按 README 的[操作步骤](../README_CN.md#操作步骤)做。

## 离线测试的检查内容

| [`tests/test_offline.py`](../tests/test_offline.py) 里的测试类 | 检查什么 |
|---|---|
| `Worker` | 三个请求在内存里数到三，在文件里写三行；新进程的内存从 0 开始，文件还在；两个镜像安装的库版本相同 |
| `Requests` | 给 hosted agent 的调用发到项目地址，带预览请求头；给 ACA 的调用发到 sandbox group，用它自己的令牌；应答不是 2xx 就报错，并给出状态码；缺少设置时，提示该运行哪条命令；测速用的端口只放行客户端的地址，校验令牌的端口只放行一个身份 |
| `Bursts` | 被 HTTP 429 拒绝的会话会再发，并计数；不重发时，被拒绝就算失败；其他错误一律不重发 |
| `Lifecycle` | 在步数文件里找到最长的一次中断，以及中断前后各是第几步；能看出中断后是不是换了新进程；中断前的最后一次计时就是停下的时刻 |
| `Results` | 从 `results/raw` 重新算出的 `results/summary.json` 没有差别，改动一条记录就会不同；预热的一轮没有计入，计划的每次测量都在；你自己的运行会得到一份和公布数字并排的报告；空目录会被拒绝 |
| `Pages` | README 里的主要数字、价格和限制，和汇总文件、事实文件一致；两种语言的表格数字相同、命令相同；本地链接和图片都存在；每张图都在 `images/SOURCES.json` 里，SHA-256 对得上；任何文件里都没有订阅、租户、资源 ID 和用户目录 |

## 运行离线测试

在项目目录里运行，需要 Python 3.13 或更高，以及 `requirements.txt` 里的包：

```powershell
python -m unittest discover -s tests
```

预期结果：`Ran 27 tests` 和 `OK`。2026 年 12 月 23 日在一个新的虚拟环境里用 Python 3.13.17 检查过。

## 重新算出数字和图表

```powershell
python scripts/build_results.py --check
python scripts/build_results.py
```

第一条命令不改任何文件，只打印 `results/summary.json matches results/raw`。第二条重新写出 `results/summary.json` 和两张图 `images/speed-en.png`、`images/speed-zh.png`。换了 `matplotlib` 版本或字体，图的字节可能不同，这时图片台账的测试会失败，但数字没有变；`git restore images` 可以还原公布的图。

## 检查你自己的运行

`python scripts/build_results.py --run runs/first` 读取你这次运行的 `perf.jsonl` 和 `lifecycle.json`，写出 `runs/first/report.md`：你的中位数、最小值、最大值和公布的数字并排，每次中断一行。公布的记录不会被改动。要对照的是两项服务谁先谁后、差多少，而不是单个毫秒数；公布的两次运行隔了 6 到 8 小时，32 个中位数里有 22 个相差不到 10%，差得最多的是从 ACA 下载 45 MB：第一次 0.65 秒，第二次 0.96 秒。

## 测试没有覆盖的内容

- **对 Azure 的调用本身。** 新建、停止、唤醒、杀进程和删除，只有真的运行才能测到。`results/raw` 里的记录就是 2026 年 12 月 22 日和 23 日两次运行的证据。
- **`remove.py --yes`。** 只跑过不带 `--yes` 的形式，它会列出资源。真正的删除没有执行，因为第二次运行的资源组还留着。
- **只在记录里能看到的操作。** [`operations.py`](../scripts/operations.py) 重做其中 35 项主要操作。第一次运行里的门户检查、两个命令行和较少用的 SDK 方法，由另外一批脚本完成，它们和当时的环境绑在一起，没有公开；结果都在 [`operations.jsonl`](../results/raw/operations.jsonl)。
- **图片好不好懂。** 测试只拿图片和台账对照，不判断内容。发布前，作者把页面渲染出来读过。
- **中文页面的第二位读者。** 测试会对照两种语言的数字、表格和命令；文字还没有请别人独立审读。
