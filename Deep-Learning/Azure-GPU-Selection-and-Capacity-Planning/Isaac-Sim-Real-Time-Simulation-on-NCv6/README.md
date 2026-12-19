# Isaac Sim Robot Simulation on Azure NCv6: Implementation and Sizing

[![Isaac Sim source: v6.0.0](https://img.shields.io/badge/Isaac%20Sim%20source-v6.0.0-76B900)](https://github.com/isaac-sim/IsaacSim/tree/40316786340b3f034a229d9e12650df1ac0b68ab)
[![GPU: RTX PRO 6000 BSE (NCv6)](https://img.shields.io/badge/GPU-RTX%20PRO%206000%20BSE%20(NCv6)-76B900)](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nc-rtxpro6000-bse-v6-series)
[![Evidence: documentation and arithmetic, no Azure run](https://img.shields.io/badge/evidence-docs%20%2B%20arithmetic%2C%20no%20Azure%20run-087A80)](evidence/summary.json)
[![Python 3.9+ standard library](https://img.shields.io/badge/Python-3.9%2B%20stdlib-3776AB)](frame_budget.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

[中文](README-CN.md) · back to the [Azure-GPU-Selection-and-Capacity-Planning README](../README.md)

**Author**: Xinyu Wei (魏新宇) | Microsoft AI Lead Senior System Engineer

Other channels: [WeChat Channels (视频号) 大魏聊科技](../../../README.md#video-explainers-in-chinese-视频号), Chinese video 「Isaac Sim上Azure实现与资源评估」 · [WeChat Official Account (公众号) article](https://mp.weixin.qq.com/s/0bYi1mT9evPWFWxbiwrhPw), Chinese · [LinkedIn post](https://www.linkedin.com/feed/update/urn:li:share:7539706145826045953/)

## Purpose

This chapter is a working guide to NVIDIA Isaac Sim robot simulation on Azure and to sizing the GPU VM for it: how many AMRs (autonomous mobile robots) one VM and one GPU simulate in real time at 30 frames per second (FPS). It covers what NVIDIA's documentation and source code, Microsoft Learn and the Azure price list settle, carries one example through every step (three Nova Carter robots with NVIDIA's full sensor set, and a frame that takes 40 ms), and gives the run that settles the rest on one `Standard_NC144lds_xl_RTXPRO6000BSE_v6` VM. We have not run Isaac Sim on Azure.

Six topics:

1. What 30 FPS measures in Isaac Sim, and the time one frame gets.
2. The two outcomes when a frame takes 40 ms: slow motion, or catch-up steps and a lower frame rate.
3. Where a 30 FPS line most likely comes from, and when 30 FPS is only half speed.
4. The Azure VM for Isaac Sim, and why H100 and A100 do not qualify.
5. Full-sensor robots per GPU in NVIDIA's benchmark, and NCv6's most likely bottleneck once the GPUs keep up.
6. The first test on Azure, and the facts each run records.

Results 1 to 6 cover them in order. Steps runs the arithmetic offline, checks NCv6 in your subscription and runs NVIDIA's benchmark on one VM.

```mermaid
flowchart TB
  subgraph VM["Proposed test VM, not run: Standard_NC144lds_xl_RTXPRO6000BSE_v6"]
    direction TB
    MAIN["Isaac Sim process<br/>main thread on one Xeon 6 core<br/>one pass of the App Main loop = one frame"]
    PHYS["PhysX on CPU threads<br/>3 Nova Carter robots<br/>physics step 1/60 s"]
    RTX["RTX PRO 6000 BSE, RT Cores<br/>24 camera images and<br/>9 lidar scans per frame"]
    ROS["ROS 2 bridge<br/>sensor topics out, cmd_vel in"]
    MAIN --> PHYS
    MAIN --> RTX
    RTX --> ROS
  end
  REC["NVIDIA benchmark recorder<br/>Mean FPS, Real Time Factor,<br/>per-frame times"]
  TRACY["Tracy capture<br/>which part of the frame is slow"]
  MAIN -. "timestamp before every frame" .-> REC
  MAIN -. "profile" .-> TRACY
```

What the figure shows: the test in Step 4, which we have not run. One Isaac Sim process on one VM loads NVIDIA's warehouse scene and three Nova Carter robots. Its main thread runs one pass of the App Main loop per frame: physics for the three robots, then rendering on the GPU's RT Cores for every camera and lidar (eight 1920×1200 camera images and three lidars per robot in NVIDIA's full sensor set), then publishing over the ROS 2 bridge. NVIDIA's benchmark recorder takes a timestamp before every frame and reports Mean FPS and the real-time factor; a Tracy capture shows which part of a slow frame took the time. It is an original diagram drawn from NVIDIA's benchmark script and Tracy page, not a picture of a run.

Five things to know before you start: no number here was measured on Azure; they are NVIDIA's, Microsoft's or arithmetic that [`frame_budget.py`](frame_budget.py) reproduces. Isaac Sim code is cited at tag v6.0.0 (commit `40316786`). NVIDIA's benchmark numbers come from the Isaac Sim 6.2 documentation; on 18 December 2026 NVIDIA republished that page for 6.3 with a new measurement start and a different server CPU, and states that 6.3 numbers are not comparable with 6.2. Region availability comes from one subscription on 14 and 18 December 2026, so yours may differ. Prices are Linux pay-as-you-go list prices from the Azure Retail Prices API, read again on 18 December 2026.

## Results

Six results, in the order of the topics:

1. One frame is one pass of Isaac Sim's main loop; at 30 FPS each pass has 33.3 ms.
2. A 40 ms frame is 25 FPS. Physics then needs 2.4 steps of 16.7 ms to keep up with the wall clock, so the simulation either falls behind (real-time factor 0.42, slow motion) or catches up and the frame rate drops further.
3. 30 FPS keeps pace with the wall clock only if each frame advances 1/30 s of simulated time. The full Isaac Sim GUI advances 1/60 s per frame by default, so 30 FPS there runs at half speed (real-time factor 0.50). Report the real-time factor next to every FPS.
4. Isaac Sim needs RT Cores, so A100 and H100 are not supported. NCv6's RTX PRO 6000 Blackwell Server Edition has 188 of them. `Standard_NC144lds_xl_RTXPRO6000BSE_v6` is one 96 GB GPU and 144 vCPUs at USD 7.15 per hour in Spain Central and USD 7.70 in Southeast Asia.
5. NVIDIA measured one full-sensor Nova Carter at 37.30 FPS on one server RTX PRO 6000 and 48.08 FPS on a workstation (Isaac Sim 6.2 documentation), and writes that four full-sensor Nova Carters are feasible with 4 or 8 GPUs. Three full-sensor robots are 24 camera images per frame. Once the GPUs keep up, the likely limit on NCv6 is the main thread's single-core speed; this is an inference to be checked with Tracy.
6. The first test is one NC144lds_xl VM, one Isaac Sim process and three robots, headless and then with the GUI, with a Tracy capture and nine facts recorded for every run.

<img src="images/frame-budget-and-nvidia-ros2.png" width="900" alt="Two panels. Left: the frame budget at 30 FPS is 33.3 ms; the example frame takes 40 ms, which is 25 FPS; one physics step is 16.7 ms, so physics needs 2.4 steps per frame to keep up; not catching up gives a real-time factor of 0.42, and 30 FPS with the GUI's default 1/60 s step is a real-time factor of 0.5. Right: NVIDIA's ROS2 render and publishing speed for one full-sensor Nova Carter on one RTX PRO 6000: Isaac Sim 6.2 server 37.30 and workstation 48.08 FPS, Isaac Sim 6.3 server 38.17 and workstation 46.69 FPS, against a dashed 30 FPS mark; NVIDIA states that four full-sensor Nova Carters are feasible with 4 or 8 GPUs.">

What the figure shows: on the left, Results 1 and 2 in milliseconds: the 33.3 ms budget, the 40 ms example frame and the 16.7 ms physics step, with the real-time factors that follow. On the right, Result 5: NVIDIA's own ROS2 render and publishing speed for one full-sensor Nova Carter on one RTX PRO 6000, from the Isaac Sim 6.2 and 6.3 benchmarks pages, against the 30 FPS line. It is an original chart drawn from [evidence/summary.json](evidence/summary.json); nothing in it was measured on Azure.

Where they come from: NVIDIA's [Tracy page](https://docs.isaacsim.omniverse.nvidia.com/latest/utilities/debugging/profiling_performance.html), [Multi-Tick Rendering](https://docs.isaacsim.omniverse.nvidia.com/latest/sensors/isaacsim_sensors_multitick_rendering.html), [Performance Optimization Handbook](https://docs.isaacsim.omniverse.nvidia.com/latest/reference_material/sim_performance_optimization_handbook.html), [requirements](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html) and benchmarks pages for [6.2](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/reference_material/benchmarks.html) and [latest (6.3)](https://docs.isaacsim.omniverse.nvidia.com/latest/reference_material/benchmarks.html), read from 11 to 18 December 2026; the Isaac Sim source at [v6.0.0](https://github.com/isaac-sim/IsaacSim/tree/40316786340b3f034a229d9e12650df1ac0b68ab); NVIDIA's [RTX PRO 6000 Blackwell Server Edition page](https://www.nvidia.com/en-us/data-center/rtx-pro-6000-blackwell-server-edition/); Microsoft Learn's [NC_RTXPRO6000BSE_v6 page](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nc-rtxpro6000-bse-v6-series); our `az vm list-skus` query of 18 December 2026 ([evidence/ncv6_skus_20261218.json](evidence/ncv6_skus_20261218.json)) and the Retail Prices API on 18 December 2026 ([evidence/retail_prices_20261218.json](evidence/retail_prices_20261218.json)). Every number of the results is stored with its source in [evidence/summary.json](evidence/summary.json).

### Result 1: one frame is one pass of the main loop, 33.3 ms at 30 FPS

NVIDIA's Tracy page: "One App Main loop zone contains one frame of the simulation." One pass runs the post-processing graph (sensor data), the timeline update, where the physics steps run, and the CPU side of rendering, which hands the frame to the GPU. In code, [`SimulationApp.update()`](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.simulation_app/isaacsim/simulation_app/simulation_app.py#L730-L746) is documented as "Step the application forward by one frame", and NVIDIA's Nova Carter benchmark [calls it in a loop](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py#L241-L242) `--num-frames` times (default 600).

FPS counts these passes in wall-clock time. The benchmark recorder [takes a timestamp before every pass](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py#L131-L137) and reports `Mean FPS = 1000 / mean frame time in ms`. At 30 FPS each pass has 1000 / 30 = 33.3 ms for physics, rendering and publishing together. A pass does not mean every camera rendered: since Isaac Sim 6.0 each sensor can render at its own rate (`tickRate`), and physics can run several steps in one pass.

### Result 2: a 40 ms frame is 25 FPS, then slow motion or a lower frame rate

The running example is a frame that takes 40 ms of wall-clock time, 6.7 ms over the budget: 1000 / 40 = 25 FPS. Each physics step advances the simulation by 1/60 s (16.7 ms), the `physics_dt` of NVIDIA's benchmark ([line 159](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py#L159)). To cover 40 ms of wall-clock time, physics needs 40 / 16.7 = 2.4 steps. NVIDIA's Multi-Tick Rendering page and Performance Optimization Handbook describe the two things that can happen:

| Path | What Isaac Sim does | Default for | Result for the 40 ms frame |
|---|---|---|---|
| Path 1: do not catch up | One physics step per frame; simulated time falls behind the wall clock | Full GUI (`useFixedTimeStepping=true`) | Simulation advances 16.7 ms per 40 ms: real-time factor 0.42, the robots move in slow motion |
| Path 2: catch up | Extra physics steps run in the next frames until simulated time reaches the wall clock | Standalone Python (`useFixedTimeStepping=false`) | Real-time factor near 1, but the extra steps take time, so frames get longer and FPS drops below 25 |

`minFrameRate` sets how far Path 2 may go. The handbook: setting it high keeps the frame rate but "simulated time falls behind wall-clock", setting it low keeps "simulated time closer to wall-clock at the cost of further reducing the visible frame rate". A run below 30 FPS therefore needs the real-time factor beside it: clearly below 1 is slow motion, close to 1 is a run that caught up at a lower frame rate.

### Result 3: where the 30 FPS line comes from, and when 30 FPS is half speed

A 30 FPS line is a common real-time requirement. Isaac Sim's clocks give it two likely origins; NVIDIA does not state either as the reason for any particular requirement:

- **Keep pace with the wall clock.** If each frame advances the timeline by 1/30 s, 30 frames are 1 simulated second per wall-clock second; 25 frames are 25 / 30 = 0.83 s. Robot software that runs on the wall clock then sees a world that is late.
- **A 30 Hz camera.** NVIDIA's Multi-Tick Rendering example uses an RGB camera at 30 Hz. Below 30 frames per second, a sensor that renders at most once per frame cannot deliver 30 images per second.

The full GUI advances 1/60 s per frame by default (`timeCodesPerSecond` 60), so it is real time only at 60 FPS, and 30 FPS there is 30 / 60 = 0.50 of real time. A ROS 2 node can instead follow simulated time (`use_sim_time`, NVIDIA's ROS 2 Clock page) and slow down with the simulation. Before judging a run against 30, settle three things: the step each frame advances, the rate the cameras need and the clock the robot software uses. NVIDIA's recorder reports `Real Time Factor` (simulated time / wall-clock time, [app_frametime.py lines 171-174](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py#L171-L174)); report it with every FPS.

### Result 4: the GPU needs RT Cores; NC144lds_xl is one whole RTX PRO 6000

Isaac Sim's [requirements page](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html): "GPUs without RT Cores (A100, H100) are not supported." Cameras and lidars are rendered by ray tracing on RT Cores; in NVIDIA's benchmark script both the Hawk cameras and the lidars are render products.

| Item | RTX 6000 Ada (previous generation) | RTX PRO 6000 Blackwell Server Edition (NCv6) | Source |
|---|---|---|---|
| FP32, TFLOPS | 91.1 | 120 (1.32×) | NVIDIA product pages, read 11 December 2026 |
| Ray tracing, TFLOPS | 210.6 | 355 (1.69×) | NVIDIA product pages |
| Memory | 48 GB | 96 GB | NVIDIA product pages |
| RT Cores and CUDA cores | not used here | 188 fourth-generation RT Cores, 24,064 CUDA cores | NVIDIA product page |

| NCv6 size (Microsoft Learn) | GPU | vCPUs | Memory | Linux pay-as-you-go, USD per hour (18 December 2026) |
|---|---|---|---|---|
| `Standard_NC144lds_xl_RTXPRO6000BSE_v6` | 1 × 96 GB | 144 | 264 GiB | 7.15 (Spain Central), 7.70 (Southeast Asia) |
| `Standard_NC72lds_xl_RTXPRO6000BSE_v6` | half a GPU, 48 GB | 72 | 132 GiB | not checked |

Start with the whole GPU and measure; try the half-GPU size only after the whole GPU has a baseline. In the subscription we checked on 18 December 2026, Spain Central offered 9 NCv6 sizes and Southeast Asia 15, both including NC144lds_xl ([evidence/ncv6_skus_20261218.json](evidence/ncv6_skus_20261218.json)). Step 3 runs the same check in your subscription.

### Result 5: full-sensor robots per GPU, and NCv6's most likely bottleneck

The running example's sensor load is arithmetic on NVIDIA's full sensor set (one 3D lidar, two 2D lidars and four Hawk stereo pairs per Nova Carter, eight camera images at 1920×1200): one image is 2,304,000 pixels, three robots are 24 images and 55,296,000 pixels per frame, and at 30 FPS that is 720 images and 1,658,880,000 pixels per second. Each added robot adds a set of images to every frame.

NVIDIA's benchmark "ROS2 render & publishing speed" runs exactly one such robot:

| NVIDIA benchmarks page | Server: RTX PRO 6000 BSE ×1 | Workstation: RTX PRO 6000, Core Ultra 9 285K, Ubuntu | Server against workstation |
|---|---|---|---|
| Isaac Sim 6.2 (page updated 14 October 2026), server with two Xeon 6 6960P | 37.30 FPS | 48.08 FPS | 22% lower |
| Isaac Sim 6.3 (page updated 18 December 2026), server with two Xeon Platinum 8570; not comparable with 6.2 | 38.17 FPS | 46.69 FPS | 18% lower |

The same section states: "Performance with fast CPUs will be limited by rendering speed" and "For server-grade hardware, simulating 4 Nova Carters with full sensor suites is feasible with 4x or 8x GPUs." One GPU kept one full-sensor robot above 30 FPS in NVIDIA's runs; three full-sensor robots triple the images per frame. So for three robots, measure one GPU first and expect to reduce sensors or add GPUs if Tracy shows the GPU is the bottleneck.

Once the GPUs keep up, our inference is that NCv6 is most likely limited by the main thread's single-core speed, not by its core count. The reasons: one App Main loop pass runs on the main thread (Tracy page), so more cores do not shorten it; NC144lds_xl has 144 vCPUs while the handbook says about 16 threads suit most scenes; every NCv6 size uses the same Intel Xeon 6 host CPU (Granite Rapids, all-core turbo up to 4.2 GHz, Microsoft Learn), so a larger size adds cores, not single-core speed; and NVIDIA's server ran 22% (6.2) or 18% (6.3) below a workstation with a desktop CPU. NVIDIA does not give a reason for that gap, and the server and workstation also differ in GPU edition, so only a run on NCv6 settles it.

Two utilization readings support or refute the inference. `nvidia-smi` GPU utilization is the share of the sample period in which a kernel was running ([NVIDIA's nvidia-smi documentation](https://docs.nvidia.com/deploy/nvidia-smi/index.html)), not the share of compute in use: 40% means a kernel was running for 40% of the sample period, and the GPU waited the rest. Whole-machine CPU utilization averages all cores, so one thread at 100% on 16 cores shows about 6%. Low GPU utilization with low CPU utilization therefore fits a busy main thread; Tracy confirms it:

| What Tracy shows in a slow frame | Bottleneck | What to change |
|---|---|---|
| `waitUntilDone` on the main thread | The CPU is waiting for the GPU to finish rendering | Fewer or smaller cameras, or more GPUs |
| Long `Thread waiting` under `PhysXUpdateNonRender` | Physics | Simpler colliders, physics threads, or GPU physics |
| Neither, the main thread is busy throughout | One CPU core | A CPU with faster cores; try 16 threads and asynchronous rendering |

### Result 6: the first test and the nine facts each run records

Start with one `Standard_NC144lds_xl_RTXPRO6000BSE_v6`, one Isaac Sim process and three robots: run headless first, then with the GUI viewed the way you will use it, and record a Tracy capture for both. If both reach 30 FPS at the real-time factor you need, add a second simulation on a second VM; if not, read the Tracy capture with the table above, change one thing and run again. One process per VM also keeps simulations apart: separate memory and a whole GPU each. Two processes on one GPU can run, but share the GPU and the host CPU, and NVIDIA documents only one dedicated GPU per instance (`GPU_DEVICE` in the Isaac Sim v6.3.0 Docker README); if they share a VM, give each a different `ROS_DOMAIN_ID`.

Record these nine facts with every run, or two runs cannot be compared:

1. The CPU model, for single-core speed.
2. The Isaac Sim version and how it was started: the full app uses all threads by default, a standalone Python script 16. NVIDIA's own 6.3 numbers are not comparable with 6.2.
3. The sensors on each robot.
4. Whether physics runs on the CPU or the GPU.
5. The scene.
6. The clocks: the step each frame advances, the camera and lidar rates, the clock the robot software uses, and the real-time factor.
7. How FPS was measured, preferably per second, to show how long the run stayed below 30.
8. Headless or GUI, and how the GUI was viewed: local display, remote desktop or livestream.
9. What the simulation is for: testing robot software in real time makes 30 FPS a hard requirement; generating training images does not need real time.

### Time and cost

| Stage | Where it ran | Time | Cost |
|---|---|---|---|
| Reading NVIDIA's documentation and Isaac Sim v6.0.0 source, 11 to 18 December 2026 | our workstations, no GPU | not recorded | no GPU used |
| `az vm list-skus` for NCv6, 14 and 18 December 2026 | Azure CLI | about 1 minute | no charge |
| Retail Prices API for NC144lds_xl, 14 and 18 December 2026 | `curl` | seconds | no charge |
| Offline tests of `frame_budget.py` (Step 1) | your machine, Python 3.9 or later | under 1 second | no charge |
| Step 4, if you run it: one NC144lds_xl | Azure | our estimate, not measured: about 1 hour for the install and two runs with Tracy | USD 7.15 to 7.70 per hour at list price, Linux pay-as-you-go, compute only; disks and network are billed separately |

### What this chapter does not cover

No Isaac Sim frame rate was measured on Azure; the frame rate of three robots on one RTX PRO 6000 on NCv6 is unknown until Step 4 runs. The GUI over remote desktop or livestream and its frame rate were not tested. NVIDIA's Azure workstation image and the VM sizes it supports were not checked. NVIDIA's documentation images are linked, not copied.

## Steps

Step 1 needs only Python; Steps 2 and 3 read public sources and your subscription at no cost; Step 4 is the paid run on one VM.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine, Python 3.9+ | The running example's arithmetic and the offline tests | `python frame_budget.py --frame-ms 40` | under 1 second |
| 2 | your machine, Git | Read the Isaac Sim v6.0.0 lines this chapter cites | `git clone --filter=blob:none --no-checkout ...` | 1 minute |
| 3 | Azure CLI | NCv6 sizes in your subscription and the list price | `az vm list-skus ...` and `curl` | 1 minute |
| 4 | one NC144lds_xl VM | NVIDIA's Nova Carter benchmark with three robots, headless and with the GUI, with Tracy | `./python.sh standalone_examples/benchmarks/...` | about 1 hour (estimate) |
| 5 | your machine | Per-second FPS of your run | `python frame_budget.py --samples frametimes.json` | under 1 second |

**Prerequisites.** Python 3.9 or later for Steps 1 and 5 (standard library only). Git for Step 2. Azure CLI signed in to your subscription for Step 3. For Step 4, NCv6 quota in your chosen region and Isaac Sim installed on the VM by [NVIDIA's workstation installation](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_workstation.html) or [container installation](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_container.html); NVIDIA's [Azure deployment page](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_advanced_cloud_setup_azure.html) covers its Azure images and remote desktop access.

### 1. Run the arithmetic and the offline tests

From this folder:

```bash
python frame_budget.py --frame-ms 40
python -m unittest discover -s tests -v
```

Expected output of the first command:

```text
Target 30 FPS: 33.3 ms per frame
Frame 40.0 ms: 25.0 FPS, 6.7 ms over the budget
Physics step 1/60 s = 16.7 ms: 2.4 steps per frame to keep up with the wall clock
Real-time factor if each frame advances a fixed 1/60 s (full GUI default): 0.42
Real-time factor if each frame advances a fixed 1/30 s: 0.83
Sensor load, 3 robots x 8 camera images at 1920x1200: 24 images and 55,296,000 pixels per frame; 720 images and 1,658,880,000 pixels per second at 30 FPS
```

The tests end with `Ran 8 tests` and `OK`. Try your own numbers: `python frame_budget.py --fps 30` shows the half-speed case of Result 3 (real-time factor 0.50 with the GUI default step), and `--robots`, `--cameras`, `--width` and `--height` change the sensor load.

### 2. Read the cited Isaac Sim lines

```bash
git clone --filter=blob:none --no-checkout https://github.com/isaac-sim/IsaacSim.git
cd IsaacSim
git checkout 40316786340b3f034a229d9e12650df1ac0b68ab -- source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py
grep -n "num-frames\|non-headless\|physics_dt\|full_warehouse\|range(1, n_frames)" source/standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py
grep -n "frametime_ms =\|Mean FPS\|real_time_factor =" source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py
```

Expected: the benchmark lines 36, 38, 150, 159 and 241, and the recorder lines 132, 165 and 172, as quoted in Results 1 to 3.

### 3. Check NCv6 in your subscription and the list price

```bash
az vm list-skus --location spaincentral --size Standard_NC --all --output table --query "[?contains(name, 'RTXPRO6000BSE')].{name:name, restrictions:length(restrictions)}"
curl -s "https://prices.azure.com/api/retail/prices?\$filter=armSkuName%20eq%20'Standard_NC144lds_xl_RTXPRO6000BSE_v6'%20and%20armRegionName%20eq%20'spaincentral'%20and%20priceType%20eq%20'Consumption'" | python -m json.tool | grep -E '"(productName|meterName|retailPrice|unitOfMeasure)"'
```

Expected: a table of `Standard_NC*_RTXPRO6000BSE_v6` sizes with `restrictions` 0 where your subscription may deploy them, and four price items for NC144lds_xl (Linux and Windows, each pay-as-you-go and Spot); the Linux pay-as-you-go item (product name without "Windows", meter name without "Spot") showed `"retailPrice": 7.15` on 18 December 2026. Replace `spaincentral` with your region.

### 4. Run NVIDIA's Nova Carter benchmark on one NC144lds_xl

Not run by us. From the Isaac Sim installation directory, after NVIDIA's standalone ROS 2 setup for your platform:

```bash
./python.sh standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py \
  --num-robots 3 --enable-3d-lidar 1 --enable-2d-lidar 2 --enable-hawks 4 \
  --backend-type JSONFileMetrics
./python.sh standalone_examples/benchmarks/benchmark_robots_nova_carter_ros2.py \
  --num-robots 3 --enable-3d-lidar 1 --enable-2d-lidar 2 --enable-hawks 4 \
  --backend-type JSONFileMetrics --non-headless
```

The first command runs headless (the script's default), the second with the GUI. NVIDIA's command on the benchmarks page uses `--num-robots 1`; `--num-robots 3` is the running example. NVIDIA's benchmarks page shows the result line as `Mean FPS for phase: benchmark = <value>`. The recorder's measurements, `Mean FPS`, `Real Time Factor` and the list `App_Update Frametime Samples` ([app_frametime.py lines 158-174](https://github.com/isaac-sim/IsaacSim/blob/40316786340b3f034a229d9e12650df1ac0b68ab/source/extensions/isaacsim.benchmark.services/isaacsim/benchmark/services/datarecorders/app_frametime.py#L158-L174)), go to a metrics file in the system temporary folder unless the setting `metrics_output_folder` names another (`base_benchmark.py` lines 132-137); we have not opened such a file. Record a Tracy capture of each run as NVIDIA's [Tracy page](https://docs.isaacsim.omniverse.nvidia.com/latest/utilities/debugging/profiling_performance.html) describes, and write down the nine facts of Result 6. Stop or deallocate the VM when you finish; it is billed while it runs.

### 5. Count per-second FPS of your run

Copy the `App_Update Frametime Samples` list from the metrics file into `frametimes.json` (a JSON list of milliseconds), then:

```bash
python frame_budget.py --samples frametimes.json
```

Expected for a run whose frames all took 40 ms for two seconds:

```text
Frames 50, wall time 2.00 s, Mean FPS 25.000
Frames over the 33.3 ms budget: 50 of 50; slowest frame 40.0 ms
Whole seconds below 30 FPS: 2 of 2; lowest second 25 frames
```

`Mean FPS` uses the recorder's formula, so it matches the benchmark's own value for the same samples.

### If a step stops

| Message | Cause | What to do |
|---|---|---|
| `frame_budget: the frame time or frame rate must be positive` | `--frame-ms` or `--fps` was 0 or negative | Pass a positive number |
| `frame_budget: frametimes.json must hold a JSON list of positive frame times in ms` | The file holds the whole metrics document or a non-number | Copy only the list of `App_Update Frametime Samples` |
| `az vm list-skus` returns no NCv6 row | The region does not offer NCv6 to your subscription | Try another region, or request access and quota |
| Step 4 stops with a GPU or driver error | The VM image lacks a driver that Isaac Sim supports | Follow NVIDIA's requirements page for the driver version |
