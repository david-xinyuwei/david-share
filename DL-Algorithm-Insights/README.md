# DL Algorithm Insights

One algorithm or systems topic per folder, explained in depth, from the math and data layout down to kernels and clusters, and checked with experiments.

[Back to the main page](../README.md)

## Systems: from kernels to clusters

| Project | What it covers |
|---|---|
| [GPU-Kernel-Stack-And-Toolchain](GPU-Kernel-Stack-And-Toolchain/) | How one line of PyTorch reaches the GPU: operators, kernels, data layout and the full toolchain, with measured runs on Azure H100 and MI300X |
| [Attention-Memory-And-Parallelism](Attention-Memory-And-Parallelism/) | From KV-cache layout to 32 GPUs: attention, memory and parallelism |
| [Correctness-Training-And-Evaluation](Correctness-Training-And-Evaluation/) | Why a running system is not yet a valid conclusion: correctness, MTP, online RL and evaluation |

## Training, distillation and evaluation

| Project | What it covers |
|---|---|
| [Diffusion-Models](Diffusion-Models/) | Diffusion step distillation (40 to 8 steps), LoRA fuse_lora vs set_adapters quality impact, and image similarity metrics (MSE, SSIM, LPIPS, FID, CLIP) in one folder |
| [Multi-Expert-OPD-Distillation](Multi-Expert-OPD-Distillation/) | How DeepSeek-V4 merges 10+ experts with on-policy distillation, verified on Azure |

## Removed or merged

On 7 December 2026 these folders were removed or merged so that each topic has one maintained project.

| Folder | What it covered | Where it is now |
|---|---|---|
| KV-Cache-5D-Layout | Why precision, paging and physical memory layout are three different things, and what "5D" actually rearranges | Merged into [Attention-Memory-And-Parallelism](Attention-Memory-And-Parallelism/) as [KV-Cache-5D-Layout/](Attention-Memory-And-Parallelism/KV-Cache-5D-Layout/) |
| Tile-Layout-MLIR-Lowering | How a GPU kernel written in Python becomes machine code: tile, layout, MLIR, NVVM and ROCDL (in Chinese) | Merged into [GPU-Kernel-Stack-And-Toolchain](GPU-Kernel-Stack-And-Toolchain/) as [Tile-Layout-MLIR-Lowering/](GPU-Kernel-Stack-And-Toolchain/Tile-Layout-MLIR-Lowering/) |
| Long-Context-Efficient-Attention | Long-context efficient attention: CSA + HCA from DeepSeek-V4 | Merged into [Attention-Memory-And-Parallelism](Attention-Memory-And-Parallelism/) as [Long-Context-Efficient-Attention/](Attention-Memory-And-Parallelism/Long-Context-Efficient-Attention/) |
| Gated-DeltaNet-Linear-Attention | Gated DeltaNet: from softmax attention to linear attention with the delta rule | Merged into [Attention-Memory-And-Parallelism](Attention-Memory-And-Parallelism/) as [Gated-DeltaNet-Linear-Attention/](Attention-Memory-And-Parallelism/Gated-DeltaNet-Linear-Attention/) |
| Diffusion-Distillation | Training a student model to do in 8 steps what a teacher model does in 40 | Merged into [Diffusion-Models](Diffusion-Models/) as [Diffusion-Distillation/](Diffusion-Models/Diffusion-Distillation/) |
| LoRA-Merge-Quality-Impact | fuse_lora vs set_adapters: quality impact on diffusion models | Merged into [Diffusion-Models](Diffusion-Models/) as [LoRA-Merge-Quality-Impact/](Diffusion-Models/LoRA-Merge-Quality-Impact/) |
| Image-Similarity-Metrics | How similar are two images? MSE, SSIM, LPIPS, FID and CLIP score compared | Merged into [Diffusion-Models](Diffusion-Models/) as [Image-Similarity-Metrics/](Diffusion-Models/Image-Similarity-Metrics/) |
| Benchmark-Contamination-Detection | How to tell whether an LLM has already seen the test set | Merged into [Correctness-Training-And-Evaluation](Correctness-Training-And-Evaluation/) as [Benchmark-Contamination-Detection/](Correctness-Training-And-Evaluation/Benchmark-Contamination-Detection/) |
