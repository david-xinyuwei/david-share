# End-to-End Driving Model Training: DDP, Memory Bandwidth and the A100, H100 or H200 Choice

[![Example: run on CPU, 19 December 2026](https://img.shields.io/badge/example-run%20on%20CPU%2C%2019%20Dec%202026-2E7D32)](runs/2026-12-19-cpu/)
[![PyTorch 2.16.0 and ONNX Runtime 1.32.0](https://img.shields.io/badge/PyTorch%202.16.0%20%2B%20ONNX%20Runtime%201.32.0-EE4C2C)](example/requirements.txt)
[![GPU analysis: arithmetic on published numbers, not profiled](https://img.shields.io/badge/GPU%20analysis-arithmetic%2C%20not%20profiled-087A80)](evidence/summary.json)
[![GPUs: A100, H100, H200](https://img.shields.io/badge/GPUs-A100%20%7C%20H100%20%7C%20H200-76B900)](#result-6-a100-h100-or-h200-from-the-specifications)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

[中文](README-CN.md) · back to the [Azure-GPU-Selection-and-Capacity-Planning README](../README.md)

**Author**: Xinyu Wei (魏新宇) | AI Global Black Belt at Microsoft

## Purpose

Teams that train end-to-end driving models such as UniAD choose between A100, H100 and H200. From A100 to H100, dense BF16 compute grows 3.2 times and memory bandwidth 1.6 times, so whether a training step waits on compute or on memory decides which of the two numbers speeds it up. This chapter carries one small example, four camera pixels in and a steering angle out, through training on one process, DistributedDataParallel (DDP) on two, tensor parallelism, ONNX export, ONNX Runtime inference and INT8, all run on CPU. It then works out from NVIDIA's specifications and UniAD's own documentation, code and checkpoint where UniAD's GPU memory goes and which of its operations are limited by memory bandwidth on each GPU. That second part is arithmetic on published numbers, not a GPU profile.

Seven topics:

1. One training step on one process, and the same step on two processes with DDP.
2. Splitting the weights instead of the data: tensor parallelism.
3. From trained weights to the car: ONNX export, ONNX Runtime inference and INT8.
4. FLOPs per byte of training operations against the A100 and H100 lines.
5. Where UniAD's about 50 GB per GPU goes.
6. A100, H100 or H200 from the specifications, and how to tell the bottleneck from outside.
7. The GPUs public end-to-end driving models trained on, and the open-source stack with its licenses.

Results 1 to 7 cover them in order. Steps runs the arithmetic and the offline tests, then the six programs on your own CPU.

```mermaid
flowchart TB
  subgraph DATA["Running example"]
    direction LR
    IN["4 frames, 4 pixels each<br/>pixel under the lane centre = 1"]
    Y["driver's steering angles<br/>-20, -10, 10, 20 degrees"]
  end
  subgraph TRAIN["Training: PyTorch 2.16.0 on CPU"]
    direction LR
    ONE["train_one.py<br/>1 process, Linear 4 to 1<br/>30 SGD steps"]
    DDP["train_ddp.py<br/>2 processes with DDP<br/>gradients averaged by all-reduce"]
    TP["split_w.py<br/>2 processes, 2 weights each<br/>halves added by all-reduce"]
  end
  subgraph CAR["Deployment: ONNX Runtime 1.32.0 on CPU"]
    direction LR
    EXP["export_onnx.py<br/>steer.onnx, 1 Gemm"]
    INF["infer.py<br/>frame in, angle out"]
    Q["quantize_int8.py<br/>INT8 weights"]
  end
  DATA --> ONE
  ONE --> DDP
  DDP -- "steer.pt" --> TP
  DDP -- "steer.pt" --> EXP
  EXP -- "steer.onnx" --> INF
  EXP -- "steer.onnx" --> Q
```

What the figure shows: the six programs of [example/](example/) in the order [run_all.sh](example/run_all.sh) runs them, and the files they hand on. `train_ddp.py` writes the trained weights to `steer.pt`, which `split_w.py` and `export_onnx.py` read; `export_onnx.py` writes `steer.onnx`, which `infer.py` and `quantize_int8.py` read. Every box ran on CPU on 19 December 2026. It is an original diagram of this folder's programs.

Five things to know before you start. The six programs ran on a 32-vCPU machine (WSL2, Ubuntu 24.04, Python 3.12.3, PyTorch 2.16.0+cpu, ONNX 1.23.2, ONNX Runtime 1.32.0) with the gloo backend; on GPUs the code is the same except for the nccl backend and the device. Results 4 to 6 are arithmetic on NVIDIA's product pages and performance guide and on UniAD's documentation, configuration and code: no GPU was used, so the memory-bandwidth conclusion is an inference. GPU figures are the SXM versions (A100 80GB SXM, H100 SXM, H200 SXM); NVIDIA lists H100 and H200 BF16 with sparsity, and the dense figure used here is half of it. UniAD is cited at commit `609ee083` of its v2.0 branch, and its stage-1 checkpoint was counted from the Hugging Face download (765,335,380 bytes, not in this repository). Sources were read on 18 and 19 December 2026; every quotation on this page is in [evidence/sources.json](evidence/sources.json) with its URL, date and the SHA-256 of what we read.

## Results

Seven results, in the order of the topics:

1. One process: the gradient at step 1 is [10.0, 5.0, -5.0, -10.0], and after 30 steps the weights are [-20.0, -10.0, 10.0, 20.0], the driver's angles. Two processes with DDP: each sees two of the four clips and computes a different gradient, [20.0, 0.0, -10.0, 0.0] and [0.0, 10.0, 0.0, -20.0]; the all-reduce averages them to the single-process gradient, so both processes end with the weights of one process. UniAD's official training wraps its model in the same DistributedDataParallel.
2. Tensor parallelism: each process holds two of the four weights and computes half of each sum, [0.0, -5.0] and [10.0, 5.0]; one all-reduce adds them to [10.0, 0.0], the answer of the whole model.
3. The export holds one Gemm operator with the weights [-20.0, -10.0, 10.0, 20.0]. ONNX Runtime returns 10.0, 0.0 and -20.0 degrees for three frames, 8.7 microseconds per frame on that CPU. INT8 stores the weights as [-127, -64, 64, 127] with one scale of 0.1575, and the 10-degree answer becomes 10.0787.
4. A100's line is 153 FLOPs per byte and H100's 295 (dense BF16 TFLOPS divided by memory bandwidth). NVIDIA's examples sit far under both: ReLU 0.25, layer normalization under 10. Counted the same way in BF16, the linear layers of UniAD's BEV encoder reach 128 and 170: on H100 even they fall under the line and wait on memory. UniAD's published recipe is FP32, which by PyTorch's default runs those layers on FP32 CUDA cores, where they are above the line; activations and normalization are under it either way. Inference from arithmetic, not profiled.
5. UniAD's stage-1 checkpoint holds 100,064,714 numbers; weights, gradients and AdamW states take at most 1.6 GB of the about 50 GB per GPU that UniAD's documentation gives. Cutting the clip from 5 frames to 3 saves about 20 GB, about 10 GB per frame: memory follows the camera frames kept for the backward pass, not the weights.
6. From A100 to H100, dense BF16 compute grows 3.2 times and memory bandwidth 1.6 times, both with 80 GB. H200 keeps H100's compute and has 141 GB at 4.8 TB/s, 2.4 times A100's bandwidth. If the same BF16 training step runs about 1.6 times faster on H100 than on A100, memory bandwidth limits it; near 3.2 times, compute does.
7. UniAD trained on 8 A100 GPUs, VAD on 8 RTX 3090, SparseDrive on 8 RTX 4090 and DiffusionDrive on 8 4090, by their own documentation and papers; none of the four mentions H100. Apollo, Autoware and openpilot run on the car, MMDetection3D and UniAD train the models, CARLA simulates, and nuScenes is data under CC BY-NC-SA 4.0, for non-commercial use.

<img src="images/flops-per-byte-a100-h100.png" width="900" alt="Horizontal bars on a log scale of FLOPs per byte moved to or from GPU memory, with dashed lines at 153 for A100 and 295 for H100. Under both lines: this chapter's example 0.19, ReLU 0.25, linear layer at batch 1 1, max pooling 2.25, layer normalization under 10, and the BEV encoder's 256-to-256 linear layer over 40,000 cells 128. Between the lines: the BEV encoder's 256-to-512 feed-forward layer 170. Above both: NVIDIA's linear layer at batch 512, 315.">

What the figure shows: Result 4. Each bar is one operation's FLOPs per byte; a bar that ends left of a dashed line is limited by memory bandwidth on that GPU. The bars from NVIDIA's Table 1 are its FP16 values; the two BEV encoder bars use the same counting on UniAD's stage-1 encoder sizes in BF16; the example is FP32. It is an original chart drawn by [make_figures.py](make_figures.py) from [evidence/summary.json](evidence/summary.json); nothing in it was measured on a GPU.

Where they come from: the outputs of Results 1 to 3 are the files in [runs/2026-12-19-cpu/](runs/2026-12-19-cpu/), written by [example/run_all.sh](example/run_all.sh) on 19 December 2026; [runs/2026-12-19-fresh-venv/run.json](runs/2026-12-19-fresh-venv/run.json) records the same programs run again in a new virtual environment built from [example/requirements.txt](example/requirements.txt). The checkpoint count of Result 5 is [runs/2026-12-19-uniad-checkpoint/](runs/2026-12-19-uniad-checkpoint/). NVIDIA's specifications and performance guide, UniAD's documentation, configuration and code at commit `609ee083`, PyTorch 2.16's documentation, the three papers, the GitHub records of the open-source projects and the nuScenes pages are quoted in [evidence/sources.json](evidence/sources.json). [roofline.py](roofline.py) computes every derived number from those two places into [evidence/summary.json](evidence/summary.json), and [tests/test_chapter.py](tests/test_chapter.py) checks them.

### Result 1: one process and two processes with DDP reach the same weights

The running example has four frames, one from each of four driving clips, each four pixels wide; the pixel under the lane centre is 1. The driver's steering angles for these frames are -20, -10, 10 and 20 degrees, negative to the left. The model is one linear layer without bias: the angle is the sum of the pixels times four weights, which start at 0. [train_one.py](example/train_one.py) trains it for 30 steps of SGD with learning rate 1.0 on the mean squared error:

```bash
python train_one.py
```

```text
gradient at step 1 [10.0, 5.0, -5.0, -10.0]
weights after step 1 [-10.0, -5.0, 5.0, 10.0]
weights after step 2 [-15.0, -7.5, 7.5, 15.0]
weights after step 3 [-17.5, -8.75, 8.75, 17.5]
weights after step 30 [-20.0, -10.0, 10.0, 20.0]
```

The gradient of the first weight is 2 × (0 − (−20)) × 1 ÷ 4 = 10: the error of 20 degrees, times 2 from the square, times the pixel value 1, divided by the 4 frames. SGD subtracts the gradient times the learning rate, so the weights move to [-10, -5, 5, 10] after one step and settle on the driver's angles.

[train_ddp.py](example/train_ddp.py) is the same program with three changes: line 7 starts the process group, line 28 lets `DistributedSampler` split the four clips between the processes, and line 34 wraps the model in `DistributedDataParallel`. `torchrun` starts two processes; on CPU they talk over gloo, on GPUs over nccl.

```bash
torchrun --nproc_per_node=2 train_ddp.py
```

```text
[process 0] got clips [1, 3]
[process 1] got clips [2, 4]
[process 0] own gradient [20.0, 0.0, -10.0, 0.0]
[process 1] own gradient [0.0, 10.0, 0.0, -20.0]
[process 0] gradient after sync [10.0, 5.0, -5.0, -10.0]
[process 1] gradient after sync [10.0, 5.0, -5.0, -10.0]
[process 0] weights after step 1 [-10.0, -5.0, 5.0, 10.0]
[process 1] weights after step 1 [-10.0, -5.0, 5.0, 10.0]
[process 0] weights after step 2 [-15.0, -7.5, 7.5, 15.0]
[process 1] weights after step 2 [-15.0, -7.5, 7.5, 15.0]
[process 0] weights after step 3 [-17.5, -8.75, 8.75, 17.5]
[process 1] weights after step 3 [-17.5, -8.75, 8.75, 17.5]
[process 0] weights after step 30 [-20.0, -10.0, 10.0, 20.0]
[process 1] weights after step 30 [-20.0, -10.0, 10.0, 20.0]
[process 0] 2 new frames, each process alone [10.0, 0.0]
[process 1] 2 new frames, each process alone [10.0, 0.0]
saved steer.pt
```

`DistributedSampler` gives every second clip to each process: clips 1 and 3 to process 0, clips 2 and 4 to process 1. Each process computes a gradient from its own two clips, and DDP's all-reduce averages the two: (20 + 0) ÷ 2 = 10 for the first weight, the same as one process with all four clips. PyTorch's DDP notes: “When gradients in one bucket are all ready, the Reducer kicks off an asynchronous allreduce on that bucket to calculate mean of gradients across all processes.” Both processes then take the same step, so their copies of the model stay identical, and either one can answer a new frame alone.

UniAD trains the same way. Its launcher `tools/uniad_dist_train.sh` starts `torchrun` with at most 8 processes per machine (lines 10–11 and 25–33); `tools/train.py` sets `distributed = True` for that launcher (lines 161–165); `mmdet_train.py` wraps the model in `MMDistributedDataParallel` (lines 66–74), which mmcv 1.6.1 defines as “class MMDistributedDataParallel(DistributedDataParallel):”. PyTorch recommends DDP over `DataParallel` even on one machine: “It is recommended to use DistributedDataParallel, instead of this class, to do multi-GPU training, even if there is only a single node.”

### Result 2: tensor parallelism splits the weights and adds the halves

DDP gives every process a whole copy of the model. When a layer is too large for one GPU, its weights are split instead. [split_w.py](example/split_w.py) loads the trained weights; process 0 keeps the first two, process 1 the last two, and each computes its part of the two new frames [0, 0, 1, 0] and [0, 0.5, 0.5, 0]:

```bash
torchrun --nproc_per_node=2 split_w.py
```

```text
[process 0] holds weights [-20.0, -10.0], half result [0.0, -5.0]
[process 1] holds weights [10.0, 20.0], half result [10.0, 5.0]
[process 0] after adding [10.0, 0.0]
[process 1] after adding [10.0, 0.0]
```

For the second frame, process 0 has 0.5 × (−10) = −5 and process 1 has 0.5 × 10 = 5; the all-reduce on line 22 adds them to 0, the same [10.0, 0.0] that a whole model gives in Result 1. Neither half is an answer, so the layer cannot pass its output on until the all-reduce returns: tensor parallelism exchanges data inside every split layer, while DDP exchanges gradients once per step.

### Result 3: ONNX export, ONNX Runtime inference and INT8

[export_onnx.py](example/export_onnx.py) turns `steer.pt` into `steer.onnx`, [infer.py](example/infer.py) runs it with ONNX Runtime, and [quantize_int8.py](example/quantize_int8.py) stores the weights as 8-bit integers:

```bash
python export_onnx.py
python infer.py
python quantize_int8.py
```

```text
[torch.onnx] Obtain model graph for `Linear(in_features=4, out_features=1, bias=False)` with `torch.export.export(..., strict=False)`...
[torch.onnx] Obtain model graph for `Linear(in_features=4, out_features=1, bias=False)` with `torch.export.export(..., strict=False)`... [OK]
[torch.onnx] Run decompositions...
[torch.onnx] Run decompositions... [OK]
[torch.onnx] Translate the graph into ONNX...
[torch.onnx] Translate the graph into ONNX... [OK]
[torch.onnx] Optimize the ONNX graph...
[torch.onnx] Optimize the ONNX graph... [OK]
operator Gemm
weights [-20.0, -10.0, 10.0, 20.0]
```

```text
frame [0, 0, 1, 0] -> steering 10.0 degrees
frame [0, 0.5, 0.5, 0] -> steering 0.0 degrees
frame [1, 0, 0, 0] -> steering -20.0 degrees
10000 frames in a row: 8.7 microseconds per frame on average
```

```text
operators ['DynamicQuantizeLinear', 'Mul', 'MatMulInteger', 'Cast', 'Mul']
weight_Transposed_scale [0.15748031437397003]
weight_Transposed_zero_point [0]
weight_Transposed_quantized [-127, -64, 64, 127]
INT8: frame [0, 0, 1, 0] -> steering 10.0787 degrees
INT8: frame [0, 0.5, 0.5, 0] -> steering 0.0 degrees
INT8: frame [1, 0, 0, 0] -> steering -20.0 degrees
```

The exported file holds the four trained weights as one Gemm (matrix multiply) operator. The time per frame varies between runs: 8.7 microseconds here and 10.5 in the second run in a new environment. INT8 keeps one scale for the weights: the largest weight, 20, maps to 127, so the scale is 20 ÷ 127 = 0.1575. The weight 10 becomes 10 ÷ 0.1575 = 63.5, rounded to 64, and 64 × 0.1575 = 10.0787, so the 10-degree frame comes back 0.0787 degrees off. Each INT8 weight takes 1 byte instead of 4 in FP32.

### Result 4: training operations against the A100 and H100 lines

NVIDIA's performance guide gives the rule: “an algorithm is math limited on a given processor if the algorithm’s arithmetic intensity is higher than the processor’s ops:byte ratio. Conversely, an algorithm is memory limited if its arithmetic intensity is lower than the processor’s ops:byte ratio.” Arithmetic intensity is the FLOPs an operation does per byte it reads from and writes to GPU memory; ops:byte is the GPU's peak FLOPs per second divided by its memory bandwidth in bytes per second. [roofline.py](roofline.py) computes the lines from NVIDIA's product pages:

```bash
python roofline.py
```

```text
GPU       BF16 TFLOPS (dense)  FP32 TFLOPS  bandwidth TB/s  memory GB  ops:byte BF16  ops:byte FP32
A100 SXM  312                  19.5         2.039           80         153            9.6
H100 SXM  989.5                67           3.35            80         295            20.0
H200 SXM  989.5                67           4.8             141        206            14.0
H100 over A100: BF16 compute 3.2x, memory bandwidth 1.6x, memory capacity 1.0x
H200 over A100: BF16 compute 3.2x, memory bandwidth 2.4x, memory capacity 1.8x
H200 over H100: BF16 compute 1.0x, memory bandwidth 1.4x, memory capacity 1.8x
NVIDIA Table 1, FLOPs per byte (FP16): ReLU 0.25, max pooling 2.25, layer normalization < 10, linear batch 1: 1, linear batch 512: 315
Same counting, BEV encoder over 40,000 cells (BF16): linear 256 to 256: 128, feed-forward 256 to 512: 170
This chapter's example, one frame in FP32: 7 FLOPs / 36 bytes = 0.19 FLOPs per byte
UniAD stage-1 checkpoint: 100,064,714 numbers; weights + gradients + AdamW states at most 1.6 GB (1.1 GB with the frozen image backbone)
UniAD, per GPU: stage 1 about 50 GB with 5 frames, about 30 GB with 3: about 10 GB per frame; stage 2 about 17 GB
```

The H100 line is 989.5 ÷ 3.35 = 295 FLOPs per byte, the A100 line 312 ÷ 2.039 = 153. H100's compute grew faster than its bandwidth, so its line moved right: an operation needs about twice as many FLOPs per byte to keep an H100 busy as it needs for an A100.

NVIDIA's Table 1 (“Limiters assume FP16 data and an NVIDIA V100 GPU.”) lists ReLU at 0.25, max pooling at 2.25 and layer normalization under 10 FLOPs per byte, and adds that “many common operations have low arithmetic intensities”. These sit far under both lines on any of the three GPUs. The linear layers are the high end, and their FLOPs per byte depend on their sizes. A matrix product of an m × k input with k × n weights does 2mkn FLOPs and, with each operand read once and the result written once, moves 2(mk + kn + mn) bytes in BF16; that counting gives NVIDIA's own 315 for 512 × 1024 × 4096 and 1 for batch 1. UniAD's stage-1 BEV encoder has 6 layers over a 200 × 200 grid, 40,000 cells of 256 numbers each, with a 512-wide feed-forward (`base_track_map.py` lines 38–43, 167 and 189). Its 256-to-256 linear layers come to 128 FLOPs per byte and its 256-to-512 feed-forward to 170. On A100 the feed-forward is above the line; on H100 both are below it, so on H100 the encoder's largest matrix products also wait on memory. This chapter's own example does 7 FLOPs (4 multiplications, 3 additions) per 36 bytes (4 pixels, 4 weights, 1 result, 4 bytes each), 0.19 FLOPs per byte.

The lines above are for BF16 or FP16 training on Tensor Cores. UniAD's two configuration files contain no fp16 setting, so its published recipe trains in FP32, with PyTorch 2.0.1 (`docs/INSTALL.md` line 12). Whether FP32 matrix products use Tensor Cores (as TF32) is a PyTorch setting; its CUDA notes: “The flag below controls whether to allow TF32 on matmul. This flag defaults to False” (from PyTorch 1.12 on), and “The flag below controls whether to allow TF32 on cuDNN. This flag defaults to True.” So by default the encoder's linear layers run on FP32 CUDA cores, and the convolutions of the image backbone as TF32. On FP32 CUDA cores the lines are 9.6 for A100 (19.5 TFLOPS) and 20.0 for H100 (67), and every operation moves twice the bytes of BF16: the linear layers come to 64 and 85 FLOPs per byte, above those lines, while activations and normalization stay far under them. Mixed-precision training puts the linear layers back under H100's BF16 line.

Limits: the counting assumes each operand travels between memory and the chip once; it leaves out caches, fused kernels, attention, the image backbone and data loading. It shows which side of the line an operation is on; only a profiler on the GPU shows how a training step's time splits.

### Result 5: UniAD's GPU memory follows the camera frames, not the weights

UniAD's documentation gives the memory per GPU for its two training stages, on 8 A100 GPUs:

- “The first-stage training takes ~ 50 GB GPU memory, ~ 2 days for 6 epochs on 8 A100 GPUs.”
- “To save GPU memory, you can change `queue_length=5` to `3` which will slightly degrade the tracking performance. Then the training would take ~30 GB GPU memory and is affordable for `V100 GPUs (32GB version)`.” A 30 GB run on a 32 GB card makes these per-GPU figures.
- “The second-stage training takes ~ 17 GB GPU memory, ~ 4 days for 20 epochs on 8 A100 GPUs.”

[uniad_params.py](uniad_params.py) counts the numbers in the released stage-1 checkpoint (loaded with `weights_only=True`, so no code in the file runs):

```bash
python uniad_params.py uniad_base_track_map.pth
```

```text
file uniad_base_track_map.pth, sha256 73cd9134feebae2ac42f6f30d651f4fc20247fee2b399bdf05d67386264907ad
torch 2.16.0+cpu
top-level keys ['meta', 'optimizer', 'state_dict']
floating-point numbers in state_dict: 100,064,714, 0.40 GB
  img_backbone: 44,410,238
  seg_head: 28,987,418
  pts_bbox_head: 21,804,837
  img_neck: 3,278,592
  query_interact: 659,968
  memory_bank: 461,568
  query_embedding: 461,312
  reference_points: 771
  criterion: 10
at 16 bytes per number (FP32 weight 4 + gradient 4 + two AdamW states 8): 1.6 GB
with img_backbone frozen (4 bytes for its numbers, 16 for the rest): 1.1 GB
```

The file's SHA-256 equals the hash Hugging Face lists for it. At 16 bytes per number, weights, gradients and AdamW's two states take at most 1.6 GB, about 3% of the 50 GB; stage 1 freezes the image backbone (`freeze_img_backbone=True`, `base_track_map.py` line 113), which brings it to 1.1 GB. The other 48 GB or so is, by our reading of UniAD's code, mostly what the forward pass keeps for the backward pass. One training step on one GPU is one sample (`samples_per_gpu=1`, line 484), a clip of 5 frames (`queue_length = 5`, line 49), and nuScenes has 6 cameras: 30 camera images. `forward_track_train` runs every frame of the clip through `_forward_single_frame_train` (`uniad_track.py` lines 511, 535 and 554), and in stage 1 the BEV encoder runs with gradients (lines 347–349), so the intermediate results of all 5 frames stay in memory until the backward pass. PyTorch's autograd notes: “Some operations need intermediary results to be saved during the forward pass in order to execute the backward pass.” UniAD's own numbers show the size: 5 frames to 3 saves about 20 GB, about 10 GB per frame, against at most 1.6 GB for the whole weight side.

Stage 2 trains more modules and still needs only about 17 GB. Its clip has 3 frames (`base_e2e.py` line 41), it freezes the image backbone, the neck and the BEV encoder (lines 106–109), and it runs the frozen encoder inside `torch.no_grad()` (`uniad_track.py` lines 343–346), which, in PyTorch's words, “will reduce memory consumption for computations that would otherwise have requires_grad=True”. Frames kept for the backward pass are what costs memory; frames run without gradients cost far less.

<img src="images/uniad-gpu-memory.png" width="900" alt="Horizontal bars of GPU memory per GPU. Stage 1 with 5 frames per sample: about 50 GB, of which at most 1.6 GB, in red, is weights, gradients and AdamW states and the rest is blue. Stage 1 with 3 frames: about 30 GB, the same red part. Stage 2 with 3 frames and the BEV encoder frozen: about 17 GB in grey, not split. A dashed line marks 80 GB, one A100 or H100.">

What the figure shows: UniAD's three approximate memory figures, with the weight side of the stage-1 checkpoint in red. The split is arithmetic on the checkpoint count, not a measurement of GPU memory, and the stage-2 bar is not split because its checkpoint was not counted. An original chart drawn by [make_figures.py](make_figures.py).

### Result 6: A100, H100 or H200 from the specifications

| GPU (SXM) | Dense BF16 TFLOPS | FP32 TFLOPS | Memory bandwidth | Memory | Line (BF16 FLOPs per byte) |
|---|---|---|---|---|---|
| A100 80GB SXM | 312 | 19.5 | 2,039 GB/s | 80 GB HBM2e | 153 |
| H100 SXM | 989.5 (1,979 with sparsity) | 67 | 3.35 TB/s | 80 GB | 295 |
| H200 SXM | 989.5 (1,979 with sparsity) | 67 | 4.8 TB/s | 141 GB HBM3e | 206 |

<img src="images/a100-h100-h200.png" width="900" alt="Grouped bars relative to A100 SXM. Dense BF16 compute: A100 1.0x at 312 TFLOPS, H100 3.2x at 989.5, H200 3.2x at 989.5. Memory bandwidth: A100 1.0x at 2.039 TB/s, H100 1.6x at 3.35, H200 2.4x at 4.8. Memory capacity: A100 1.0x at 80 GB, H100 1.0x at 80, H200 1.8x at 141.">

What the figure shows: the table relative to A100. NVIDIA writes that H200 has “nearly double the capacity of the NVIDIA H100 GPU with 1.4X more memory bandwidth”, and labels its H200 figures preliminary. An original chart drawn by [make_figures.py](make_figures.py).

A training step limited by memory bandwidth runs at most 1.6 times faster on H100 than on A100; one limited by compute, at most 3.2 times faster in BF16 and 3.4 times in FP32 on CUDA cores (67 ÷ 19.5). To find out which applies, run the same step (same batch, precision and software) on both and compare the time per step. Near 1.6 times points to memory bandwidth, near the compute ratio to compute, and well under 1.6 times to something outside the GPU's memory and compute, such as data loading, communication between GPUs or the CPU. From H100 to H200 compute stays the same and bandwidth grows 1.4 times, so a step that speeds up by about 1.4 times there was waiting on memory. Result 5 adds a second reason for H200: at about 10 GB per frame, a longer clip or a second sample per GPU grows the 50 GB of UniAD's stage 1, and 141 GB leaves room for that on one GPU. Both readings are our inference from the specifications; we did not run them.

### Result 7: public end-to-end models and the open-source stack

| Model | GPUs used for training, in the authors' words | Source |
|---|---|---|
| UniAD | “~ 2 days for 6 epochs on 8 A100 GPUs” (stage 1) | UniAD `docs/TRAIN_EVAL.md` |
| VAD | “VAD is trained for 60 epochs on 8 NVIDIA GeForce RTX 3090 GPUs with batch size 1 per GPU.” | arXiv 2303.12077 |
| SparseDrive | “All experiments are conducted on 8 NVIDIA RTX 4090 24GB GPUs.” | arXiv 2405.19620 |
| DiffusionDrive | “DiffusionDrive is trained on navtrain split from scratch for 100 epochs with AdamW optimizer on 8 NVIDIA 4090 GPUs with total batch size of 512” | arXiv 2411.15139 |

None of the four texts mentions H100. These are the training setups the authors report, not a survey of what teams use.

| Project | What it is, in its own words | Part of the stack | License |
|---|---|---|---|
| [Apollo](https://github.com/ApolloAuto/apollo) | “An open autonomous driving platform” | software on the car; its `modules` folder has perception, prediction, planning and control | Apache-2.0 |
| [Autoware](https://github.com/autowarefoundation/autoware) | “Autoware is the world's leading open-source autonomous driving framework.” | software on the car | Apache-2.0 |
| [openpilot](https://github.com/commaai/openpilot) | “openpilot is an operating system for robotics.” | driver assistance on the car | MIT |
| [MMDetection3D](https://github.com/open-mmlab/mmdetection3d) | “MMDetection3D is an open source object detection toolbox based on PyTorch, towards the next-generation platform for general 3D detection.” | training code; UniAD installs `mmdet3d==1.0.0rc6` | Apache-2.0 |
| [UniAD](https://github.com/OpenDriveLab/UniAD) | “[CVPR 2023 Best Paper Award] Planning-oriented Autonomous Driving” | training code, end-to-end | Apache-2.0 |
| [CARLA](https://github.com/carla-simulator/carla) | “CARLA is an open-source simulator for autonomous driving research.” | simulation | MIT |
| [nuScenes](https://www.nuscenes.org/nuscenes) | data from “(6 cameras, 1 LIDAR, 5 RADAR, GPS, IMU)”; “the cameras run at 12Hz” | training data | CC BY-NC-SA 4.0: “available for non-commercial use subject to the Terms of Use below.” |

The code licenses are as GitHub reported them on 19 December 2026; the nuScenes license is from its [Terms of Use](https://www.nuscenes.org/terms-of-use). Check the data terms before a model trained on nuScenes goes into a product.

### Time and cost

| Stage | Where it ran | Time | Cost |
|---|---|---|---|
| The six programs, `example/run_all.sh`, 19 December 2026 | a 32-vCPU machine, WSL2, Ubuntu 24.04, no GPU | 23 s; 22 s in the second run | no GPU, no Azure charge |
| `pip install -r example/requirements.txt` into a new virtual environment | the same machine | 40 s | none |
| `uniad_params.py` on the downloaded checkpoint (765,335,380 bytes) | the same machine | 19 s after the download | none |
| Reading NVIDIA's pages, UniAD's code, the papers and the project pages, 18 and 19 December 2026 | our workstation | not recorded | none |
| Step 1: `roofline.py` and the offline tests | your machine, Python 3.9 or later | under 1 second | none |

### What this chapter does not cover

No GPU was used. No training step of UniAD or any other BEV model was timed or profiled on A100, H100 or H200, so Results 4 to 6 are arithmetic on published numbers, and the speed-up readings in Result 6 are untested. The stage-2 checkpoint was not counted. The example has four weights: it shows how DDP, tensor parallelism, export and quantization work, not how fast they are. Communication between machines, data loading and the image backbone are not analyzed.

## Steps

Step 1 needs only Python; Steps 2 and 3 run the six programs on a CPU; Steps 4 and 5 are optional.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine, Python 3.9+ | The arithmetic and the offline tests | `python roofline.py` and `python -m unittest discover -s tests -v` | under 1 second |
| 2 | Linux or WSL2, Python 3.12 | A virtual environment with PyTorch 2.16.0 for CPU, ONNX and ONNX Runtime | `pip install -r example/requirements.txt` | 40 s |
| 3 | the same | The six programs | `bash example/run_all.sh out` | 23 s |
| 4 | the same, optional | Count UniAD's stage-1 checkpoint | `python uniad_params.py uniad_base_track_map.pth` | 765 MB download, then 19 s |
| 5 | any machine with matplotlib, optional | Redraw the three figures | `python make_figures.py` | a few seconds |

**Prerequisites.** Git. Python 3.9 or later for Step 1 (standard library only). For Steps 2 to 4, Linux or WSL2 with Python 3.12 and `python3-venv`; the programs ran on Ubuntu 24.04 under WSL2. Steps 2 to 4 download Python packages and the checkpoint from the internet, and none of the steps needs a GPU or an Azure subscription.

### 1. Run the arithmetic and the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning
cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/Driving-Model-Training-Memory-Bandwidth-and-DDP
python roofline.py
python -m unittest discover -s tests -v
```

`python roofline.py` prints the block shown in Result 4. The tests end with `Ran 16 tests` and `OK`: they check that the saved outputs match these pages, that every derived number follows from [evidence/sources.json](evidence/sources.json) and the outputs in `runs/`, and that every quotation on this page is in that file.

### 2. Install PyTorch for CPU, ONNX and ONNX Runtime

From the same folder:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r example/requirements.txt
```

The last line of pip's output starts with `Successfully installed` and lists `torch-2.16.0+cpu`, `onnx-1.23.2`, `onnxruntime-1.32.0` and `onnxscript-0.7.2`; [requirements.txt](example/requirements.txt) takes PyTorch from its CPU index.

### 3. Run the six programs

```bash
bash example/run_all.sh out
for f in 01_train_one 02_train_ddp 03_split_w 04_export_onnx 06_quantize_int8; do
  cmp -s out/$f.txt runs/2026-12-19-cpu/$f.txt && echo "$f same as the saved run"
done
```

Expected output:

```text
01_train_one exit=0
02_train_ddp exit=0
03_split_w exit=0
04_export_onnx exit=0
05_infer exit=0
06_quantize_int8 exit=0
RUN_ALL=PASS
01_train_one same as the saved run
02_train_ddp same as the saved run
03_split_w same as the saved run
04_export_onnx same as the saved run
06_quantize_int8 same as the saved run
```

`out/` then holds each program's output as in Results 1 to 3; `out/05_infer.txt` differs from the saved run only in the time per frame. To run one program at a time, go to `example/` and use the commands shown in Results 1 to 3 in their order: `train_ddp.py` writes `steer.pt`, which `split_w.py` and `export_onnx.py` need.

### 4. Count UniAD's stage-1 checkpoint (optional)

With the virtual environment of Step 2 active:

```bash
curl -L -o uniad_base_track_map.pth https://huggingface.co/OpenDriveLab/UniAD2.0_R101_nuScenes/resolve/main/ckpts/uniad_base_track_map.pth
sha256sum uniad_base_track_map.pth
python uniad_params.py uniad_base_track_map.pth
```

Expected: `sha256sum` prints `73cd9134feebae2ac42f6f30d651f4fc20247fee2b399bdf05d67386264907ad`, and `uniad_params.py` prints the block shown in Result 5. [runs/2026-12-19-uniad-checkpoint/run.json](runs/2026-12-19-uniad-checkpoint/run.json) records that run.

### 5. Redraw the figures (optional)

```bash
pip install matplotlib
python make_figures.py
```

Expected: three lines `wrote images/flops-per-byte-a100-h100.png`, `wrote images/uniad-gpu-memory.png` and `wrote images/a100-h100-h200.png`. The figures were drawn with matplotlib 3.10.8 from [evidence/summary.json](evidence/summary.json); to change a number, change [evidence/sources.json](evidence/sources.json) or an output in `runs/`, then `python roofline.py --write-summary` before drawing.

### If a step stops

| You see | Cause | What to do |
|---|---|---|
| `RUN_ALL=FAIL`, every step `exit=127`, and `python: command not found` or `torchrun: command not found` in `out/01_train_one.err.txt` | The virtual environment of Step 2 is not active | Run `. .venv/bin/activate`, then Step 3 again |
| `FileNotFoundError: [Errno 2] No such file or directory: 'steer.pt'` | `split_w.py` or `export_onnx.py` ran before `train_ddp.py` | Run `torchrun --nproc_per_node=2 train_ddp.py` first, in the same folder |
| `FileNotFoundError: [Errno 2] No such file or directory: 'uniad_base_track_map.pth'` | The checkpoint is not in the folder you run from | Run the `curl` line of Step 4 there, or pass the file's path |
| `ModuleNotFoundError: No module named 'matplotlib'` | Step 5 on a Python without matplotlib | `pip install matplotlib` |
| `sha256sum` prints a different hash | The download is incomplete or another file | Download again; the size is 765,335,380 bytes |
