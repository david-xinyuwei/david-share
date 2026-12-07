# Full Fine-Tuning with Unsloth: From Adapters to Full Fine-tuning

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

Large language models (LLMs) have been advancing very fast, routinely with hundreds of millions or even tens of billions of parameters, which makes fine-tuning them hard for many AI engineers. The Unsloth framework first became known for adapter fine-tuning such as LoRA and QLoRA, with the focus on saving memory and training fast. Now it goes a step further and supports full-parameter fine-tuning (Full Fine-tuning), which means a large model can be fully trained on a single GPU. Below I discuss the background of Unsloth full fine-tuning, the key techniques it uses, and how to use it well in real engineering work.


## Running on Azure

All experiments in this project were conducted on an **Azure GPU VM**.

| Item | Details |
|---|---|
| **Azure VM** | [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) |
| **GPU** | NVIDIA H100 NVL 94GB |


**1. From LoRA/QLoRA to Full Fine-tuning: how Unsloth evolved**

1. Early focus: LoRA & QLoRA. Early versions of Unsloth supported only adapter fine-tuning based on LoRA/QLoRA. With techniques such as dynamic quantization, sparsity optimization and gradient checkpointing, it greatly reduced GPU memory use, so engineers could train LLMs effectively on one or a few GPUs.

2. Why only adapter fine-tuning at first? 

   • Affordable hardware: adapter fine-tuning only updates a small set of extra parameters rather than the whole model, which cuts GPU memory requirements and training cost.
   • Cost-effective: for most use cases, LoRA/QLoRA fine-tuning is already good enough for task customization, at a far lower cost than full fine-tuning.
   • Simpler engineering: there is no need to manage updating and saving all model weights, only the parameters of LoRA and other added layers.

3. Full-parameter fine-tuning arrives. As users' fine-tuning needs became more specific, as they pushed for the best possible model performance, and as demand grew for high-fidelity domain adaptation on larger LLMs, the Unsloth community gradually added full fine-tuning support during 2024 ~ 2025. You can now train all parameters of the whole model directly, without inserting adapters.

**2. Unsloth full fine-tuning: the key techniques**

1. Gradient Checkpointing 

   • For full fine-tuning on a single GPU, recomputing some forward activations to save GPU memory becomes a necessity.
   • PyTorch itself provides a checkpoint utility, but Unsloth adds deeper engineering optimizations on top of it, greatly reducing the extra recomputation cost in some scenarios.

2. Activation Offloading 

   • When GPU memory runs short, some activations are moved to CPU memory. During training, Unsloth schedules when to offload them and when to bring them back so that offloading happens at the most suitable moments, which reduces the impact on training speed.

3. Optimizer state paging (Optimizer Paging)

   • In large-model training, a single GPU has to hold not only the model's own parameters but also the optimizer state, which is another major consumer of GPU memory.
   • With an 8-bit or even lower-precision optimizer (such as paged_adamw_8bit), part of the optimizer state can be paged out to the CPU, freeing GPU memory and helping a single GPU handle larger models.

**3. Deployment examples and hardware choices**

**Taking the common H100 94GB, H200 141GB and AMD MI300X 192 as examples:**

| GPU model | GPU memory | Recommended model size | Practical tuning advice |
| ------------------- | -------- | ------------ | ------------------------------------------------------------ |
| NVIDIA H100 (PCIe) | 94 GB | 14B | 1. Unsloth enables Gradient Checkpointing and the Paged Optimizer by default, with no manual configuration needed; keep them enabled. 2. Set the per-GPU batch size to 1 or 2 to reduce memory pressure and how often activations are offloaded to the CPU, for better training efficiency. 3. Near the recommended maximum size (20B), check that the CPU has enough memory, to avoid performance bottlenecks from frequent activation offloading. |
| NVIDIA H200 | 141 GB | **15B～25B** | 1. You can increase the batch size somewhat, but leave some GPU memory free to avoid frequent activation offloading. 2. When approaching the 30B upper limit, try a shorter sequence length or a somewhat smaller batch size to balance performance and memory use. 3. Watch the training logs in real time for memory use and offload frequency, and adjust parameters promptly. |
| AMD MI300X | 192 GB | **30B～50B** | 1. Especially suited to fine-tuning larger LLaMA2- or LLaMA3-class models of 40B ～ 65B, and supports training with longer sequences. 2. For long sequences (≥4K tokens), keeping Unsloth's default optimization strategy is still recommended. 3. When training only a model of about 40B, you can moderately increase the per-GPU batch size to improve GPU utilization and fine-tuning throughput. |

