# Deep Learning

Projects on training, fine-tuning, serving and measuring models: fine-tuning and reinforcement learning, inference optimization, precision and quantization, GPU selection on NVIDIA and AMD, and distributed training. Most were run on Azure GPU VMs. Each folder is a self-contained project with its own README.

[Back to the main page](../README.md)

- [Fine-tuning, RL and alignment](#fine-tuning-rl-and-alignment)
- [Inference optimization and serving](#inference-optimization-and-serving)
- [Model sizing, deployment and evaluation on Azure](#model-sizing-deployment-and-evaluation-on-azure)
- [Precision and quantization](#precision-and-quantization)
- [GPUs and clusters](#gpus-and-clusters)
- [Training efficiency and distributed training](#training-efficiency-and-distributed-training)
- [Model architecture and concepts](#model-architecture-and-concepts)
- [Removed or merged](#removed-or-merged)

## Fine-tuning, RL and alignment

| Project | What it covers |
|---|---|
| [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) | Complete guide to fine-tuning and alignment: SFT hyperparameters, SFT/ReFT/RLHF/DPO/PPO compared, LoRA/QLoRA/GaLore, DPO theory and practice |
| [LLM-RL-Training-and-Reasoning](LLM-RL-Training-and-Reasoning/) | RL training and reasoning: PPO and GRPO, reward design, the DeepSeek-R1 training architecture, and SFT + GRPO code with training logs |
| [AI-Foundry-Custom-Code-Training](AI-Foundry-Custom-Code-Training/) | Foundry Custom Code Training: hello world, SFT and GRPO with your own script, data and container on managed GPU compute |
| [AIPC-Decision-Model-Finetune](AIPC-Decision-Model-Finetune/) | Fine-tuning a decision model, which picks an answer instead of generating text, and optimizing its inference on the edge |
| [AIPC-Agent-Training](AIPC-Agent-Training/) | Agent training flywheel for AI PCs |

## Inference optimization and serving

| Project | What it covers |
|---|---|
| [Speculative-Decoding](Speculative-Decoding/) | Speculative decoding for open-model deployment: when to enable it, and MTP, DFlash 2 and draft-model adaptation compared |
| [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) | vLLM internals (PagedAttention, continuous batching, CUDA graphs), FlashInfer vs FlashAttention benchmarks and other engines |
| [KV-Cache-Deep-Dive](KV-Cache-Deep-Dive/) | KV cache from fundamentals to production sizing |

## Model sizing, deployment and evaluation on Azure

| Project | What it covers |
|---|---|
| [Managed-Compute-Private-Endpoint](Managed-Compute-Private-Endpoint/) | Locking down an open model on Foundry Managed Compute with a private endpoint, validated end to end |
| [OSS-Model-SWE-bench-Evaluation-Playbook](OSS-Model-SWE-bench-Evaluation-Playbook/) | SWE-bench Verified evaluation for open coding models: generation, official scoring, retesting of disputed results and troubleshooting |
| [Qwen3-VL-Product-Tagging-on-Azure](Qwen3-VL-Product-Tagging-on-Azure/) | Qwen3-VL for fashion retail on one Azure GPU: product image and text in, catalog-ready JSON tags out |
| [Qwen-Virtual-TryOn-Inference-Benchmark](Qwen-Virtual-TryOn-Inference-Benchmark/) | Qwen-Image-Edit virtual try-on inference benchmark |

## Precision and quantization

| Project | What it covers |
|---|---|
| [Large-MoE-Precision-and-Deployment-Guide](Large-MoE-Precision-and-Deployment-Guide/) | Component-level precision for large MoE models (weights, activations, matmul operands, KV cache) across BF16, NVFP4 and FP8 releases, with BF16 and MXFP4-emulation runs on MI300X |
| [Quantization-Methods-Comparison-and-Practice](Quantization-Methods-Comparison-and-Practice/) | AutoRound, GPTQ and AWQ compared, AutoRound in practice, and the effect of the calibration dataset |

## GPUs and clusters

| Project | What it covers |
|---|---|
| [Azure-GPU-Selection-and-Capacity-Planning](Azure-GPU-Selection-and-Capacity-Planning/) | Azure NVIDIA GPU selection, FP8 benchmarks (RTX PRO 6000 BSE / H100 / A100 / A10), AIConfigurator capacity planning and LLM memory estimation in one folder |
| [Azure-AMD-MI300X-Guide](Azure-AMD-MI300X-Guide/) | AMD MI300X on Azure: benchmarks, inference and a PoC deployment handbook |
| [Azure-GPU-Hours-Monitoring](Azure-GPU-Hours-Monitoring/) | Allocated vs actually used GPU hours per VM, owner, hour and day: DCGM, Azure Monitor Agent, Log Analytics and five KQL views |

## Training efficiency and distributed training

| Project | What it covers |
|---|---|
| [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) | Training fundamentals in one folder: DP, TP, PP, ZeRO and expert parallelism, mixed precision, optimizers, padding-free batching, pre-training methods, frameworks and data |
| [Azure-Blob-over-RDMA-and-Training-Storage](Azure-Blob-over-RDMA-and-Training-Storage/) | Training data on Azure while Blob over RDMA is in preview: Blob over HTTP (BlobFuse2, azcopy, C++ SDK) against Azure Managed Lustre for big files, small files and checkpoints, the CPU each client takes, and Guest RDMA between two VMs |

## Model architecture and concepts

| Project | What it covers |
|---|---|
| [Phi-Model-Family](Phi-Model-Family/) | Phi-4, Phi-3.5 MoE/mini and Phi-3: architecture, quantization and fine-tuning |
| [UniAD](UniAD/) | UniAD autonomous-driving model: FlashAttention-2 optimization package |

## Removed or merged

On 7 December 2026 these folders were removed so that each topic has one maintained project. "Last version" opens the folder as it was before the change.

| Folder | What it covered | Where it is now |
|---|---|---|
| 7-Inference-Frameworks-for-LLM | Seven LLM inference frameworks compared | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/7-Inference-Frameworks-for-LLM); see [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) |
| AI-Foundry-Model-Performance | Performance evaluation of Azure Machine Learning and Foundry model-catalog models | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/AI-Foundry-Model-Performance); see [LLM-Inference-Optimization-on-Azure-GPU-VMs](Azure-AMD-MI300X-Guide/LLM-Inference-Optimization-on-Azure-GPU-VMs/) |
| AI-Inference-Workshop | AI inference workshop materials | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/AI-Inference-Workshop) |
| AI-on-PC | Validating AI models on a PC | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/AI-on-PC); see [AIPC-Decision-Model-Finetune](AIPC-Decision-Model-Finetune/) |
| AMD-GPU-SFT-Inference | Moved notice for Azure-AMD-MI300X-Guide | Moved notice removed; the content is in [Azure-AMD-MI300X-Guide](Azure-AMD-MI300X-Guide/) |
| Azure-GPU-Benchmark-H100-A100-RTX6000 | Moved notice for NC-RTX-Pro-6000V6-BSE-Benchmark | Moved notice removed; the content is in [NC-RTX-Pro-6000V6-BSE-Benchmark](Azure-GPU-Selection-and-Capacity-Planning/NC-RTX-Pro-6000V6-BSE-Benchmark/) |
| Azure-NC-NV-GPU-VM-Selection-Guide | Moved notice for NC-RTX-Pro-6000V6-BSE-Benchmark | Moved notice removed; the content is in [NC-RTX-Pro-6000V6-BSE-Benchmark](Azure-GPU-Selection-and-Capacity-Planning/NC-RTX-Pro-6000V6-BSE-Benchmark/) |
| CPU2GPU | Methodology for moving inference workloads from CPU to GPU | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/CPU2GPU) |
| DeepSeek-R1-on-Azure | DeepSeek models on Azure | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/DeepSeek-R1-on-Azure); see [Large-MoE-Precision-and-Deployment-Guide](Large-MoE-Precision-and-Deployment-Guide/) |
| Easy-way-to-Understand-Training | Training concepts explained intuitively | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Easy-way-to-Understand-Training) |
| Embedded-Code-SFT-RL | Moved notice for LLM-RL-Training-and-Reasoning | Moved notice removed; the content is in [LLM-RL-Training-and-Reasoning](LLM-RL-Training-and-Reasoning/) |
| Fine-tuning-Base-LLMs-vs-Instruct-Version | Moved notice for LLM-Fine-Tuning-and-Alignment | Moved notice removed; the content is in [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) |
| FlashAttention-3 | FlashAttention-3 explained | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/FlashAttention-3); see [Attention-Memory-And-Parallelism](../DL-Algorithm-Insights/Attention-Memory-And-Parallelism/) |
| Function-Call-Training | Training a Phi-3 model for function calling | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Function-Call-Training); see [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) |
| GPU-benchmarking | Moved notice for NC-RTX-Pro-6000V6-BSE-Benchmark | Moved notice removed; the content is in [NC-RTX-Pro-6000V6-BSE-Benchmark](Azure-GPU-Selection-and-Capacity-Planning/NC-RTX-Pro-6000V6-BSE-Benchmark/) |
| Gemma3n-MatFormer | Gemma 3n and the MatFormer nested architecture | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Gemma3n-MatFormer) |
| How-to-Run-Training-Faster | Techniques to speed up training | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/How-to-Run-Training-Faster) |
| Implementing-llama3-from-scratch | Implementing Llama 3 from scratch | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Implementing-llama3-from-scratch) |
| Install-CUDA | Installing NVIDIA drivers and the CUDA toolkit step by step | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Install-CUDA) |
| L20-H200 | Moved notice for NC-RTX-Pro-6000V6-BSE-Benchmark | Moved notice removed; the content is in [NC-RTX-Pro-6000V6-BSE-Benchmark](Azure-GPU-Selection-and-Capacity-Planning/NC-RTX-Pro-6000V6-BSE-Benchmark/) |
| LLM-Hallucinations | Moved notice for LLM-Hallucinations-Analysis-and-Mitigation | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/LLM-Hallucinations-Analysis-and-Mitigation) |
| LLM-Hallucinations-Analysis-and-Mitigation | Why LLMs hallucinate and how to mitigate it | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/LLM-Hallucinations-Analysis-and-Mitigation) |
| LLM-Inference-performance-test | LLM inference performance test | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/LLM-Inference-performance-test); see [LLM-Inference-Optimization-on-Azure-GPU-VMs](Azure-AMD-MI300X-Guide/LLM-Inference-Optimization-on-Azure-GPU-VMs/) |
| Llama-3.1-Fine-Tuning-Guide | Llama 3.1 fine-tuning: 8B single-GPU LoRA and 70B multi-GPU FSDP | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Llama-3.1-Fine-Tuning-Guide); see [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) |
| Llama-4 | Llama 4 on Azure Machine Learning and Foundry | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Llama-4) |
| Llama3.1-Fine-Tuning | Moved notice for Llama-3.1-Fine-Tuning-Guide | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Llama-3.1-Fine-Tuning-Guide) |
| LoRA-Training-Different-LM-Modules | LoRA applied to different model modules | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/LoRA-Training-Different-LM-Modules); see [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) |
| MInference | MInference for long-context acceleration | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/MInference); see [Long-Context-Efficient-Attention](../DL-Algorithm-Insights/Attention-Memory-And-Parallelism/Long-Context-Efficient-Attention/) |
| ModernBERT | ModernBERT architecture | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/ModernBERT) |
| Phi3-vLLM | Moved notice for Phi-Model-Family | Moved notice removed; the content is in [Phi-Model-Family](Phi-Model-Family/) |
| Pytorch-PEFT-SFT-to-ONNX | PyTorch PEFT SFT exported to ONNX | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Pytorch-PEFT-SFT-to-ONNX); see [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) |
| Qwen3-235B-Multi-Node-vLLM-Benchmark | Moved notice for Qwen3-Inference-Benchmark | Moved notice removed; the content is in [Qwen3-Inference-Benchmark](vLLM-Architecture-and-Inference-Engines/Qwen3-Inference-Benchmark/) |
| Qwen3.5-122B | Moved notice for Qwen3.5-122B-Azure-vs-AWS-Benchmark | Moved notice removed; the content is in [Qwen3.5-122B-Azure-vs-AWS-Benchmark](vLLM-Architecture-and-Inference-Engines/Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/) |
| SLM-SFT-Best-Practise | Moved notice for LLM-RL-Training-and-Reasoning | Moved notice removed; the content is in [LLM-RL-Training-and-Reasoning](LLM-RL-Training-and-Reasoning/) |
| Script-For-DS671B | Scripts for DeepSeek 671B inference | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Script-For-DS671B); see [Large-MoE-Precision-and-Deployment-Guide](Large-MoE-Precision-and-Deployment-Guide/) |
| The-reason-vLLM-High-Performance | Moved notice for vLLM-Architecture-and-Inference-Engines | Moved notice removed; the content is in [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) |
| Thinking-GenAI | Notes on where generative AI is heading | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Thinking-GenAI) |
| Training-Proposal | Customer AI training proposal | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/Training-Proposal) |
| 4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice | Azure OpenAI end-to-end fine-tuning in four steps | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/](LLM-Fine-Tuning-and-Alignment/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) |
| DenseMixer-Better-MoE-Fine-Tuning | DenseMixer for MoE fine-tuning | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [DenseMixer-Better-MoE-Fine-Tuning/](LLM-Fine-Tuning-and-Alignment/DenseMixer-Better-MoE-Fine-Tuning/) |
| EXAONE-Multi-LoRA-on-Azure | vLLM multi-LoRA serving for EXAONE on Azure | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [EXAONE-Multi-LoRA-on-Azure/](LLM-Fine-Tuning-and-Alignment/EXAONE-Multi-LoRA-on-Azure/) |
| Fine-Tuning-Sentence-Embeddings | Fine-tuning a sentence-embedding model for domain-specific RAG | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [Fine-Tuning-Sentence-Embeddings/](LLM-Fine-Tuning-and-Alignment/Fine-Tuning-Sentence-Embeddings/) |
| Fine-Tuning-Tools-Axolotl-LLaMA-Factory | Axolotl and LLaMA-Factory fine-tuning tool guides | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [Fine-Tuning-Tools-Axolotl-LLaMA-Factory/](LLM-Fine-Tuning-and-Alignment/Fine-Tuning-Tools-Axolotl-LLaMA-Factory/) |
| GGUF-LoRA | GGUF LoRA adapters for CPU inference | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [GGUF-LoRA/](LLM-Fine-Tuning-and-Alignment/GGUF-LoRA/) |
| Knowledge-Distillation | Knowledge distillation techniques | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [Knowledge-Distillation/](LLM-Fine-Tuning-and-Alignment/Knowledge-Distillation/) |
| Multi-LoRA-adapter | Multi-LoRA adapters in vLLM: switching, performance and chat templates | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [Multi-LoRA-adapter/](LLM-Fine-Tuning-and-Alignment/Multi-LoRA-adapter/) |
| SmolLM-Full-Fine-Tuning | Full fine-tuning of SmolLM | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [SmolLM-Full-Fine-Tuning/](LLM-Fine-Tuning-and-Alignment/SmolLM-Full-Fine-Tuning/) |
| Unsloth-Full-SFT | Full fine-tuning with Unsloth, from adapters to full SFT | Merged into [LLM-Fine-Tuning-and-Alignment](LLM-Fine-Tuning-and-Alignment/) as [Unsloth-Full-SFT/](LLM-Fine-Tuning-and-Alignment/Unsloth-Full-SFT/) |
| Agent-Lighting | Agent Lightning: end-to-end training of reasoning agents | Merged into [AIPC-Agent-Training](AIPC-Agent-Training/) as [Agent-Lighting/](AIPC-Agent-Training/Agent-Lighting/) |
| Automatic-Mixed-Precision-in-AI | Automatic mixed precision in training and inference | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Automatic-Mixed-Precision-in-AI/](LLM-Training-Fundamentals/Automatic-Mixed-Precision-in-AI/) |
| DeepEP | DeepSeek DeepEP: communication optimization for MoE expert parallelism | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [DeepEP/](LLM-Training-Fundamentals/DeepEP/) |
| Distributed-Training-Parallelism-Guide | DP, TP, PP and ZeRO explained, with PyTorch, NVIDIA and DeepSpeed distributed training | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Distributed-Training-Parallelism-Guide/](LLM-Training-Fundamentals/Distributed-Training-Parallelism-Guide/) |
| Make-High-Quality-Dataset-From-WARC | Building a pre-training dataset from WARC web archives | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Make-High-Quality-Dataset-From-WARC/](LLM-Training-Fundamentals/Make-High-Quality-Dataset-From-WARC/) |
| Optimizers | Choosing a training optimizer | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Optimizers/](LLM-Training-Fundamentals/Optimizers/) |
| Padding-Free | Padding-free training in practice | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Padding-Free/](LLM-Training-Fundamentals/Padding-Free/) |
| Pre-Training-Methods-Explained | Pre-training vs SFT, continued pre-training and synthetic instruction pre-training | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Pre-Training-Methods-Explained/](LLM-Training-Fundamentals/Pre-Training-Methods-Explained/) |
| Pretraining-Frameworks-Megatron-Nanotron | Pre-training with Megatron-DeepSpeed (GPT-2) and Hugging Face Nanotron | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Pretraining-Frameworks-Megatron-Nanotron/](LLM-Training-Fundamentals/Pretraining-Frameworks-Megatron-Nanotron/) |
| BF16-FP16-RL | BF16 vs FP16 for reinforcement learning | Merged into [LLM-RL-Training-and-Reasoning](LLM-RL-Training-and-Reasoning/) as [BF16-FP16-RL/](LLM-RL-Training-and-Reasoning/BF16-FP16-RL/) |
| Budget-Forcing-Inference | Budget forcing for thinking models | Merged into [LLM-RL-Training-and-Reasoning](LLM-RL-Training-and-Reasoning/) as [Budget-Forcing-Inference/](LLM-RL-Training-and-Reasoning/Budget-Forcing-Inference/) |
| KV-Cache-Quantization | KV cache quantization with FP8 and INT8 | Merged into [KV-Cache-Deep-Dive](KV-Cache-Deep-Dive/) as [KV-Cache-Quantization/](KV-Cache-Deep-Dive/KV-Cache-Quantization/) |
| Network-Attached-KV-Cache | Scaling inference on consumer GPUs with a network-attached KV cache | Merged into [KV-Cache-Deep-Dive](KV-Cache-Deep-Dive/) as [Network-Attached-KV-Cache/](KV-Cache-Deep-Dive/Network-Attached-KV-Cache/) |
| MI300X-vs-H200-Inference-Benchmark | MI300X vs H200 for dense and MoE model inference | Merged into [Azure-AMD-MI300X-Guide](Azure-AMD-MI300X-Guide/) as [MI300X-vs-H200-Inference-Benchmark/](Azure-AMD-MI300X-Guide/MI300X-vs-H200-Inference-Benchmark/) |
| Qwen3.5-122B-Azure-vs-AWS-Benchmark | Qwen3.5-122B-A10B-FP8 on 2× H100 NVL with SGLang: reproduction guide and Azure results | Merged into [Qwen3-Inference-Benchmark](vLLM-Architecture-and-Inference-Engines/Qwen3-Inference-Benchmark/) as [Qwen3.5-122B-Azure-vs-AWS-Benchmark/](vLLM-Architecture-and-Inference-Engines/Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/) |
| SGLang-vs-LLM | SGLang and vLLM inference engines compared | Merged into [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) as [SGLang-vs-LLM/](vLLM-Architecture-and-Inference-Engines/SGLang-vs-LLM/) |
| Ultra-Low-Bit-Quantization-Experiments | 1-bit BitNet, 2-bit VPTQ and quantization-threshold experiments | Merged into [Quantization-Methods-Comparison-and-Practice](Quantization-Methods-Comparison-and-Practice/) as [Ultra-Low-Bit-Quantization-Experiments/](Quantization-Methods-Comparison-and-Practice/Ultra-Low-Bit-Quantization-Experiments/) |
| VAD-Training | VAD: vectorized scene representation for autonomous-driving perception | Merged into [UniAD](UniAD/) as [VAD-Training/](UniAD/VAD-Training/) |
| torch-compile-tryon | torch.compile acceleration for a virtual try-on model | Merged into [Qwen-Virtual-TryOn-Inference-Benchmark](Qwen-Virtual-TryOn-Inference-Benchmark/) as [torch-compile-tryon/](Qwen-Virtual-TryOn-Inference-Benchmark/torch-compile-tryon/) |
| Foundry-Agent-Post-Training-Deep-Dive | Agent post-training on Foundry as announced at Build 2026: distillation, SFT, reinforcement fine-tuning and the low-level training API | Merged into [AI-Foundry-Custom-Code-Training](AI-Foundry-Custom-Code-Training/) as [Foundry-Agent-Post-Training-Deep-Dive/](AI-Foundry-Custom-Code-Training/Foundry-Agent-Post-Training-Deep-Dive/) |
| Qwen-Reranker | Qwen3-Reranker-0.6B on Azure NC H100: vLLM assertion and stability fixes | Merged into [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) as [Qwen-Reranker/](vLLM-Architecture-and-Inference-Engines/Qwen-Reranker/) |
| MI300X-ROCm-Host-Driver-AllReduce-Regression | Eight-GPU AllReduce on ND MI300X v5 fell from about 315 GB/s to 42 GB/s after the VM's AMDGPU driver and ROCm/RCCL were upgraded together | Merged into [Azure-AMD-MI300X-Guide](Azure-AMD-MI300X-Guide/) as [MI300X-ROCm-Host-Driver-AllReduce-Regression/](Azure-AMD-MI300X-Guide/MI300X-ROCm-Host-Driver-AllReduce-Regression/) |
| LLM-Inference-Optimization-on-Azure-GPU-VMs | Three-layer inference optimization (serving framework, kernels, PD and fake-prefill workload) for MiMo-V2.5-Pro on ND MI300X v5: measured gains, 8K–256K context scaling, prefill replicas and accuracy checks | Merged into [Azure-AMD-MI300X-Guide](Azure-AMD-MI300X-Guide/) as [LLM-Inference-Optimization-on-Azure-GPU-VMs/](Azure-AMD-MI300X-Guide/LLM-Inference-Optimization-on-Azure-GPU-VMs/) |
| TurboQuant-Sub4bit-KV-Cache-Quantization | TurboQuant: KV cache at 3.5 bits per channel with near-zero accuracy loss | Merged into [KV-Cache-Deep-Dive](KV-Cache-Deep-Dive/) as [TurboQuant-Sub4bit-KV-Cache-Quantization/](KV-Cache-Deep-Dive/TurboQuant-Sub4bit-KV-Cache-Quantization/) |
| NVFP4 | NVFP4 on NVIDIA Blackwell: analysis and engineering practice | Merged into [Quantization-Methods-Comparison-and-Practice](Quantization-Methods-Comparison-and-Practice/) as [NVFP4/](Quantization-Methods-Comparison-and-Practice/NVFP4/) |
| NC-RTX-Pro-6000V6-BSE-Benchmark | Azure GPU VM selection guide: H100, A100, RTX 6000 and A10 FP8 benchmarks plus the NC RTX PRO 6000 BSE VM | Merged into [Azure-GPU-Selection-and-Capacity-Planning](Azure-GPU-Selection-and-Capacity-Planning/) as [NC-RTX-Pro-6000V6-BSE-Benchmark/](Azure-GPU-Selection-and-Capacity-Planning/NC-RTX-Pro-6000V6-BSE-Benchmark/) |
| OSS-Model-Capacity-Planning-on-NVIDIA-GPUs | Reproducible capacity study with NVIDIA AIConfigurator for ND/NC H100: model, workload, service objectives and ranked configurations | Merged into [Azure-GPU-Selection-and-Capacity-Planning](Azure-GPU-Selection-and-Capacity-Planning/) as [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/](Azure-GPU-Selection-and-Capacity-Planning/OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/) |
| LLM-Memory-Estimation | Inference memory estimation tool, with training and inference memory theory | Merged into [Azure-GPU-Selection-and-Capacity-Planning](Azure-GPU-Selection-and-Capacity-Planning/) as [LLM-Memory-Estimation/](Azure-GPU-Selection-and-Capacity-Planning/LLM-Memory-Estimation/) |
| Disaggregated-LLM-Inference | Prefill/decode disaggregation: the six-layer stack, the major implementations, and a functional validation with SGLang and NVIDIA Dynamo on H100 | Merged into [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) as [Disaggregated-LLM-Inference/](vLLM-Architecture-and-Inference-Engines/Disaggregated-LLM-Inference/) |
| Qwen3-Inference-Benchmark | Qwen3 and Qwen3.5 inference benchmark on Azure H100 | Merged into [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) as [Qwen3-Inference-Benchmark/](vLLM-Architecture-and-Inference-Engines/Qwen3-Inference-Benchmark/) |
| OAI-OSS-on-Azure | OpenAI open-weight models on Azure | Merged into [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) as [OAI-OSS-on-Azure/](vLLM-Architecture-and-Inference-Engines/OAI-OSS-on-Azure/) |
| Fara-7B-Azure-Demo | Fara-7B on Azure H100 with a Streamlit demo | Merged into [vLLM-Architecture-and-Inference-Engines](vLLM-Architecture-and-Inference-Engines/) as [Fara-7B-Azure-Demo/](vLLM-Architecture-and-Inference-Engines/Fara-7B-Azure-Demo/) |
| Azure-CycleCloud-for-AI-Training | Azure CycleCloud with Slurm for multi-node AI training: architecture and suitability analysis | Merged into [LLM-Training-Fundamentals](LLM-Training-Fundamentals/) as [Azure-CycleCloud-for-AI-Training/](LLM-Training-Fundamentals/Azure-CycleCloud-for-AI-Training/) |
| GPU-3D-Rendering-and-Reconstruction | GPU architecture from 3D rendering to AI inference, for inference engineers | Merged into [DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain](../DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/) as [GPU-3D-Rendering-and-Reconstruction/](../DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/GPU-3D-Rendering-and-Reconstruction/) |
| NVIDIA-Groq-LPU-Architecture | NVIDIA Groq LPU architecture, from TSP to the Vera Rubin platform | Merged into [DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain](../DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/) as [NVIDIA-Groq-LPU-Architecture/](../DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/NVIDIA-Groq-LPU-Architecture/) |
| Qwen3-ASR-Training-Inference-Validation-on-Azure | Validating an ASR model route on Azure: training bottlenecks, serving latency on vLLM, SGLang and TensorRT-LLM, and long-audio behavior | Merged into [Multimodal-Models/Speech-Models-on-Azure](../Multimodal-Models/Speech-Models-on-Azure/) as [Qwen3-ASR-Training-Inference-Validation-on-Azure/](../Multimodal-Models/Speech-Models-on-Azure/Qwen3-ASR-Training-Inference-Validation-on-Azure/) |
