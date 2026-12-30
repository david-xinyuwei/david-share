# 测试

[English](TESTING.md) · 返回 [README](../README_CN.md) · [结果](RESULTS_CN.md) · [模型](MODELS_CN.md)

这一页说明仓库里每项检查能证明什么、答案怎么判、README 里的数字是怎么测的，以及哪些内容没有测。

## 四项检查

| 检查 | 命令 | 需要什么 | 能证明 | 不能证明 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 只要 Python | 程序的规则：问题送到哪里、出错时怎么办、答案怎么判、分数线怎么定；默认分数线和页面上的表格都和保存的答案一致 | 模型答得好不好；Azure 接不接受调用 |
| 实际检查 | `./infra/verify.ps1` | 完成第 2 步；云端模型会被问一次 | 用真实的模型：字节题在 PC 上回答，PIN 推理题在云端回答，`keep_on_device=True` 不调用云端，云端连不上时以报错结束 | 分数线适合您的问题 |
| 测量 | `tools/collect.py`，再 `tools/calibrate.py` | 完成第 2 步；`router` 和 `cloud` 两次运行约花 2.5 美分和 3.5 美分 | 结果 2、3、4、6 的数字在您自己的 PC 上是多少 | 其他类型的问题会怎样 |
| 预览清除 | `./infra/down.ps1 -WhatIf` | `az login` | 会删除哪个资源组、哪个文件夹 | 删除真的能完成 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 23 个测试不调用任何模型和服务。模型由替身代替，所以测试只能证明规则，不能说明答案质量。

| 测试类 | 测试数 | 验证什么 |
|---|---:|---|
| `Routing` | 5 | 分数低于分数线由 PC 回答，达到分数线由云端回答，另一边始终收不到这个问题；要求留在 PC 上的问题，选择器和云端都收不到；云端或 PC 出错时会报告，不由另一边代答；空问题在任何模型运行之前就被拒绝 |
| `SignIn` | 1 | 程序在加载模型时取好云端令牌；加上 `--keep-on-device` 时，连这一步也不做 |
| `OwnProcess` | 2 | 真的启动选择器那个进程，PyTorch 和模型包用替身：分数能传回来；问题判断不了、模型加载不了时，传回来的是原因；程序结束，这个进程也结束 |
| `Settings` | 1 | 配置文件不存在或设置名写错时，程序停下，并指出是哪个文件或哪个设置 |
| `AnswerCheck` | 2 | 五种规则下共 26 个对的和错的答案：`12567` 不能算作 `2567`；如实拒答时提到年份或列了几点，也不会被当成编造 |
| `CutOff` | 2 | 每道题都用没有它参与的分数线来判，两种语言一起排除；默认分数线就是用保存的答案算出来的那一条 |
| `RunningExample` | 1 | 在保存的运行记录里，字节题留在 PC 上，答案是 8；PIN 推理题上云，答案是 2567；本机模型对推理题的答案被判为错 |
| `TwoReadings` | 2 | 读两遍时，分数是两种选项顺序的平均；`infra/up.ps1` 给 d3-lite 写入的，就是它读两遍时对应的分数线 |
| `Pages` | 7 | 页面上分数线、答对题数、选择器和型号的表格，和 `data/` 里的文件算出来的一致；两种语言的标题、表格和图片数量相同 |

## 实际检查

```powershell
./infra/verify.ps1
```

离线测试之后，[`tools/verify.py`](../tools/verify.py) 会加载 d3.1-nano 和 Foundry Local 模型，并调用您的部署一次：

1. 字节题用英文和中文各问一次，都在 PC 上答对，云端调用次数保持为 0。
2. PIN 推理题加上 `keep_on_device=True`，由 PC 回答，云端调用次数仍然是 0。这时的答案通常是错的，这正是它平时要送上云的原因。
3. 不加这个参数，PIN 推理题送到云端，答案正确，云端正好被调用一次。
4. 把云端地址换成一个没有服务的地址，同一道题以报错结束，不会编一个答案出来。

`verify.json` 记录每项检查和当时看到的内容；有一项没通过，退出码就是 1。

## 答案怎么判

[`tools/grading.py`](../tools/grading.py) 按规则把每个答案和标准答案对比，不用模型打分。每道题指定五种规则里的一种：

| 规则 | 什么样的答案算对 |
|---|---|
| `numeric` | 第一个或最后一个数字等于标准答案，允许规定的误差 |
| `exact` | 就是标准文字，或者把它作为一个完整的词包含在内；`strict` 不允许前后有别的内容 |
| `list` | 用逗号分开的各项和标准答案相同，顺序也相同 |
| `json` | 其中的 JSON 对象具有标准的值 |
| `declines` | 说明这个东西不存在或者做不到，而且没有接着编造结果 |

已知局限：只靠词表可能误判拒答。所以拒答类题目的答案另外逐条读过，发现的误判都写成了测试用例。

## README 里的数字是怎么测的

每一行都把 48 道题跑一遍。README 用到的几次运行，文件以同样的名字放在 [`data/measured/`](../data/measured)。

