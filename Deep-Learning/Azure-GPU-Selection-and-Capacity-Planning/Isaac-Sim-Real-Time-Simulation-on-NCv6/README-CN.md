# Isaac Sim 机器人仿真上 Azure NCv6：实现与资源评估

[![Isaac Sim 源码：v6.0.0](https://img.shields.io/badge/Isaac%20Sim%20source-v6.0.0-76B900)](https://github.com/isaac-sim/IsaacSim/tree/40316786340b3f034a229d9e12650df1ac0b68ab)
[![GPU：RTX PRO 6000 BSE（NCv6）](https://img.shields.io/badge/GPU-RTX%20PRO%206000%20BSE%20(NCv6)-76B900)](https://learn.microsoft.com/zh-cn/azure/virtual-machines/sizes/gpu-accelerated/nc-rtxpro6000-bse-v6-series)
[![证据：文档与算术，未在 Azure 上实测](https://img.shields.io/badge/evidence-docs%20%2B%20arithmetic%2C%20no%20Azure%20run-087A80)](evidence/summary.json)
[![Python 3.9+ 标准库](https://img.shields.io/badge/Python-3.9%2B%20stdlib-3776AB)](frame_budget.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

[English](README.md) · 返回 [Azure-GPU-Selection-and-Capacity-Planning 总览](../README_CN.md)

**作者**：魏新宇（Xinyu Wei）| Microsoft AI Lead Senior System Engineer

其他平台：[视频号「大魏聊科技」](../../../README.md#video-explainers-in-chinese-视频号)《Isaac Sim上Azure实现与资源评估》 · [公众号文章](https://mp.weixin.qq.com/s/0bYi1mT9evPWFWxbiwrhPw) · [LinkedIn 帖子](https://www.linkedin.com/feed/update/urn:li:share:7539706145826045953/)（英文）

## 目的

本章是在 Azure 上用 NVIDIA Isaac Sim 做机器人仿真、并为它评估 GPU 虚拟机的实用手册：在每秒 30 帧（FPS）的要求下，一台 VM、一张 GPU 能实时带几台 AMR（自主移动机器人）。本章写清 NVIDIA 文档和源码、Microsoft Learn、Azure 价目表能定下来的部分，用一个例子贯穿每一步（3 台带 NVIDIA 满配传感器的 Nova Carter，一帧花 40 毫秒），并给出在一台 `Standard_NC144lds_xl_RTXPRO6000BSE_v6` 上定下剩余部分的实测。我们没有在 Azure 上跑过 Isaac Sim。

六个主题：

1. Isaac Sim 里 30 FPS 量的是什么，一帧有多少时间。
2. 一帧花 40 毫秒时的两种结果：慢动作，或补算后帧率更低。
3. 30 FPS 这条线最可能的来源，以及 30 FPS 只有半速的情况。
4. 跑 Isaac Sim 的 Azure VM，以及 H100、A100 不适用的原因。
5. NVIDIA 基准里一张卡带的满配传感器机器人数量，以及卡够用以后 NCv6 最可能的瓶颈。
6. 在 Azure 上的第一次实测，以及每次运行要记下的东西。

结果 1 到 6 按顺序讲。操作步骤先在本机跑算术，再查你订阅里的 NCv6，最后在一台 VM 上跑 NVIDIA 的基准脚本。

```mermaid
flowchart TB
  subgraph VM["拟用的测试 VM（未运行）：Standard_NC144lds_xl_RTXPRO6000BSE_v6"]
    direction TB
    MAIN["Isaac Sim 进程<br/>主线程跑在一个 Xeon 6 核上<br/>App Main loop 跑一圈 = 一帧"]
    PHYS["PhysX 在 CPU 线程上<br/>3 台 Nova Carter<br/>物理步长 1/60 秒"]
    RTX["RTX PRO 6000 BSE 的 RT Core<br/>每帧 24 张相机画面<br/>和 9 次激光雷达扫描"]
    ROS["ROS 2 桥<br/>传感器话题发出，cmd_vel 收进"]
    MAIN --> PHYS
    MAIN --> RTX
    RTX --> ROS
  end
  REC["NVIDIA 基准记录器<br/>Mean FPS、实时因子、<br/>逐帧时间"]
  TRACY["Tracy 采样<br/>一帧里哪一段慢"]
  MAIN -. "每帧开始前记时间" .-> REC
  MAIN -. "性能采样" .-> TRACY
```

图上画的是：操作步骤第 4 步的测试，我们还没有跑。一台 VM 上一个 Isaac Sim 进程，加载 NVIDIA 的仓库场景和 3 台 Nova Carter。主线程每一帧把 App Main loop 跑一圈：先算 3 台车的物理，再由 GPU 的 RT Core 画出每个相机和激光雷达（NVIDIA 满配是每台车 8 张 1920×1200 相机画面、3 个激光雷达），最后经 ROS 2 桥发布。NVIDIA 的基准记录器在每帧开始前记一次时间，报出 Mean FPS 和实时因子；Tracy 采样看慢的那一帧时间花在哪一段。这是按 NVIDIA 基准脚本和 Tracy 文档画的原创示意图，不是哪次运行的截图。

开始前要知道五件事：这里没有一个数是在 Azure 上量的，都是 NVIDIA、微软给的数，或 [`frame_budget.py`](frame_budget.py) 能复算的算术。引用的 Isaac Sim 代码是 v6.0.0 标签（commit `40316786`）。NVIDIA 的基准数取自 Isaac Sim 6.2 文档；2026 年 12 月 18 日 NVIDIA 按 6.3 重新发布了这一页，开始计时的位置和服务器 CPU 都换了，并写明 6.3 的数不能和 6.2 直接比。区域可用性是 2026 年 12 月 14 日和 18 日在一个订阅里查的，你的订阅可能不同。价格是 Azure 零售价 API 里 Linux 按用量计费的价目，2026 年 12 月 18 日复查过。

## 实现效果

六个结果，按主题的顺序：

1. 一帧就是 Isaac Sim 主循环跑一圈；30 FPS 时每一圈有 33.3 毫秒。
2. 一帧 40 毫秒就是 25 FPS。这时物理要算 2.4 个 16.7 毫秒的步长才能跟上墙上的钟，所以仿真要么落后（实时因子 0.42，像慢动作），要么补算、帧率再往下掉。
3. 只有每帧推进 1/30 秒仿真时间时，30 FPS 才跟得上墙上的钟。Isaac Sim 带界面的完整版默认每帧推进 1/60 秒，所以在那里 30 FPS 是半速（实时因子 0.50）。每报一个 FPS，都要把实时因子一起报。
4. Isaac Sim 要求显卡有 RT Core，A100、H100 不支持。NCv6 的 RTX PRO 6000 Blackwell Server Edition 有 188 个。`Standard_NC144lds_xl_RTXPRO6000BSE_v6` 是一整张 96 GB 的卡、144 个 vCPU，西班牙中部每小时 7.15 美元，东南亚 7.70 美元。
5. NVIDIA 在 Isaac Sim 6.2 文档里测过 1 台满配传感器的 Nova Carter：一张服务器版 RTX PRO 6000 跑 37.30 FPS，工作站 48.08 FPS；同一节写明，服务器上跑 4 台满配的 Nova Carter，用 4 张或 8 张卡可行。3 台满配的车每帧就是 24 张相机画面。卡够用以后，NCv6 最可能卡在主线程的单核速度上；这是推断，要用 Tracy 证实。
6. 第一次实测：1 台 NC144lds_xl、1 个 Isaac Sim 进程、3 台机器人，先无界面跑，再带界面跑，录 Tracy，每次运行记下九样东西。

<img src="images/frame-budget-and-nvidia-ros2.png" width="900" alt="两栏。左栏：30 FPS 的帧预算是 33.3 毫秒；例子里一帧 40 毫秒，即 25 FPS；物理一步 16.7 毫秒，要跟上墙钟每帧得算 2.4 步；不补算时实时因子 0.42，带界面版默认 1/60 秒步长下 30 FPS 的实时因子是 0.5。右栏：NVIDIA 的 ROS2 render and publishing speed，1 台满配 Nova Carter、一张 RTX PRO 6000：Isaac Sim 6.2 服务器 37.30、工作站 48.08 FPS，Isaac Sim 6.3 服务器 38.17、工作站 46.69 FPS，虚线是 30 FPS；NVIDIA 写明 4 台满配的 Nova Carter 用 4 张或 8 张卡可行。">

图上画的是：左栏是结果 1 和 2 的毫秒账，33.3 毫秒的预算、40 毫秒的例子帧、16.7 毫秒的物理步长，以及由此得出的实时因子。右栏是结果 5：NVIDIA 自己在 Isaac Sim 6.2 和 6.3 基准页上公布的 1 台满配 Nova Carter、一张 RTX PRO 6000 的 ROS2 渲染发布速度，和 30 FPS 这条线对照。这是按 [evidence/summary.json](evidence/summary.json) 画的原创图，图里没有一个数是在 Azure 上量的。

出处：NVIDIA 的 [Tracy 文档](https://docs.isaacsim.omniverse.nvidia.com/latest/utilities/debugging/profiling_performance.html)、[Multi-Tick Rendering](https://docs.isaacsim.omniverse.nvidia.com/latest/sensors/isaacsim_sensors_multitick_rendering.html)、[性能优化手册](https://docs.isaacsim.omniverse.nvidia.com/latest/reference_material/sim_performance_optimization_handbook.html)、[系统要求](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html)，以及 [6.2 版](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/reference_material/benchmarks.html)和 [latest（6.3）](https://docs.isaacsim.omniverse.nvidia.com/latest/reference_material/benchmarks.html)的基准页，2026 年 12 月 11 日至 18 日读取；Isaac Sim 源码 [v6.0.0](https://github.com/isaac-sim/IsaacSim/tree/40316786340b3f034a229d9e12650df1ac0b68ab)；NVIDIA 的 [RTX PRO 6000 Blackwell Server Edition 产品页](https://www.nvidia.com/en-us/data-center/rtx-pro-6000-blackwell-server-edition/)；Microsoft Learn 的 [NC_RTXPRO6000BSE_v6 规格页](https://learn.microsoft.com/zh-cn/azure/virtual-machines/sizes/gpu-accelerated/nc-rtxpro6000-bse-v6-series)；我们 2026 年 12 月 18 日的 `az vm list-skus` 查询（[evidence/ncv6_skus_20261218.json](evidence/ncv6_skus_20261218.json)）和同一天的零售价 API（[evidence/retail_prices_20261218.json](evidence/retail_prices_20261218.json)）。结果里的每个数，连同出处，都存在 [evidence/summary.json](evidence/summary.json)。

### 结果 1：一帧就是主循环跑一圈，30 FPS 时 33.3 毫秒

NVIDIA 的 Tracy 文档原话："One App Main loop zone contains one frame of the simulation."（一个 App Main loop 区段就是仿真的一帧。）一圈里依次是：后处理图（处理传感器数据）、时间轴更新（物理步就在这里面算）、渲染的 CPU 端（把这一帧交给 GPU 去画）。代码里，[`SimulationApp.update()`](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.simulation_app/isaacsim/simulation_app/simulation_app.py#L730-L746) 的说明就是 "Step the application forward by one frame"（让程序前进一帧）；NVIDIA 的 Nova Carter 基准脚本[在循环里调用它](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py#L241-L242) `--num-frames` 次（默认 600）。

FPS 数的就是每秒（墙上的钟）跑了几圈。基准记录器[在每一圈开始前记一次时间](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py#L131-L137)，报出 `Mean FPS = 1000 / 平均帧时间（毫秒）`。30 FPS 时，每一圈只有 1000 / 30 = 33.3 毫秒，物理、渲染、发布全部要在这段时间里做完。跑一圈不等于每台相机都拍了一张：Isaac Sim 6.0 起每个传感器可以按自己的频率（`tickRate`）渲染，物理也可能一圈补算好几步。

### 结果 2：一帧 40 毫秒就是 25 FPS，接着要么慢动作，要么帧率更低

贯穿全章的例子是一帧花了 40 毫秒墙钟时间，比预算多 6.7 毫秒：1000 / 40 = 25 FPS。物理每一步把仿真推进 1/60 秒（16.7 毫秒），这是 NVIDIA 基准脚本的 `physics_dt`（[第 159 行](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py#L159)）。要盖住 40 毫秒墙钟时间，物理得算 40 / 16.7 = 2.4 步。NVIDIA 的 Multi-Tick Rendering 文档和性能优化手册写了接下来会发生的两种情况：

| 路 | Isaac Sim 的做法 | 谁默认走这条路 | 一帧 40 毫秒时的结果 |
|---|---|---|---|
| 路一：不补 | 每帧只算一步物理，仿真时间落后于墙上的钟 | 带界面的完整版（`useFixedTimeStepping=true`） | 每 40 毫秒仿真只走 16.7 毫秒：实时因子 0.42，车像在放慢动作 |
| 路二：补 | 接下来几帧多算几步物理，直到仿真时间追上墙上的钟 | 无界面的 Python 脚本（`useFixedTimeStepping=false`） | 实时因子接近 1，但多算的步也要花时间，帧变长，FPS 掉到 25 以下 |

路二最多补多少，由 `minFrameRate` 管。手册原话：设高，帧率保住了，但 "simulated time falls behind wall-clock"（仿真时间落后墙钟）；设低，"simulated time closer to wall-clock at the cost of further reducing the visible frame rate"（仿真时间更贴近墙钟，代价是帧率更低）。所以一次低于 30 FPS 的运行，要把实时因子放在旁边看：明显小于 1 是慢动作，接近 1 是补齐了、帧率更低。

### 结果 3：30 FPS 这条线的来源，以及 30 FPS 只有半速的情况

30 FPS 是实时仿真常见的要求。从 Isaac Sim 的时钟看，这条线最可能有两个来源；NVIDIA 没有说过哪个具体要求出于哪个原因：

- **跟上墙上的钟。** 每帧把时间轴推进 1/30 秒时，30 帧就是墙钟 1 秒里仿真走 1 秒；25 帧只走 25 / 30 = 0.83 秒。按墙钟工作的机器人软件，看到的世界就晚了。
- **相机每秒 30 张。** NVIDIA Multi-Tick Rendering 的例子里，RGB 相机就是 30 Hz。每秒不到 30 帧，每帧最多渲染一次的传感器就凑不满每秒 30 张。

带界面的完整版默认每帧推进 1/60 秒（`timeCodesPerSecond` 为 60），要 60 FPS 才是实时，在那里 30 FPS 只有 30 / 60 = 0.50 倍速。ROS 2 节点也可以改用仿真时钟（`use_sim_time`，见 NVIDIA 的 ROS 2 Clock 文档），跟着仿真一起变慢。拿一次运行去比 30 之前，先定好三件事：每帧推进的仿真时间、相机要的频率、机器人软件用的时钟。NVIDIA 的记录器会报 `Real Time Factor`（实时因子，仿真时间 ÷ 墙钟时间，[app_frametime.py 第 171-174 行](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py#L171-L174)），每个 FPS 都和它一起报。

### 结果 4：显卡要有 RT Core；NC144lds_xl 是一整张 RTX PRO 6000

Isaac Sim [系统要求页](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html)原话："GPUs without RT Cores (A100, H100) are not supported."（没有 RT Core 的 GPU，如 A100、H100，不支持。）相机和激光雷达都是在 RT Core 上用光线追踪画出来的；NVIDIA 基准脚本里，Hawk 相机和激光雷达都是 render product（渲染产物）。

| 项目 | RTX 6000 Ada（上一代） | RTX PRO 6000 Blackwell Server Edition（NCv6） | 出处 |
|---|---|---|---|
| FP32，TFLOPS | 91.1 | 120（1.32 倍） | NVIDIA 产品页，2026 年 12 月 11 日读取 |
| 光线追踪，TFLOPS | 210.6 | 355（1.69 倍） | NVIDIA 产品页 |
| 显存 | 48 GB | 96 GB | NVIDIA 产品页 |
| RT Core 和 CUDA 核 | 本章不用 | 188 个第四代 RT Core，24,064 个 CUDA 核 | NVIDIA 产品页 |

| NCv6 规格（Microsoft Learn） | GPU | vCPU | 内存 | Linux 按用量计费，美元/小时（2026 年 12 月 18 日） |
|---|---|---|---|---|
| `Standard_NC144lds_xl_RTXPRO6000BSE_v6` | 1 张 96 GB | 144 | 264 GiB | 7.15（西班牙中部），7.70（东南亚） |
| `Standard_NC72lds_xl_RTXPRO6000BSE_v6` | 半张卡，48 GB | 72 | 132 GiB | 未查 |

先用整卡测出基线，再看半卡规格够不够。2026 年 12 月 18 日在我们查的订阅里，西班牙中部有 9 个 NCv6 规格，东南亚有 15 个，都包括 NC144lds_xl（[evidence/ncv6_skus_20261218.json](evidence/ncv6_skus_20261218.json)）。操作步骤第 3 步在你的订阅里做同样的查询。

### 结果 5：一张卡带的满配车数，以及 NCv6 最可能的瓶颈

贯穿例子的传感器负载，是按 NVIDIA 满配算的算术（每台 Nova Carter 1 个 3D 激光雷达、2 个 2D 激光雷达、4 对 Hawk 立体相机，共 8 张 1920×1200 相机画面）：一张画面 2,304,000 个像素，3 台车每帧 24 张、55,296,000 个像素，30 FPS 时每秒 720 张、1,658,880,000 个像素。每多一台车，每一帧就多一组画面要画。

NVIDIA 的基准 "ROS2 render & publishing speed" 跑的正好是一台这样的车：

| NVIDIA 基准页 | 服务器：RTX PRO 6000 BSE ×1 | 工作站：RTX PRO 6000，Core Ultra 9 285K，Ubuntu | 服务器比工作站 |
|---|---|---|---|
| Isaac Sim 6.2（页面 2026 年 10 月 14 日更新），服务器用 2 颗 Xeon 6 6960P | 37.30 FPS | 48.08 FPS | 低 22% |
| Isaac Sim 6.3（页面 2026 年 12 月 18 日更新），服务器用 2 颗 Xeon Platinum 8570；不能和 6.2 直接比 | 38.17 FPS | 46.69 FPS | 低 18% |

同一节还写明："Performance with fast CPUs will be limited by rendering speed"（CPU 快时，瓶颈在渲染速度），以及 "For server-grade hardware, simulating 4 Nova Carters with full sensor suites is feasible with 4x or 8x GPUs"（服务器上仿真 4 台满配的 Nova Carter，用 4 张或 8 张卡可行）。NVIDIA 的运行里，一张卡让一台满配的车保持在 30 FPS 以上；3 台满配的车，每帧画面是 3 倍。所以 3 台车先用一张卡测，Tracy 若显示瓶颈在 GPU，就减传感器或加卡。

卡够用以后，我们推断 NCv6 最可能卡在主线程的单核速度上，而不是核数。理由：App Main loop 的一圈在主线程上跑（Tracy 文档），核再多也缩短不了这一圈；NC144lds_xl 有 144 个 vCPU，手册说多数场景约 16 个线程最合适；NCv6 各规格用同一种主机 CPU，Intel Xeon 6（Granite Rapids，全核睿频最高 4.2 GHz，Microsoft Learn），换大规格只多给核，单核不会更快；NVIDIA 的服务器比用桌面 CPU 的工作站低 22%（6.2）或 18%（6.3）。NVIDIA 没有说明差距的原因，服务器和工作站的显卡版本也不一样，所以只有在 NCv6 上实测才能定。

两个利用率读数可以支持或推翻这个推断。`nvidia-smi` 的 GPU 利用率，是采样周期里有 kernel 在跑的时间占比（[NVIDIA nvidia-smi 文档](https://docs.nvidia.com/deploy/nvidia-smi/index.html)），不是用了多少算力：40% 表示采样周期里有 40% 的时间有 kernel 在跑，其余时间 GPU 在等。整机 CPU 利用率是所有核的平均，16 核机器上一个线程跑满 100%，整机只显示约 6%。所以 GPU 利用率低、整机 CPU 也低，正符合主线程一直在忙；用 Tracy 证实：

| Tracy 里慢的那一帧 | 瓶颈 | 怎么改 |
|---|---|---|
| 主线程上出现 `waitUntilDone` | CPU 在等 GPU 画完 | 减相机、降分辨率，或者加卡 |
| `PhysXUpdateNonRender` 下 `Thread waiting` 很长 | 物理 | 简化碰撞体、调物理线程，或改用 GPU 物理 |
| 都不是，主线程从头忙到尾 | 一个 CPU 核 | 换单核更快的 CPU；试 16 线程和异步渲染 |

### 结果 6：第一次实测的做法，以及每次运行要记下的九样

先用 1 台 `Standard_NC144lds_xl_RTXPRO6000BSE_v6`、1 个 Isaac Sim 进程、3 台机器人：先无界面跑，再按实际要用的方式带界面跑，两次都录 Tracy。两次都到 30 FPS、实时因子也满足要求，再在第二台 VM 上加第二份仿真；没到，就按上表读 Tracy，一次只改一处，再测。一台 VM 一个进程，也让各份仿真天然分开：内存各自独立，各占一整张卡。两个进程挤一张卡能跑，但卡和主机 CPU 是共用的，NVIDIA 文档只写了每份一张专用卡的做法（Isaac Sim v6.3.0 Docker README 里的 `GPU_DEVICE`）；两份放在同一台 VM 上时，给每份设不同的 `ROS_DOMAIN_ID`。

每次运行都记下这九样，不然两次结果没法比：

1. CPU 型号，比单核速度。
2. Isaac Sim 版本和启动方式：完整版默认用满所有线程，Python 脚本默认 16 个。版本不同，数就不能直接比：NVIDIA 自己 6.3 版的数也不能和 6.2 版直接比。
3. 每台机器人的传感器。
4. 物理算在 CPU 还是 GPU。
5. 用的哪个场景。
6. 时钟：每帧推进多少仿真时间、相机和激光雷达几赫兹、机器人软件用哪个钟，以及实时因子。
7. FPS 怎么量的，最好给逐秒帧率，看低于 30 的时间有多长。
8. 带不带界面，界面怎么看：本机显示器、远程桌面还是串流。
9. 仿真拿来做什么：按真实时间测机器人软件，30 FPS 就是硬要求；只生成训练用的图片，就不用实时。

### 耗时与费用

| 阶段 | 在哪里 | 耗时 | 费用 |
|---|---|---|---|
| 读 NVIDIA 文档和 Isaac Sim v6.0.0 源码，2026 年 12 月 11 日至 18 日 | 我们的工作机，无 GPU | 没有记录 | 没用 GPU |
| NCv6 的 `az vm list-skus`，2026 年 12 月 14 日和 18 日 | Azure CLI | 约 1 分钟 | 不收费 |
| NC144lds_xl 的零售价 API，2026 年 12 月 14 日和 18 日 | `curl` | 几秒 | 不收费 |
| `frame_budget.py` 的离线测试（第 1 步） | 你的机器，Python 3.9 或更高 | 不到 1 秒 | 不收费 |
| 第 4 步，如果你去跑：1 台 NC144lds_xl | Azure | 我们的估计，没有实测：安装加两次带 Tracy 的运行约 1 小时 | 按价目每小时 7.15 至 7.70 美元，Linux 按用量计费，只含计算；磁盘和网络另计 |

### 本章没有覆盖的

没有在 Azure 上量过 Isaac Sim 的帧率；3 台车在 NCv6 一张 RTX PRO 6000 上能跑多少帧，第 4 步跑之前不知道。没有测过远程桌面或串流下的带界面帧率。没有核对 NVIDIA 的 Azure 工作站镜像支持哪些 VM 规格。NVIDIA 文档里的图片只给链接，没有复制。

## 操作步骤

第 1 步只要 Python；第 2、3 步只读公开资料和你的订阅，不收费；第 4 步是在一台 VM 上的付费实测。

| 顺序 | 在哪里 | 做什么 | 命令 | 约需 |
|---|---|---|---|---|
| 1 | 你的机器，Python 3.9+ | 贯穿例子的算术和离线测试 | `python frame_budget.py --frame-ms 40` | 不到 1 秒 |
| 2 | 你的机器，Git | 读本章引用的 Isaac Sim v6.0.0 代码行 | `git clone --filter=blob:none --no-checkout ...` | 1 分钟 |
| 3 | Azure CLI | 你订阅里的 NCv6 规格和价目 | `az vm list-skus ...` 和 `curl` | 1 分钟 |
| 4 | 1 台 NC144lds_xl | NVIDIA 的 Nova Carter 基准，3 台车，无界面和带界面各一次，录 Tracy | `./python.sh standalone_examples/benchmarks/...` | 约 1 小时（估计） |
| 5 | 你的机器 | 你那次运行的逐秒帧率 | `python frame_budget.py --samples frametimes.json` | 不到 1 秒 |

**前提条件。** 第 1、5 步要 Python 3.9 或更高（只用标准库）。第 2 步要 Git。第 3 步要登录到你订阅的 Azure CLI。第 4 步要所选区域的 NCv6 配额，并按 NVIDIA 的[工作站安装](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_workstation.html)或[容器安装](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_container.html)在 VM 上装好 Isaac Sim；NVIDIA 的 [Azure 部署页](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_advanced_cloud_setup_azure.html)讲了它的 Azure 镜像和远程桌面连接。

### 1. 跑算术和离线测试

在本目录下：

```bash
python frame_budget.py --frame-ms 40
python -m unittest discover -s tests -v
```

第一条命令的预期输出：

```text
Target 30 FPS: 33.3 ms per frame
Frame 40.0 ms: 25.0 FPS, 6.7 ms over the budget
Physics step 1/60 s = 16.7 ms: 2.4 steps per frame to keep up with the wall clock
Real-time factor if each frame advances a fixed 1/60 s (full GUI default): 0.42
Real-time factor if each frame advances a fixed 1/30 s: 0.83
Sensor load, 3 robots x 8 camera images at 1920x1200: 24 images and 55,296,000 pixels per frame; 720 images and 1,658,880,000 pixels per second at 30 FPS
```

测试最后是 `Ran 8 tests` 和 `OK`。换成你自己的数试试：`python frame_budget.py --fps 30` 就是结果 3 里的半速情况（带界面默认步长下实时因子 0.50）；`--robots`、`--cameras`、`--width`、`--height` 改传感器负载。

### 2. 读本章引用的 Isaac Sim 代码行

```bash
git clone --filter=blob:none --no-checkout https://github.com/isaac-sim/IsaacSim.git
cd IsaacSim
git checkout 40316786340b3f034a229d9e12650df1ac0b68ab -- source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py
grep -n "num-frames\|non-headless\|physics_dt\|full_warehouse\|range(1, n_frames)" source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py
grep -n "frametime_ms =\|Mean FPS\|real_time_factor =" source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py
```

预期：基准脚本的第 36、38、150、159、241 行，记录器的第 132、165、172 行，和结果 1 到 3 里引用的一致。

### 3. 查你订阅里的 NCv6 和价目

```bash
az vm list-skus --location spaincentral --size Standard_NC --all --output table --query "[?contains(name, 'RTXPRO6000BSE')].{name:name, restrictions:length(restrictions)}"
curl -s "https://prices.azure.com/api/retail/prices?\$filter=armSkuName%20eq%20'Standard_NC144lds_xl_RTXPRO6000BSE_v6'%20and%20armRegionName%20eq%20'spaincentral'%20and%20priceType%20eq%20'Consumption'" | python -m json.tool | grep -E '"(productName|meterName|retailPrice|unitOfMeasure)"'
```

预期：一张 `Standard_NC*_RTXPRO6000BSE_v6` 规格表，你的订阅能部署的规格 `restrictions` 为 0；以及 NC144lds_xl 的四条价目（Linux、Windows 各有按用量和 Spot）。Linux 按用量那一条（productName 里没有 "Windows"，meterName 里没有 "Spot"）2026 年 12 月 18 日是 `"retailPrice": 7.15`。把 `spaincentral` 换成你的区域。

### 4. 在一台 NC144lds_xl 上跑 NVIDIA 的 Nova Carter 基准

我们没有跑过这一步。在 Isaac Sim 安装目录下，先按 NVIDIA 的说明为你的平台配好独立的 ROS 2 环境，再运行：

```bash
./python.sh standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py \
  --num-robots 3 --enable-3d-lidar 1 --enable-2d-lidar 2 --enable-hawks 4 \
  --backend-type JSONFileMetrics
./python.sh standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py \
  --num-robots 3 --enable-3d-lidar 1 --enable-2d-lidar 2 --enable-hawks 4 \
  --backend-type JSONFileMetrics --non-headless
```

第一条无界面（脚本默认），第二条带界面。NVIDIA 基准页上的命令是 `--num-robots 1`；`--num-robots 3` 是本章的贯穿例子。NVIDIA 基准页给的结果行是 `Mean FPS for phase: benchmark = <数值>`。记录器的测量值 `Mean FPS`、`Real Time Factor` 和列表 `App_Update Frametime Samples`（[app_frametime.py 第 158-174 行](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py#L158-L174)），在设置 `metrics_output_folder` 没指定别处时，写进系统临时目录下的指标文件（`base_benchmark.py` 第 132-137 行）；我们没有打开过这样的文件。按 NVIDIA 的 [Tracy 文档](https://docs.isaacsim.omniverse.nvidia.com/latest/utilities/debugging/profiling_performance.html)给每次运行录一份 Tracy 采样，并记下结果 6 的九样东西。用完停止或释放 VM，它运行时一直计费。

### 5. 算你那次运行的逐秒帧率

把指标文件里 `App_Update Frametime Samples` 这个列表复制到 `frametimes.json`（一个以毫秒为单位的 JSON 列表），然后：

```bash
python frame_budget.py --samples frametimes.json
```

假如一次运行的每一帧都是 40 毫秒、共两秒，预期输出：

```text
Frames 50, wall time 2.00 s, Mean FPS 25.000
Frames over the 33.3 ms budget: 50 of 50; slowest frame 40.0 ms
Whole seconds below 30 FPS: 2 of 2; lowest second 25 frames
```

`Mean FPS` 用的是记录器的公式，同一组样本算出来和基准脚本自己报的一样。

### 某一步停下来时

| 提示 | 原因 | 怎么办 |
|---|---|---|
| `frame_budget: the frame time or frame rate must be positive` | `--frame-ms` 或 `--fps` 是 0 或负数 | 传一个正数 |
| `frame_budget: frametimes.json must hold a JSON list of positive frame times in ms` | 文件里是整个指标文档，或者有非数字 | 只复制 `App_Update Frametime Samples` 这个列表 |
| `az vm list-skus` 没有 NCv6 那几行 | 这个区域没向你的订阅提供 NCv6 | 换一个区域，或申请开通和配额 |
| 第 4 步报 GPU 或驱动错误 | VM 镜像里的驱动不是 Isaac Sim 支持的版本 | 按 NVIDIA 系统要求页装对应版本的驱动 |