- Unsloth already enables several optimizations by default (including gradient checkpointing and the paged optimizer), so normally no extra configuration is needed.
- Full-parameter fine-tuning puts more pressure on GPU memory than adapter methods such as LoRA/QLoRA. In particular:
  - If a single GPU has limited memory (under 80GB), make sure the Paged Optimizer stays enabled, as it is by default.
  - A moderately smaller batch size usually reduces how often activations are offloaded, which gives higher overall training speed.
- In practice, validate with small-scale experiments first and adjust hyperparameters (batch size, sequence length, etc.) step by step to find the best balance between performance and memory use for your hardware and use case.



**4. Why not implement these memory optimizations yourself?**

1. Hard to maintain • Hand-writing offload, checkpoint and similar logic means debugging across different versions of PyTorch / CUDA / drivers and different model architectures, which is extremely complex and prone to hidden memory leaks and compatibility problems.
2. Hardened and updated by the community • Unsloth already has many real-world users and cases in the community and has been refined over many releases; together with the officially maintained release notes, it is easier to rely on it working and improving over the long term.
3. Focus on business logic • With Unsloth you can spend your time on dataset cleaning, task engineering and downstream evaluation instead of re-implementing similar low-level memory management.

**5. Best practices: balancing memory use and training efficiency**

1. Keep the batch size small (1~2 is common)

    • Too large a batch size makes Unsloth offload activations frequently, which actually slows training down.
   • On a single GPU, a small batch plus gradient accumulation (gradient_accumulation_steps) usually works better.

2. Debug in stages 

   • First get the pipeline working with a small model and short sequences, and watch GPU load and the logs to confirm when offloading happens and how much GPU memory is used.
   • Once you have a stable training configuration, scale up gradually to larger models or longer sequences.

3. Make full use of the paged optimizer 

   • In full-parameter fine-tuning the optimizer state is large; paging it to the CPU significantly lowers peak GPU memory use.

**6. Code**

Full fine-tuning of meta-llama/Llama-3.1-8B

Run the code:

```
(Unsloth) root@YOUR-VMxinyu:~# python 1.py 
🦥 Unsloth: Will patch your computer to enable 2x faster free finetuning.
Unsloth: Failed to patch Gemma3ForConditionalGeneration.
🦥 Unsloth Zoo will now patch everything to make training faster!
Unsloth: You selected full finetuning support, but 4bit / 8bit is enabled - disabling LoRA / QLoRA.
==((====))==  Unsloth 2025.3.19: Fast Llama patching. Transformers: 4.51.3.
   \\   /|    NVIDIA H100 NVL. Num GPUs = 1. Max memory: 93.016 GB. Platform: Linux.
O^O/ \_/ \    Torch: 2.6.0+cu124. CUDA: 9.0. CUDA Toolkit: 12.4. Triton: 3.2.0
\        /    Bfloat16 = TRUE. FA [Xformers = 0.0.29.post3. FA2 = True]
 "-____-"     Free license: http://github.com/unslothai/unsloth
Unsloth: Fast downloading is enabled - ignore downloading bars which are red colored!
Unsloth: Using bfloat16 full finetuning which cuts memory usage by 50%.
Loading checkpoint shards: 100%|█████████████████████████████████████████| 4/4 [00:02<00:00,  1.90it/s]
Map (num_proc=40): 100%|█████████████████████████████| 939343/939343 [01:02<00:00, 14913.88 examples/s]
Using auto half precision backend
Currently training with a batch size of: 2
The following columns in the training set don't have a corresponding argument in `LlamaForCausalLM.forward` and have been ignored: id, text, source. If id, text, source are not expected by `LlamaForCausalLM.forward`,  you can safely ignore this message.
==((====))==  Unsloth - 2x faster free finetuning | Num GPUs used = 1
   \\   /|    Num examples = 939,343 | Num Epochs = 2 | Total steps = 14,676
O^O/ \_/ \    Batch size per device = 2 | Gradient accumulation steps = 64
\        /    Data Parallel GPUs = 1 | Total batch size (2 x 64 x 1) = 128
 "-____-"     Trainable parameters = 8,030,261,248/8,030,261,248 (100.00% trained)
  0%|                                                                        | 0/14676 [00:00<?, ?it/s]`use_cache=True` is incompatible with gradient checkpointing. Setting `use_cache=False`.
Unsloth: Will smartly offload gradients to save VRAM!
  0%|                                                             | 5/14676 [02:07<99:36:40, 24.44s/it]
```

GPU memory usage 58%:

```
(py38_default) root@YOUR-VMxinyu:~# nvidia-smi
Sat Apr 19 04:17:50 2025       
+---------------------------------------------------------------------------------------+
| NVIDIA-SMI 535.183.01             Driver Version: 535.183.01   CUDA Version: 12.2     |
|-----------------------------------------+----------------------+----------------------+
| GPU  Name                 Persistence-M | Bus-Id        Disp.A | Volatile Uncorr. ECC |
| Fan  Temp   Perf          Pwr:Usage/Cap |         Memory-Usage | GPU-Util  Compute M. |
|                                         |                      |               MIG M. |
|=========================================+======================+======================|
|   0  NVIDIA H100 NVL                On  | 00000001:00:00.0 Off |                    0 |
| N/A   79C    P0             392W / 400W |  55485MiB / 95830MiB |     92%      Default |
|                                         |                      |             Disabled |
+-----------------------------------------+----------------------+----------------------+
                                                                                         
+---------------------------------------------------------------------------------------+
| Processes:                                                                            |
|  GPU   GI   CI        PID   Type   Process name                            GPU Memory |
|        ID   ID                                                             Usage      |
|=======================================================================================|
|    0   N/A  N/A     10993      C   python                                    40108MiB |
+---------------------------------------------------------------------------------------+
```

If you switch the model to the 14B microsoft/phi-4:

```
(Unsloth) root@YOUR-VMxinyu:~# python 2.py 
🦥 Unsloth: Will patch your computer to enable 2x faster free finetuning.
Unsloth: Failed to patch Gemma3ForConditionalGeneration.
🦥 Unsloth Zoo will now patch everything to make training faster!
Unsloth: You selected full finetuning support, but 4bit / 8bit is enabled - disabling LoRA / QLoRA.
==((====))==  Unsloth 2025.3.19: Fast Llama patching. Transformers: 4.51.3.
   \\   /|    NVIDIA H100 NVL. Num GPUs = 1. Max memory: 93.016 GB. Platform: Linux.
O^O/ \_/ \    Torch: 2.6.0+cu124. CUDA: 9.0. CUDA Toolkit: 12.4. Triton: 3.2.0
\        /    Bfloat16 = TRUE. FA [Xformers = 0.0.29.post3. FA2 = True]
 "-____-"     Free license: http://github.com/unslothai/unsloth
Unsloth: Fast downloading is enabled - ignore downloading bars which are red colored!
Unsloth: Using bfloat16 full finetuning which cuts memory usage by 50%.
model.safetensors.index.json: 100%|████████████████████████████████| 29.9k/29.9k [00:00<00:00, 171MB/s]
model-00001-of-00006.safetensors: 100%|███████████████████████████▉| 4.93G/4.93G [00:05<00:00, 880MB/s]
model-00002-of-00006.safetensors: 100%|███████████████████████████▉| 4.95G/4.95G [00:05<00:00, 923MB/s]
model-00003-of-00006.safetensors: 100%|███████████████████████████▉| 4.90G/4.90G [00:11<00:00, 444MB/s]
model-00004-of-00006.safetensors: 100%|███████████████████████████▉| 4.95G/4.95G [00:13<00:00, 361MB/s]
model-00005-of-00006.safetensors: 100%|██████████████████████████▉| 4.95G/4.95G [00:04<00:00, 1.01GB/s]
model-00006-of-00006.safetensors: 100%|███████████████████████████▉| 4.62G/4.62G [00:04<00:00, 952MB/s]
Loading checkpoint shards: 100%|█████████████████████████████████████████| 6/6 [00:08<00:00,  1.43s/it]
generation_config.json: 100%|█████████████████████████████████████████| 147/147 [00:00<00:00, 1.94MB/s]
tokenizer_config.json: 100%|███████████████████████████████████████| 18.0k/18.0k [00:00<00:00, 127MB/s]
vocab.json: 100%|█████████████████████████████████████████████████| 1.61M/1.61M [00:00<00:00, 30.2MB/s]
merges.txt: 100%|███████████████████████████████████████████████████| 917k/917k [00:00<00:00, 44.7MB/s]
tokenizer.json: 100%|█████████████████████████████████████████████| 7.15M/7.15M [00:00<00:00, 11.0MB/s]
special_tokens_map.json: 100%|████████████████████████████████████████| 456/456 [00:00<00:00, 5.25MB/s]
Map (num_proc=40): 100%|█████████████████████████████| 939343/939343 [01:12<00:00, 12993.77 examples/s]
Unsloth: Tokenizing ["text"] (num_proc=40): 100%|█████| 939343/939343 [02:39<00:00, 5887.42 examples/s]
Using auto half precision backend
Currently training with a batch size of: 2
The following columns in the training set don't have a corresponding argument in `LlamaForCausalLM.forward` and have been ignored: source, text, id. If source, text, id are not expected by `LlamaForCausalLM.forward`,  you can safely ignore this message.
==((====))==  Unsloth - 2x faster free finetuning | Num GPUs used = 1
   \\   /|    Num examples = 939,343 | Num Epochs = 2 | Total steps = 14,676
O^O/ \_/ \    Batch size per device = 2 | Gradient accumulation steps = 64
\        /    Data Parallel GPUs = 1 | Total batch size (2 x 64 x 1) = 128
 "-____-"     Trainable parameters = 14,659,507,200/14,659,507,200 (100.00% trained)
  0%|                                                                        | 0/14676 [00:00<?, ?it/s]`use_cache=True` is incompatible with gradient checkpointing. Setting `use_cache=False`.
Unsloth: Will smartly offload gradients to save VRAM!
  0%|                                                            | 1/14676 [00:58<239:57:36, 58.87s/it]
```