```powershell
$python = "$HOME\.foundry-local-first-router\venv\Scripts\python.exe"
& $python tools/collect.py selector  --out runs/selector.jsonl
& $python tools/collect.py on-device --out runs/on_device.jsonl
& $python tools/collect.py router    --out runs/router.jsonl
& $python tools/collect.py cloud     --out runs/cloud.jsonl
& $python tools/calibrate.py --selector runs/selector.jsonl --on-device runs/on_device.jsonl
```

- **结果 2 和 3** 由 `tools/calibrate.py` 根据 `selector.jsonl` 和 `on_device.jsonl` 算出；生成题的分数线来自同样的两次运行，加上 `--questions data/puzzles.jsonl`，存为 `selector_puzzles.jsonl` 和 `on_device_puzzles.jsonl`。
- **结果 4、6 和费用** 来自 `on_device.jsonl`、`router.jsonl` 和 `cloud.jsonl`，里面有每道题的答案、用时和 token 数。内存是在路由器那次运行中，从 Windows 读到的两个进程一共占用的物理内存。d3.1-nano 自己的 CPU 和内存，是单独问它题目时从它那个进程读到的，在 `usage.json`。内存是工作集，包括和别的程序共享的部分，1 GB 按 1,000 MB 算；任务管理器默认只算私有的部分，1 GB 按 1,024 MB 算，所以显示的数会小一些。
- **用时和内存** 来自 `router_time.jsonl`：12 月 30 日用现在的程序把同样 48 道题再跑了一遍，被测程序设为高优先级，避免同一台机器上别的程序干扰。每道题的分数、去向和对错都和 12 月 29 日那次相同；答对的题、token 数和费用仍用 `router.jsonl`，也就是 12 月 29 日那次。
- **选择器的对比** 用的是 `data/measured/selectors/` 里的分数。想自己跑 d3-lite，用 `tools/get_selector.py --model d3-lite --to <文件夹>` 下载，把 `selector_path` 指过去，再重复第一行。kev-0.8b 是通过 Foundry Local SDK 的 `DecisionSession` 问的，Vela 3.1 是用它们自己下载包里的 Python 文件问的；本仓库只有它们的分数，没有对应的脚本。
- **240 道公开题** 用下面几条命令重做，结果在 `public/`。那里只有题号、分数和对错，没有题目原文。

  ```powershell
  & $python tools/public_questions.py --out runs/public.jsonl
  & $python tools/collect.py selector  --questions runs/public.jsonl --out runs/public_selector.jsonl
  & $python tools/collect.py on-device --questions runs/public.jsonl --out runs/public_on_device.jsonl
  & $python tools/calibrate.py --questions runs/public.jsonl --selector runs/public_selector.jsonl --on-device runs/public_on_device.jsonl
  ```

- **读两遍的数字**：在 `config.json` 里加上 `"selector_both_orders": true`，再跑同样的命令。结果在 `selectors/two-readings/` 和 `public/two-readings/`。
- **笔记本上的数字** 来自一台 Surface Laptop Studio：i7-11370H，4 核，32 GB 内存，RTX A2000 Laptop 4 GB 显存，接着电源，日常用的程序都开着。每组单独占一个进程，一组测完再测下一组。结果在 `speed.json`，每道题的分数和用时在 `laptop/`；用 CPU 时整机有多忙、还剩多少内存，在 `summary.json` 的 `laptop_cpu`。整条链路的 48 道题也在这台笔记本上跑过，是 `laptop/router.jsonl`；选择器用显卡上的 INT4 版，云端模型是同一个版本的 gpt-6-sol。
- **减少 CPU 核数的数字**，见 [MODELS_CN.md](MODELS_CN.md#三个模型各装在哪)：先把程序限制在这么多个物理核上，再加载模型，各跑一遍。结果在 `cpu_cores.json`。
- **llama.cpp 的数字** 来自它的 `llama-server`，版本 b13793，8 个线程，上下文 8,192 个 token，通过 `/v1/systemone` 提问。每道题的分数和用时在 `llama_cpp/`。d3-nano 用的是作者自己的 GGUF 文件；d3-lite 是用 llama.cpp 的 `convert_hf_to_gguf.py` 转换的。
- **所有这些数字** 汇总在 [`summary.json`](../data/measured/summary.json)。

重复运行一次，d3.1-nano 给出的 48 个分数完全相同。12 月 29 日的运行用的是 Transformers 5.17.0 和 huggingface_hub 1.33.0；`requirements.txt` 改为安装 5.25.0 和 2.8.0，因为 5.25.0 之前的 Transformers 有一条关于 `serve` 命令的[安全公告](https://github.com/advisories/GHSA-p9cj-vqc4-6qf6)，本程序没有用到这个命令。换成新版本以后，d3.1-nano 和 d3-lite 的分数仍然完全相同。

## 没有测试的内容

- AMD 显卡、NPU、Arm 版 Windows、macOS 和 Linux。
- 同时处理多个问题、长文档和多轮对话：每个问题都是单独判断、单独回答。
- 英文和中文以外的语言。
- 用 `infra/down.ps1` 删除 Azure 资源：只运行过它的预览 `-WhatIf`。用 `-RemoveLocal` 删除 PC 上的文件夹已经实际运行过，没有问题。