GPU memory usage reaches 96%:

```
(py38_default) root@YOUR-VMxinyu:~# nvidia-smi
Sat Apr 19 04:28:38 2025       
+---------------------------------------------------------------------------------------+
| NVIDIA-SMI 535.183.01             Driver Version: 535.183.01   CUDA Version: 12.2     |
|-----------------------------------------+----------------------+----------------------+
| GPU  Name                 Persistence-M | Bus-Id        Disp.A | Volatile Uncorr. ECC |
| Fan  Temp   Perf          Pwr:Usage/Cap |         Memory-Usage | GPU-Util  Compute M. |
|                                         |                      |               MIG M. |
|=========================================+======================+======================|
|   0  NVIDIA H100 NVL                On  | 00000001:00:00.0 Off |                    0 |
| N/A   80C    P0             392W / 400W |  91839MiB / 95830MiB |    100%      Default |
|                                         |                      |             Disabled |
+-----------------------------------------+----------------------+----------------------+
                                                                                         
+---------------------------------------------------------------------------------------+
| Processes:                                                                            |
|  GPU   GI   CI        PID   Type   Process name                            GPU Memory |
|        ID   ID                                                             Usage      |
|=======================================================================================|
|    0   N/A  N/A     11825      C   python                                    63778MiB |
+---------------------------------------------------------------------------------------
```

The fine-tuning code:

```
#cat 1.py
from unsloth import FastLanguageModel
import torch, os, multiprocessing, gc
from datasets import load_dataset
from peft import LoraConfig
from transformers import set_seed, AutoTokenizer

from trl import SFTTrainer, SFTConfig

set_seed(42)

model_name = "meta-llama/Llama-3.1-8B"
tokenizer_name_chat_template = "allenai/Llama-3.1-Tulu-3-8B"
compute_dtype = torch.bfloat16

bs = 2 #Batch size per device (training and validation), bs = 1 *can* be faster
gas = 64 #Gradient accumulation steps
mseqlen = 4096 #Maximum sequence length; reduce if you run out of memory

lr = 5e-6 #Default learning rate, way too small for Unsloth. Multiply it by 10 or 20 .

output_dir = "./SFT/"

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name = model_name,
    fix_tokenizer=False,
    max_seq_length = mseqlen,
    dtype = compute_dtype,
    full_finetuning=True
)

ds_train = load_dataset("allenai/tulu-3-sft-mixture", split="train")

# Apply the chat template from TULU's tokenizer
tokenizer_chat = AutoTokenizer.from_pretrained(tokenizer_name_chat_template)
def process(row):
    row["text"] = tokenizer_chat.apply_chat_template(row["messages"], tokenize=False, add_generation_prompt=False)
    return row

ds_train = ds_train.map(
    process,
    num_proc= multiprocessing.cpu_count(),
    load_from_cache_file=False,
)

ds_train = ds_train.remove_columns(["messages"])

training_arguments = SFTConfig(
        output_dir=output_dir,
        #eval_strategy="steps",
        #do_eval=True,
        optim="paged_adamw_8bit",
        per_device_train_batch_size=bs,
        gradient_accumulation_steps=gas,
        #per_device_eval_batch_size=bs,
        log_level="debug",
        save_strategy="steps",
        save_steps=10000,
        logging_steps=25,
        learning_rate=lr,
        bf16 = True,
        #eval_steps=25,
        num_train_epochs=2,
        warmup_ratio=0.03,
        report_to = "none",
        lr_scheduler_type="linear",
        max_seq_length=mseqlen,
        dataset_text_field='text',
        dataset_num_proc=multiprocessing.cpu_count()
)

trainer = SFTTrainer(
    model = model,
    train_dataset=ds_train,
    #eval_dataset=ds_test,
    processing_class=tokenizer,
    args = training_arguments
)

trainer_ = trainer.train()

```

