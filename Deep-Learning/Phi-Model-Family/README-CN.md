# Phi 模型家族

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**


## Phi-4 的量化、微调与推理加速

如果一个模型既要量化又要微调，通常先微调，再量化。可能有三种做法：

1. 先做全参数微调，再量化。
2. 用 LoRA 微调，合并 adapter，再量化。

Phi-4 模型有 **140 亿（14 billion，14B）个参数**，推理时很占内存。所以要在边缘设备上运行它，就得先**量化**。量化方法很多；前面介绍过，用 **Auto-Round 的 GPTQ 格式**量化就够了。

下面看看量化到 **4-bit** 之后，推理时的**显存占用**和**性能**。

量化代码：

```
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch
model_name = "microsoft/phi-4"
model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=torch.bfloat16)
tokenizer = AutoTokenizer.from_pretrained(model_name)

```

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/2.png)

```

from auto_round import AutoRound

bits, group_size, sym = 4, 128, True
autoround = AutoRound(model, tokenizer, nsamples=128, iters=256, low_gpu_mem_usage=False, gradient_accumulate_steps=1, batch_size=8, bits=bits, group_size=group_size, sym=sym)

autoround.quantize()
output_dir = "phi4-Instruct-AutoRound-GPTQ-4bit"
autoround.save_quantized(output_dir, format='auto_gptq', inplace=True)
```

量化过程的输出：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/4.png)

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/5.png)

量化过程需要的资源：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/6.png)

输出目录：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/3.png)

我为量化后的版本写了一个 **vLLM 推理程序**。推理速度很快，占用 **11GB 显存**，推理结果也很准确。这样就能在消费级显卡上运行 Phi-4。

***点击下面的图片，观看我在 YouTube 上的演示视频***：
[![Phi4-vLLM-demo1](https://raw.githubusercontent.com/xinyuwei-david/david-share/refs/heads/master/IMAGES/6.webp)](https://youtu.be/PGWnwSxyrfs)

下面是我的推理代码。

从 HF 加载模型：

```
from vllm import LLM, SamplingParams
import time

# 定义模型
model_name = "Phi-4-AutoRound-GPTQ-4bit"
llm = LLM(
    model=model_name,
    max_model_len=2048,
    gpu_memory_utilization=0.15,  # 设置 GPU 内存利用率为 15%
    trust_remote_code=True        # 信任远程代码，必要时用于自定义模型和 FlashAttention
)

# 启用 FlashAttention
# 注意：如果模型和环境支持，vLLM 默认会使用 FlashAttention
# 无需在代码中显式启用。如果需要，确保已安装必要的依赖项

# 定义多个英文提示
prompts = [
    "What is the capital of France?",
    "There are ten birds on a branch. If you shoot one, how many are left?",
    "Why haven't penguins been eaten by polar bears?",
    "Tell me a funny joke.",
	"树枝上有十只鸟。如果射杀一只，还剩几只?",
    "为什么企鹅没有被北极熊吃掉？?",
    "给我讲个有趣的笑话.",
]

batch_size = len(prompts)
messages_list = [[{"role": "user", "content": prompt}] for prompt in prompts]

sampling_params = SamplingParams(temperature=0.7, top_p=0.5, max_tokens=1024)

# 统计开始时间
start_time = time.time()

# 批量推理
outputs = llm.chat(messages_list, sampling_params)

# 统计结束时间
end_time = time.time()

# 计算总耗时和吞吐量
total_time = end_time - start_time
throughput = batch_size / total_time

print(f"Batch size: {batch_size}")
print(f"Total time: {total_time:.4f} seconds")
print(f"Throughput: {throughput:.2f} requests/sec")

# 获取分词器
tokenizer = llm.get_tokenizer()

# 统计总 token 数量
total_tokens = 0

# 输出结果
for idx, output in enumerate(outputs):
    print(f"\nInput {idx + 1}: {prompts[idx]}")
    # 获取生成的文本
    generated_text = output.outputs[0].text
    print(f"Output {idx + 1}: {generated_text}")

    # 计算输入和输出的 tokens 数量
    input_ids = tokenizer(prompts[idx])['input_ids']
    output_ids = tokenizer(generated_text)['input_ids']
    input_tokens = len(input_ids)
    output_tokens = len(output_ids)
    total_tokens += input_tokens + output_tokens
    print(f"Input tokens: {input_tokens}, Output tokens: {output_tokens}")

# 计算 tokens/s
tokens_per_second = total_tokens / total_time
print(f"\nTotal tokens: {total_tokens}")
print(f"Tokens per second: {tokens_per_second:.2f} tokens/sec")
```

推理结果：

```
INFO 12-22 10:55:31 selector.py:120] Using Flash Attention backend.
[rank0]:[W1222 10:55:31.124628071 ProcessGroupGloo.cpp:715] Warning: Unable to resolve hostname to a (local) address. Using the loopback address as fallback. Manually set the network interface to bind to with GLOO_SOCKET_IFNAME. (function operator())
INFO 12-22 10:55:31 model_runner.py:1092] Starting to load model kaitchup/Phi-4-AutoRound-GPTQ-4bit...
INFO 12-22 10:55:31 gptq_marlin.py:200] Using MarlinLinearKernel for GPTQMarlinLinearMethod
INFO 12-22 10:55:32 weight_utils.py:243] Using model weights format ['*.safetensors']
Loading safetensors checkpoint shards:   0% Completed | 0/2 [00:00<?, ?it/s]
Loading safetensors checkpoint shards:  50% Completed | 1/2 [00:00<00:00,  1.42it/s]
Loading safetensors checkpoint shards: 100% Completed | 2/2 [00:01<00:00,  1.36it/s]
Loading safetensors checkpoint shards: 100% Completed | 2/2 [00:01<00:00,  1.37it/s]

INFO 12-22 10:55:34 model_runner.py:1097] Loading model weights took 8.5107 GB
INFO 12-22 10:55:34 worker.py:241] Memory profiling takes 0.69 seconds
INFO 12-22 10:55:34 worker.py:241] the current vLLM instance can use total_gpu_memory (79.25GiB) x gpu_memory_utilization (0.15) = 11.89GiB
INFO 12-22 10:55:34 worker.py:241] model weights take 8.51GiB; non_torch_memory takes 0.26GiB; PyTorch activation peak memory takes 0.94GiB; the rest of the memory reserved for KV Cache is 2.18GiB.
INFO 12-22 10:55:35 gpu_executor.py:76] # GPU blocks: 715, # CPU blocks: 1310
INFO 12-22 10:55:35 gpu_executor.py:80] Maximum concurrency for 2048 tokens per request: 5.59x
INFO 12-22 10:55:38 model_runner.py:1413] Capturing cudagraphs for decoding. This may lead to unexpected consequences if the model is not static. To run the model in eager mode, set 'enforce_eager=True' or use '--enforce-eager' in the CLI.
INFO 12-22 10:55:38 model_runner.py:1417] If out-of-memory error occurs during cudagraph capture, consider decreasing `gpu_memory_utilization` or switching to eager mode. You can also reduce the `max_num_seqs` as needed to decrease memory usage.
INFO 12-22 10:55:51 model_runner.py:1527] Graph capturing finished in 13 secs, took 0.27 GiB
INFO 12-22 10:55:51 llm_engine.py:446] init engine (profile, create kv cache, warmup model) took 17.27 seconds
INFO 12-22 10:55:51 chat_utils.py:333] Detected the chat template content format to be 'string'. You can set `--chat-template-content-format` to override this.
Processed prompts: 100%|███████████████████████████████| 7/7 [00:04<00:00,  1.58it/s, est. speed input: 34.60 toks/s, output: 238.61 toks/s]
Batch size: 7
Total time: 4.4306 seconds
Throughput: 1.58 requests/sec

Input 1: What is the capital of France?
Output 1: The capital of France is Paris.
Input tokens: 7, Output tokens: 7

Input 2: There are ten birds on a branch. If you shoot one, how many are left?
Output 2: This question can be interpreted in different ways, leading to various answers:

1. **Literal Interpretation**: If you shoot one bird, there are nine birds left on the branch. However, the noise from the gunshot would likely scare the remaining birds away, so realistically, there might be no birds left on the branch.

2. **Figurative Interpretation**: The question might be a riddle or a play on words, suggesting that the act of shooting could cause all the birds to fly away due to the disturbance, leaving zero birds on the branch.

Ultimately, the answer depends on the context and the intended interpretation of the question.
Input tokens: 18, Output tokens: 128

Input 3: Why haven't penguins been eaten by polar bears?
Output 3: Penguins and polar bears inhabit different ecosystems, which is the primary reason they don't encounter each other in the wild. Polar bears are native to the Arctic region, where they live on sea ice and hunt for seals. Penguins, on the other hand, are primarily found in the Southern Hemisphere, with the majority living in Antarctica and surrounding areas. The geographical separation between the Arctic and Antarctic regions, divided by the vast expanse of the equator, prevents these two species from coming into contact with each other in their natural habitats.

Additionally, even if they were to encounter each other, polar bears are adapted to hunting in icy, Arctic conditions, while penguins are adapted to the colder, but different, conditions of the Antarctic. The differences in their environments, hunting techniques, and prey preferences further reduce the likelihood of such interactions.

In summary, the primary reason penguins haven't been eaten by polar bears is the vast geographical distance and ecological separation between their respective habitats.
Input tokens: 11, Output tokens: 194

Input 4: Tell me a funny joke.
Output 4: Sure! Here's a classic one:

Why don't scientists trust atoms?

Because they make up everything! 😄
Input tokens: 6, Output tokens: 23

Input 5: 树枝上有十只鸟。如果射杀一只，还剩几只?
Output 5: 这是一个经典的谜题，旨在考验逻辑思维。如果你射杀一只鸟，那么剩下的鸟会因为惊吓而飞走。因此，树枝上可能不会剩下任何鸟。这个问题的答案通常是“零”，因为其他鸟会飞走。
Input tokens: 27, Output tokens: 104

Input 6: 为什么企鹅没有被北极熊吃掉？?
Output 6: 企鹅和北极熊都生活在极地地区，但它们的生活环境有很大的不同，这使得企鹅不太可能被北极熊捕食。以下是一些原因：

1. **栖息地分离**：企鹅主要生活在南极洲及其周边海域，而北极熊则生活在北极地区。这两种动物的栖息地相隔遥远，自然不会有直接的接触。

2. **生态位差异**：企鹅和北极熊在生态系统中扮演不同的角色。企鹅主要是海洋生物，以鱼类和海洋无脊椎动物为食，而北极熊是陆地和海洋的捕食者，以 海豹和鱼类为主食。

3. **捕食者适应性**：北极熊适应于北极的寒冷环境，它们的捕猎技巧和体型更适合捕捉海豹和其他北极动物，而不是企鹅。

4. **行为和生活习性**：企鹅的行为和生活习性使它们在南极洲的海洋环境中生存良好，而北极熊则更适应于北极的陆地和海冰环境。

总的来说，由于地理位置的隔离和生态位的不同，企鹅和北极熊之间没有直接的捕食关系。
Input tokens: 23, Output tokens: 461

Input 7: 给我讲个有趣的笑话.
Output 7: 当然可以！这里有一个经典的笑话：

有一天，一个人去看牙医，牙医说：“你的牙齿很糟糕，需要拔掉。”

那个人说：“不，我不能拔掉我的牙齿，我要留着它们来吃东西。”

牙医回答说：“那你就得用勺子来吃了！”

希望这个笑话能让你开心！
Input tokens: 12, Output tokens: 131

Total tokens: 1152
Tokens per second: 260.01 tokens/sec
```

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/1.png)

从本地加载模型：

```
from vllm import LLM, SamplingParams  
import time  

# 去除模型路径末尾的斜杠  
model_path = "/root/phi4-Instruct-AutoRound-GPTQ-4bit"  

llm = LLM(  
    model=model_path,               # 使用本地模型的路径  
    max_model_len=2048,  
    gpu_memory_utilization=0.15,    # 设置 GPU 内存利用率为 15%  
    trust_remote_code=True,         # 信任远程代码，必要时用于自定义模型和 FlashAttention  
    hf_overrides={"local_files_only": True}  # 强制仅从本地加载模型  
)  

# 以下部分代码无需修改  
# 定义多个提示  
prompts = [  
    "What is the capital of France?",  
    "There are ten birds on a branch. If you shoot one, how many are left?",  
    "Why haven't penguins been eaten by polar bears?",  
    "Tell me a funny joke.",  
    "树枝上有十只鸟。如果射杀一只，还剩几只?",  
    "为什么企鹅没有被北极熊吃掉？",  
    "给我讲个有趣的笑话。",  
]  

batch_size = len(prompts)  
messages_list = [[{"role": "user", "content": prompt}] for prompt in prompts]  

sampling_params = SamplingParams(temperature=0.7, top_p=0.5, max_tokens=1024)  

# 统计开始时间  
start_time = time.time()  

# 批量推理  
outputs = llm.chat(messages_list, sampling_params)  

# 统计结束时间  
end_time = time.time()  

# 计算总耗时和吞吐量  
total_time = end_time - start_time  
throughput = batch_size / total_time  

print(f"Batch size: {batch_size}")  
print(f"Total time: {total_time:.4f} seconds")  
print(f"Throughput: {throughput:.2f} requests/sec")  

# 获取分词器  
tokenizer = llm.get_tokenizer()  

# 统计总 token 数量  
total_tokens = 0  

# 输出结果  
for idx, output in enumerate(outputs):  
    print(f"\nInput {idx + 1}: {prompts[idx]}")  
    # 获取生成的文本  
    generated_text = output.outputs[0].text  
    print(f"Output {idx + 1}: {generated_text}")  

    # 计算输入和输出的 tokens 数量  
    input_ids = tokenizer(prompts[idx])['input_ids']  
    output_ids = tokenizer(generated_text)['input_ids']  
    input_tokens = len(input_ids)  
    output_tokens = len(output_ids)  
    total_tokens += input_tokens + output_tokens  
    print(f"Input tokens: {input_tokens}, Output tokens: {output_tokens}")  

# 计算 tokens/s  
tokens_per_second = total_tokens / total_time  
print(f"\nTotal tokens: {total_tokens}")  
print(f"Tokens per second: {tokens_per_second:.2f} tokens/sec")  
```

## Phi-4 模型微调

全参数微调：

```
(phi-4) root@h1002gpuvm:~# cat /root/.cache/huggingface/accelerate/default_config.yaml
compute_environment: LOCAL_MACHINE
debug: false
distributed_type: MULTI_GPU
downcast_bf16: 'no'
enable_cpu_affinity: true
gpu_ids: all
machine_rank: 0
main_training_function: main
mixed_precision: bf16
num_machines: 1
num_processes: 2
rdzv_backend: static
same_network: true
tpu_env: []
tpu_use_cluster: false
tpu_use_sudo: false
use_cpu: false
```

全参数微调代码：

```
import pandas as pd  
from datasets import Dataset  
from transformers import (  
    AutoTokenizer,  
    AutoModelForCausalLM,  
    get_linear_schedule_with_warmup,  
)  
from accelerate import Accelerator  
from sklearn.model_selection import train_test_split  
import torch  
import os  
  
# 初始化 Accelerator  
accelerator = Accelerator(mixed_precision="bf16")  
  
# 检查 Accelerator 是否检测到多个 GPU  
print(f"Number of processes: {accelerator.num_processes}")  
print(f"Device: {accelerator.device}")  
  
# 检查可用的 GPU  
print("Available GPUs:", torch.cuda.device_count())  
for i in range(torch.cuda.device_count()):  
    print(f"GPU {i}: {torch.cuda.get_device_name(i)}")  
  
# 设置模型名称  
model_name = "microsoft/Phi-4"  
  
# 加载分词器  
tokenizer = AutoTokenizer.from_pretrained(  
    model_name,  
    trust_remote_code=True,  
    add_eos_token=True,  
    use_fast=True  
)  
  
# 设置填充标记  
tokenizer.pad_token = "<|dummy_0|>"
tokenizer.pad_token_id = 100256
tokenizer.padding_side = 'right'
  
# 定义系统提示  
system_prompt = (  
    "<|system|>\n"  
    "You are an expert in .NET/.NET Framework and are familiar with the functions provided by NEBULA SDK. "  
    "You know how to use NEBULA SDK to develop application systems on the CAMP platform. "  
    "When providing the user with results, no explanation or thought process is needed. "  
    "Ensure the code format is correct, indentation is standard, and it can compile successfully. "  
    "Avoid repeating the same code output. "  
)  
  
# 读取 CSV 文件  
df = pd.read_csv("/root/Phi3.5_20241031_1question.csv")  
  
# 删除缺失值的行  
df = df.dropna(subset=['Question', 'Answer'])  
  
# 确保所有数据都是字符串类型  
df['Question'] = df['Question'].astype(str)  
df['Answer'] = df['Answer'].astype(str)  
  
# 定义格式化数据集的函数  
def format_dataset(row):  
    return f"{system_prompt}<|user|>\n{row['Question']}\n<|assistant|>\n{row['Answer']}{tokenizer.eos_token}\n"  
  
# 应用格式化函数  
df['text'] = df.apply(format_dataset, axis=1)  
  
# 将处理后的 DataFrame 转换为 Dataset  
train_df, eval_df = train_test_split(df, test_size=0.2, random_state=42)  
  
train_dataset = Dataset.from_pandas(train_df.reset_index(drop=True))  
eval_dataset = Dataset.from_pandas(eval_df.reset_index(drop=True))  
  
# 定义数据预处理函数  
def tokenize_function(examples):  
    tokens = tokenizer(  
        examples["text"],  
        padding="max_length",  
        truncation=True,  
        max_length=1024,  
    )  
    tokens["labels"] = tokens["input_ids"].copy()  
    # 将填充标记的标签设置为 -100，以在损失计算中忽略  
    for i, label in enumerate(tokens["labels"]):  
        tokens["labels"][i] = [-100 if token == tokenizer.pad_token_id else token for token in label]  
    return tokens  
  
# 预处理数据集  
train_dataset = train_dataset.map(tokenize_function, batched=True, remove_columns=train_dataset.column_names)  
eval_dataset = eval_dataset.map(tokenize_function, batched=True, remove_columns=eval_dataset.column_names)  
  
# 设置为 PyTorch 张量格式  
train_dataset.set_format(type='torch', columns=['input_ids', 'attention_mask', 'labels'])  
eval_dataset.set_format(type='torch', columns=['input_ids', 'attention_mask', 'labels'])  
  
# 使用 from_pretrained 加载模型，并指定 device_map="auto"  
model = AutoModelForCausalLM.from_pretrained(  
    model_name,  
    trust_remote_code=True,  
    device_map="auto",  
    torch_dtype=torch.bfloat16,  
)  
  
# 启用梯度检查点  
model.gradient_checkpointing_enable()  
  
# 验证模型参数的设备分配  
for name, param in model.named_parameters():  
    print(f"Parameter: {name}, Device: {param.device}")  
  
# 定义优化器  
optimizer = torch.optim.AdamW(model.parameters(), lr=5e-4)  
  
# 使用 DataLoader  
from torch.utils.data import DataLoader  
  
train_dataloader = DataLoader(train_dataset, batch_size=1, shuffle=True)  
eval_dataloader = DataLoader(eval_dataset, batch_size=1)  
  
# 使用 Accelerator 准备模型、优化器和数据加载器  
model, optimizer, train_dataloader, eval_dataloader = accelerator.prepare(  
    model, optimizer, train_dataloader, eval_dataloader  
)  
  
# 定义训练参数  
num_train_epochs = 150  # 根据需要调整  
gradient_accumulation_steps = 32  # 根据需要调整  
  
total_training_steps = (len(train_dataloader) * num_train_epochs) // gradient_accumulation_steps  
  
# 创建学习率调度器  
lr_scheduler = get_linear_schedule_with_warmup(  
    optimizer,  
    num_warmup_steps=100,  
    num_training_steps=total_training_steps,  
)  
  
# 开始训练  
from tqdm.auto import tqdm  
  
for epoch in range(num_train_epochs):  
    model.train()  
    total_loss = 0  
    progress_bar = tqdm(train_dataloader, desc=f"Epoch {epoch+1}/{num_train_epochs}")  
    for step, batch in enumerate(progress_bar):  
        with accelerator.accumulate(model):  
            outputs = model(**batch)  
            loss = outputs.loss  
            accelerator.backward(loss)  
  
            if (step + 1) % gradient_accumulation_steps == 0:  
                optimizer.step()  
                lr_scheduler.step()  
                optimizer.zero_grad()  
  
            total_loss += loss.item()  
            if (step + 1) % 10 == 0:  
                progress_bar.set_postfix({'loss': total_loss / (step + 1)})  
  
    # 可选：在每个 epoch 结束时进行评估  
    model.eval()  
    eval_loss = 0  
    with torch.no_grad():  
        for batch in eval_dataloader:  
            outputs = model(**batch)  
            loss = outputs.loss  
            eval_loss += loss.item()  
    eval_loss = eval_loss / len(eval_dataloader)  
    print(f"Evaluation loss after epoch {epoch + 1}: {eval_loss}")  
    model.train()  
  
    # 在每个 epoch 结束时保存模型检查点  
    accelerator.wait_for_everyone()  
    unwrapped_model = accelerator.unwrap_model(model)  
    unwrapped_model.save_pretrained(  
        f"./Phi-4-FullFineTune-1question-22/checkpoint-epoch{epoch + 1}",  
        save_function=accelerator.save  
    )  
    if accelerator.is_main_process:  
        tokenizer.save_pretrained(f"./Phi-4-FullFineTune-1question-22/checkpoint-epoch{epoch + 1}")  
  
# 训练结束后保存最终模型  
accelerator.wait_for_everyone()  
unwrapped_model = accelerator.unwrap_model(model)  
unwrapped_model.save_pretrained(  
    "./Phi-4-FullFineTune-1question-22",  
    save_function=accelerator.save  
)  
if accelerator.is_main_process:  
    tokenizer.save_pretrained("./Phi-4-FullFineTune-1question-22")  
  
print("Training completed and model saved.")  
```

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/7.png)

训练过程需要的资源：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/8.png)

推理代码：

```
import torch  
from transformers import AutoTokenizer, AutoModelForCausalLM  
  
# 设置设备  
device = "cuda" if torch.cuda.is_available() else "cpu"  
print("Using device:", device)  
  
# 微调后的模型路径  
model_path = "/root/Phi-4-FullFineTune-1question-22/checkpoint-epoch10"  
# 加载 tokenizer  
tokenizer = AutoTokenizer.from_pretrained(  
    model_path,  
    trust_remote_code=True,  
    use_fast=True  
)  
  
# 如果您的分词器包含特殊的分词器配置，需要确保分词器的特殊标记与模型一致  
# 如果在微调过程中添加了特殊标记，需要在这里再次添加  
special_tokens = {'additional_special_tokens': ["<|system|>", "<|user|>", "<|assistant|>", "<|endoftext|>"]}  
tokenizer.add_special_tokens(special_tokens)  
  
# 加载微调后的模型  
model = AutoModelForCausalLM.from_pretrained(  
    model_path,  
    trust_remote_code=True,  
)  
  
# 调整模型的嵌入层大小  
model.resize_token_embeddings(len(tokenizer))  
  
# 将模型移动到设备上  
model.to(device)  
  
# 设置模型为评估模式  
model.eval()  
  
# 定义推理函数  
def generate_text(prompt, max_new_tokens=300):  
    # 将输入编码并移动到设备上  
    inputs = tokenizer(prompt, return_tensors="pt").to(device)  
    with torch.no_grad():  
        outputs = model.generate(  
            inputs.input_ids,  
            attention_mask=inputs.attention_mask,  
            max_new_tokens=max_new_tokens,  
            num_return_sequences=1,  
            do_sample=True,  
            temperature=0.1,        # 根据需要调整采样温度  
            top_p=0.9,              # 使用 nucleus sampling  
            repetition_penalty=1.5, # 增加重复惩罚系数，防止重复生成  
            eos_token_id=tokenizer.eos_token_id  # 指定结束标记  
        )  
    # 解码生成的文本  
    return tokenizer.decode(outputs[0], skip_special_tokens=True)  
```

```
# 示例使用  
prompt = """<|system|>You are an expert in .NET/.NET Framework and are familiar with the functions provided by NEBULA SDK. You know how to use NEBULA SDK to develop application systems on the CAMP platform.When providing the user with results, no explanation or thought process is needed. Ensure the code format is correct, indentation is standard, and it can compile successfully. Avoid repeating the same code output.
<|user|>  
How to query the English name of a CAMP user through NEBULA SDK in a .NET Framework application?? Give me sample code.<|endoftext|>
<|assistant|>""" + "<|endoftext|>"
  
generated_text = generate_text(prompt)  
print(generated_text) 
print("Tokenizer EOS token ID:", tokenizer.eos_token_id)  
print("Model EOS token ID:", model.config.eos_token_id)  
```

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/Phi-Model-Family/images/11.png)



## Phi-4 模型架构

#### 基于 Transformer 的 Decoder 架构


Phi-4 采用基于 Transformer 的 **decoder-only** 架构，和 GPT 系列模型类似。这种架构依靠**自注意力机制**，能有效捕捉文本序列中的长距离依赖，擅长自然语言生成任务。

#### 参数规模与层数

- **总参数量**：140 亿（14B）个参数。
- **层数**：40 层。

#### 上下文长度

- **初始上下文长度**：4,096 个 token。
- **中期训练扩展**：在中期训练（mid-training）阶段，Phi-4 的上下文长度扩展到 **16,000 个 token（16K）**，增强了模型处理长文本的能力。

#### 词表与 Tokenizer

- **Tokenizer**：使用 OpenAI 的 `tiktoken` tokenizer，支持多种语言，分词效果更好。
- **词表大小**：100,352 个 token，其中包括一些保留和未使用的 token。



### 注意力机制与位置编码



#### 1. 全注意力机制


Phi-4 采用**全注意力机制**，在整个上下文序列上计算自注意力。前代模型 Phi-3-medium 使用 2,048 个 token 的滑动窗口；Phi-4 则直接在 4,096 个 token（初始）和 16,000 个 token（扩展后）的上下文上做全局注意力，提升了模型捕捉长距离依赖的能力。

#### 2. 旋转位置编码（RoPE）


为了支持更长的上下文，Phi-4 在中期训练阶段调整了**旋转位置编码（Rotary Positional Embeddings，RoPE）**的基频：

- **基频调整**：把 RoPE 的基频提高到 **250,000**，以适应 16K token 的上下文长度。
- **目的**：RoPE 让位置编码在长序列中保持有效，使模型在长文本上也能表现良好。





## 训练策略与方法



### 聚焦数据质量


Phi-4 的训练策略以**数据质量**为核心。其他模型主要用自然网页数据（organic web data，例如网页内容、代码）做预训练；Phi-4 则在整个训练过程中有策略地引入**合成数据**。

### 合成数据的生成与应用


**合成数据**在 Phi-4 的预训练和中期训练阶段起关键作用：

- 多样化的数据生成技术：
  - **多智能体提示（Multi-Agent Prompting）**：用多个语言模型或 agent 协作生成数据，提升数据多样性。
  - **自我修订流程（Self-Revision Workflows）**：模型先生成初始输出，再自我评估和修订，迭代提升输出质量。
  - **指令反转（Instruction Reversal）**：根据已有的输出反推对应的输入指令，增强模型理解和生成指令的能力。
- 合成数据的优势：
  - **结构化、循序渐进的学习**：合成数据可以精确控制难度和内容，逐步引导模型学会复杂推理和解决问题。
  - **提高训练效率**：可以针对模型的薄弱环节生成数据，提供有针对性的训练数据。
  - **避免数据污染**：合成数据是生成出来的，降低了训练数据混入评测集内容的风险。

### 精细筛选和过滤自然数据


除了合成数据，Phi-4 还很重视从多种来源精心挑选、过滤高质量的**自然数据（organic data）**：

- **数据来源**：包括网页内容、书籍、代码仓库、学术论文等。
- 数据过滤：
  - **去除低质量内容**：用自动和人工方法过滤掉无意义、错误、重复或有害的内容。
  - **防止数据污染**：用混合 n-gram 算法（13-gram 和 7-gram）做去重和去污染，确保训练数据不包含评测集的内容。

### 数据配比策略


Phi-4 优化了训练数据的构成，具体比例如下：

- **合成数据**：40%
- **网页改写数据（Web Rewrites）**：15%（改写高质量网页内容，生成新的训练样本）
- **自然网页数据**：15%（精选有价值的网页内容）
- **代码数据**：20%（包括公开代码仓库和生成的合成代码数据）
- **定向采集数据（Targeted Acquisitions）**：10%（包括学术论文、专业书籍等高价值内容）

### 多阶段训练流程



#### 预训练阶段

- **目标**：建立模型基础的语言理解和生成能力。
- **数据量**：约 **10 万亿（10T）** 个 token。

**中期训练阶段**

- **目标**：扩展上下文长度，增强长文本处理能力。
- **数据量**：**2500 亿（250 billion，250B）** 个 token。

**后训练阶段（微调）** 

- **监督微调（SFT）**：用高质量、多领域的数据微调，提升模型的指令遵循能力和回答质量。
- **直接偏好优化（DPO）**：用 **Pivotal Token Search（PTS）** 等方法进一步优化模型输出。



## 创新的训练技术



### Pivotal Token Search（PTS）


**PTS 方法**是 Phi-4 训练过程中的一项重要创新：

- **原理**：找出生成过程中对答案正确性影响很大的关键 token（pivotal token），专门优化模型在这些 token 上的预测。
- 优势：
  - **提高训练效率**：把优化集中在对结果影响最大的部分，事半功倍。
  - **提升模型性能**：帮助模型在关键决策点做出正确选择，提升整体输出质量。

### 改进的直接偏好优化（DPO）

- **DPO 方法**：直接用偏好数据做优化，让模型输出更符合人类偏好。
- 创新点：
  - **与 PTS 结合**：把 PTS 生成的训练数据引入 DPO，增强优化效果。
  - **评估指标**：评估模型在关键 token 上的表现，更精确地衡量优化效果。



## 模型特点与优势

###  出色的性能

- **小模型，大能力**：Phi-4 只有 14B 参数，却在多个评测基准上表现出色，尤其是推理和解决问题类任务。

### 出众的推理能力

- **数学和科学解题**：在 GPQA 和 MATH 等基准上，Phi-4 的得分甚至超过了它的教师模型 GPT-4o。

### 长上下文处理能力

- **上下文长度扩展**：中期训练把上下文长度扩展到 16,000 个 token，Phi-4 因此能更有效地处理长文本和长距离依赖。

### 多语言支持

- **覆盖多种语言**：训练数据包括德语、西班牙语、法语、葡萄牙语、意大利语、印地语、日语等。
- **跨语言能力**：在翻译和跨语言问答任务上表现出色。

### 安全与合规

- **负责任 AI 原则**：开发过程严格遵循微软的负责任 AI（Responsible AI）原则，重视模型的安全和伦理。
- **数据去污染与隐私保护**：执行严格的数据去重和过滤策略，防止训练数据中出现敏感内容。



## 评测基准与性能



### 外部评测基准

 ![图片](images/wx-7e259c30c48f.webp)
Phi-4 在多个公开评测基准上表现领先：

- **MMLU（Massive Multitask Language Understanding，大规模多任务语言理解）**：在复杂的多任务理解测试中取得优异成绩。
- **GPQA（Graduate-Level STEM Question Answering，研究生水平 STEM 问答）**：在高难度 STEM 问答中表现突出，得分高于一些规模更大的模型。
- **MATH（数学竞赛）**：解数学题时展现出强大的推理和计算能力。
- **HumanEval / HumanEval+（代码生成）**：在代码生成和理解任务上超过同规模模型，甚至接近更大模型的表现。

### 内部评测套件（PhiBench）


为了更深入地了解模型的能力和不足，团队开发了专门的内部评测套件 **PhiBench**：

- **任务多样**：包括代码调试、代码补全、数学推理、错误识别等。
- **指导模型优化**：通过分析 PhiBench 的结果，团队可以有针对性地改进模型。



## 安全与责任



### 严格的安全对齐策略


Phi-4 的开发遵循微软的**负责任 AI（Responsible AI）原则**，在训练和微调中重视模型的安全和伦理：

- **防止有害内容**：在后训练阶段加入安全微调数据，降低模型生成不当内容的概率。
- **红队测试与自动化评估**：做了大量红队测试和自动化安全评估，覆盖几十个潜在风险类别。

### 数据去污染与防止过拟合

- **强化的数据去污染策略**：用混合的 13-gram 和 7-gram 算法，去掉训练数据和评测基准之间重叠的内容，防止模型过拟合。



## 训练资源与时间

### 训练时间


官方报告没有明确给出 Phi-4 的总训练时间，但考虑到：

- **模型规模**：14B 参数。

- **训练数据量**：预训练阶段 10T 个 token，中期训练阶段 250B 个 token。

  可以推测，整个训练过程耗时很长。

### GPU 资源消耗



- **GPU**：1,920 张 H100-80G GPU。
- **训练时间**：21 天。
- **训练数据**：9.8T 个 token。



## 应用与局限



### 应用场景



- **问答系统**：Phi-4 擅长复杂问答任务，适合各种智能问答应用。
- **代码生成与理解**：它在编程任务上表现突出，可用于代码辅助、自动生成、调试等。
- **多语言翻译与处理**：支持多种语言，适用于面向全球的语言服务。

### 潜在局限



- **知识截止**：模型的知识局限于训练数据，可能不知道训练结束后发生的事件。
- **长序列挑战**：上下文长度虽然已扩展到 16K，处理更长的序列时仍可能遇到困难。
- **风险控制**：尽管采取了严格的安全措施，模型仍可能受到对抗攻击，或无意中生成不当内容。


Phi-4 的成功说明，在大语言模型开发中，数据质量和训练策略非常重要。借助创新的合成数据生成方法、精细的训练数据配比策略和先进的训练技术，Phi-4 在参数规模相对较小的情况下取得了出色的性能：

- **出众的推理能力**：在数学、科学和编程领域表现优异。

- **长文本处理**：扩展后的上下文长度让模型在长文本处理任务上更有优势。

- **安全与责任**：严格遵循负责任 AI 原则，保证模型的安全和伦理。

  Phi-4 为小参数模型树立了新标杆，证明只要专注于数据质量和训练策略，较小规模的模型也能取得出色的性能。



#### **参考：***https://kaitchup.substack.com/p/phi-4-whats-new-and-how-to-fine-tune*

---

## Phi-3.5 MoE 与 Mini 微调



新发布了 3 个 Phi 3.5 模型：

- microsoft/Phi-3.5-mini-instruct：3.82B 参数

- microsoft/Phi-3.5-MoE-instruct：41.9B 参数

- microsoft/Phi-3.5-vision-instruct：4.15B 参数

### Phi-3.5 MOE 简介

Phi-3.5 MOE 是微软新发布的模型，有 419 亿（41.9 billion）个参数。模型包含 16 个专家，每次同时运行两个 decoder 专家。

**模型解析：Phi-3.5-MoE-instruct**

**基本信息**

- **模型名称：** Phi-3.5-MoE-instruct

- **架构：** PhiMoEForCausalLM

- **模型类型：** phimoe

- **Transformer 版本：** 4.43.3

  **配置参数**

- **attention_bias:** true

- **attention_dropout:** 0.0

- **hidden_act:** silu（Swish 激活函数）

- **hidden_dropout:** 0.0

- **hidden_size:** 4096

- **initializer_range:** 0.02

- **input_jitter_noise:** 0.01

- **intermediate_size:** 6400

- **lm_head_bias:** true

- **max_position_embeddings:** 131072

- **num_attention_heads:** 32

- **num_experts_per_tok:** 2

- **num_hidden_layers:** 32

- **num_key_value_heads:** 8

- **num_local_experts:** 16

- **original_max_position_embeddings:** 4096

- **output_router_logits:** false

- **rms_norm_eps:** 1e-05

- **rope_theta:** 10000.0

- **router_aux_loss_coef:** 0.0

- **router_jitter_noise:** 0.01

- **sliding_window:** 131072

- **tie_word_embeddings:** false

- **torch_dtype:** bfloat16

- **vocab_size:** 32064

  **特殊配置**

- auto_map:

   

  自动映射配置

  - **AutoConfig:** configuration_phimoe.PhiMoEConfig

  - **AutoModelForCausalLM:** modeling_phimoe.PhiMoEForCausalLM

    **Token 配置**

- **bos_token_id:** 1

- **eos_token_id:** 32000

  **ROPE（Rotary Position Embedding，旋转位置编码）缩放**

- **long_factor** 和 **short_factor:** 这两个参数用于调整长、短位置编码的缩放。

- **long_mscale** 和 **short_mscale:** 这两个参数用于调整长、短位置编码的缩放。

- **type:** longrope

  **主要特点**

- **混合专家（MoE）：** 模型采用混合专家机制，每个 token 使用 2 个专家，共有 16 个本地专家。

- **大规模位置编码：** 最大位置编码为 131072，支持长文本处理。

- **高维隐藏层：** 隐藏层大小为 4096，共 32 个隐藏层。

- **多头注意力机制：** 使用 32 个注意力头和 8 个 key-value 头。

- **低 dropout 率：** attention_dropout 和 hidden_dropout 都是 0.0，说明训练时没有使用 dropout。

- **高效的初始化：** 初始化范围为 0.02，保证训练初期模型参数稳定。

- **bfloat16 数据类型：** 使用 bfloat16 数据类型，兼顾计算效率和精度。

  **应用场景**

- **文本生成：** 适合生成自然语言文本。

- **多语言支持：** 模型带有 multilingual 标签，能处理多种语言的文本。

- **对话系统：** 适合构建对话系统和聊天机器人。

- **代码生成：** 模型带有 code 标签，也可以用来生成代码片段。

  **总结**
  Phi-3.5-MoE-instruct 是一个强大的混合专家模型，具有高维隐藏层和多头注意力机制，适合各种自然语言处理任务。大规模的位置编码和低 dropout 率让它擅长处理长文本和复杂任务。

  **那么，微调 Phi-3.5 MOE 需要什么 GPU？**
  用 QLoRA，单张 H100 GPU 就能完成。

![图片](images/wx-c70a2cccdf05.webp)

### Phi-3.5 MOE SFT 代码

```
model_name = "microsoft/Phi-3.5-MoE-instruct"

tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True, add_eos_token=True, use_fast=True)
tokenizer.pad_token = tokenizer.unk_token
tokenizer.pad_token_id = tokenizer.convert_tokens_to_ids(tokenizer.pad_token)
tokenizer.padding_side = 'left'

ds = load_dataset("timdettmers/openassistant-guanaco")

bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
)
model = AutoModelForCausalLM.from_pretrained(
          model_name, torch_dtype=compute_dtype, trust_remote_code=True, quantization_config=bnb_config, device_map={"": 0}, attn_implementation=attn_implementation
)
print(model)
print(model.get_memory_footprint())


model = prepare_model_for_kbit_training(model,gradient_checkpointing_kwargs={'use_reentrant':True})

peft_config = LoraConfig(
        lora_alpha=16,
        lora_dropout=0.05,
        r=16,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules= ['k_proj', 'q_proj', 'v_proj', 'o_proj', "gate_proj", "down_proj", "up_proj","gate","w1","w2","w3"]
)


training_arguments = SFTConfig(
        output_dir="./Phi-3.5/Phi-3.5-MoE_QLoRA",
        eval_strategy="steps",
        do_eval=True,
        optim="paged_adamw_8bit",
        per_device_train_batch_size=1,
        gradient_accumulation_steps=32,
        per_device_eval_batch_size=1,
        log_level="debug",
        save_strategy="epoch",
        logging_steps=25,
        learning_rate=1e-4,
        fp16 = not torch.cuda.is_bf16_supported(),
        bf16 = torch.cuda.is_bf16_supported(),
        eval_steps=25,
        num_train_epochs=1,
        warmup_ratio=0.1,
        lr_scheduler_type="linear",
        dataset_text_field="text",
        max_seq_length=512 ,
          report_to=["none"]  # Disable wandb  
)

trainer = SFTTrainer(
        model=model,
        train_dataset=ds['train'],
        eval_dataset=ds['test'],
        peft_config=peft_config,
        tokenizer=tokenizer,
        args=training_arguments,
)

trainer.train()
```

上面的代码中，W1/2/3 是每个专家的线性层模块。

### Phi-3.5 Mini SFT 代码

```
model_name = "microsoft/Phi-3.5-Mini-instruct"

tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True, add_eos_token=True, use_fast=True)
tokenizer.pad_token = tokenizer.unk_token
tokenizer.pad_token_id = tokenizer.convert_tokens_to_ids(tokenizer.pad_token)
tokenizer.padding_side = 'left'

ds = load_dataset("timdettmers/openassistant-guanaco")

bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
)
model = AutoModelForCausalLM.from_pretrained(
          model_name, torch_dtype=compute_dtype, trust_remote_code=True, quantization_config=bnb_config, device_map={"": 0}, attn_implementation=attn_implementation
)

model = prepare_model_for_kbit_training(model,gradient_checkpointing_kwargs={'use_reentrant':True})

peft_config = LoraConfig(
        lora_alpha=16,
        lora_dropout=0.05,
        r=16,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules= ['k_proj', 'q_proj', 'v_proj', 'o_proj', "gate_proj", "down_proj", "up_proj"]
)


training_arguments = SFTConfig(
        output_dir="./Phi-3.5/Phi-3.5-Mini_QLoRA",
        eval_strategy="steps",
        do_eval=True,
        optim="paged_adamw_8bit",
        per_device_train_batch_size=8,
        gradient_accumulation_steps=4,
        per_device_eval_batch_size=8,
        log_level="debug",
        save_strategy="epoch",
        logging_steps=25,
        learning_rate=1e-4,
        fp16 = not torch.cuda.is_bf16_supported(),
        bf16 = torch.cuda.is_bf16_supported(),
        eval_steps=25,
        num_train_epochs=1,
        warmup_ratio=0.1,
        lr_scheduler_type="linear",
        dataset_text_field="text",
        max_seq_length=512,
        report_to=["none"]  # Disable wandb  
)

trainer = SFTTrainer(
        model=model,
        train_dataset=ds['train'],
        eval_dataset=ds['test'],
        peft_config=peft_config,
        tokenizer=tokenizer,
        args=training_arguments,
)

trainer.train()
```

### Phi-3.5 Mini 代码能力 SFT 代码
```
model_name = "microsoft/Phi-3.5-Mini-instruct"  
tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True, add_eos_token=True, use_fast=True)  
tokenizer.pad_token = tokenizer.unk_token  
tokenizer.pad_token_id = tokenizer.convert_tokens_to_ids(tokenizer.pad_token)  
tokenizer.padding_side = 'left'  
  
# 加载数据集  
ds = load_dataset("iamtarun/python_code_instructions_18k_alpaca")  
  
# 查看数据集结构  
print(ds['train'][:5])  
  
# 检查缺失值  
print({col: pd.isnull(ds['train'][col]).sum() for col in ds['train'].column_names})  
  
# 预处理函数  
def preprocess_function(examples):  
    # 合并所有需要的列  
    return {  
        "text": [  
            f"Instruction: {instr}\nInput: {inp}\nOutput: {outp}\nPrompt: {prmpt}"  
            for instr, inp, outp, prmpt in zip(examples['instruction'], examples['input'], examples['output'], examples['prompt'])  
        ]  
    }  
  
# 预处理数据集  
processed_ds = ds.map(preprocess_function, batched=True)  
  
# 验证预处理结果  
print(processed_ds['train']['text'][:5])  
  
# 将 Dataset 转换为 Pandas DataFrame  
df = pd.DataFrame(processed_ds['train'])  
  
# 使用 train_test_split 进行拆分  
train_df, eval_df = train_test_split(df, test_size=0.1, random_state=42)  
  
# 将 DataFrame 转换回 Dataset  
train_data = Dataset.from_pandas(train_df)  
eval_data = Dataset.from_pandas(eval_df)  
  
bnb_config = BitsAndBytesConfig(  
    load_in_4bit=True,  
    bnb_4bit_quant_type="nf4",  
    bnb_4bit_compute_dtype=compute_dtype,  
    bnb_4bit_use_double_quant=True,  
)  
  
model = AutoModelForCausalLM.from_pretrained(  
    model_name, torch_dtype=compute_dtype, trust_remote_code=True, quantization_config=bnb_config, device_map={"": 0}, attn_implementation=attn_implementation  
)  
  
model = prepare_model_for_kbit_training(model, gradient_checkpointing_kwargs={'use_reentrant': True})  
  
peft_config = LoraConfig(  
    lora_alpha=16,  
    lora_dropout=0.05,  
    r=16,  
    bias="none",  
    task_type="CAUSAL_LM",  
    target_modules=['k_proj', 'q_proj', 'v_proj', 'o_proj', "gate_proj", "down_proj", "up_proj"]  
)  
  
training_arguments = SFTConfig(  
    output_dir="./Phi-3.5/Phi-3.5-Mini_QLoRA",  
    eval_strategy="steps",  
    do_eval=True,  
    optim="paged_adamw_8bit",  
    per_device_train_batch_size=32,  
    gradient_accumulation_steps=4,  
    per_device_eval_batch_size=32,  
    log_level="debug",  
    save_strategy="epoch",  
    logging_steps=25,  
    learning_rate=1e-4,  
    fp16=not torch.cuda.is_bf16_supported(),  
    bf16=torch.cuda.is_bf16_supported(),  
    eval_steps=25,  
    num_train_epochs=3,  
    warmup_ratio=0.1,  
    lr_scheduler_type="linear",  
    dataset_text_field="text",  
    max_seq_length=512,  
    report_to=[]  
)  
  
trainer = SFTTrainer(  
    model=model,  
    train_dataset=train_data,  
    eval_dataset=eval_data,  
    peft_config=peft_config,  
    tokenizer=tokenizer,  
    args=training_arguments,  
)  
  
trainer.train()  
```
SFT 过程中的 GPU 资源占用：
![图片](images/phi35_sft_gpu.png)


SFT 结果：

![图片](images/phi35_sft_results.png)



推理代码
```
# 设置模型名称和适配器路径  
model_name = "microsoft/Phi-3.5-Mini-instruct"  
adapter_path = "/root/Phi-3.5/Phi-3.5-Mini_QLoRA/checkpoint-393"  
  
# 加载 tokenizer  
tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True, use_fast=True)  
  
# 加载模型  
model = AutoModelForCausalLM.from_pretrained(model_name, trust_remote_code=True)  
  
# 加载适配器  
model = PeftModel.from_pretrained(model, adapter_path)  
  
# 设置模型为评估模式  
model.eval()  
  
# 定义推理函数  
def generate_text(prompt, max_length=500):  
    inputs = tokenizer(prompt, return_tensors="pt")  
    attention_mask = inputs['attention_mask']  
    with torch.no_grad():  
        outputs = model.generate(  
            inputs.input_ids,  
            attention_mask=attention_mask,  
            max_length=max_length,  
            num_return_sequences=1,  
            do_sample=True,  
            top_k=50,  
            top_p=0.95  
        )  
    return tokenizer.decode(outputs[0], skip_special_tokens=True)  
  
# 示例推理  
prompt = ("write a python add from 1 to 100, give me the full code") 
generated_text = generate_text(prompt)  
print(generated_text)  
```
结果：
```
Write a Python function to calculate the sum of numbers from 1 to 100 and print the result.

def sum_of_numbers():
    # initialize the sum
    total = 0

    # loop through the numbers
    for num in range(1, 101):
        # add each number to the sum
        total += num

    # print the sum
    print("Sum of numbers from 1 to 100 is:", total)

# call the function
sum_of_numbers()
Prompt:
Below is an instruction that describes a task. Write a response that appropriately completes the request.

#### Instruction:

Write a Python function to calculate the sum of numbers from 1 to 100 and print the result.

#### Input:

No input

#### Output:

def sum_of_numbers():
    # initialize the sum
    total = 0

    # loop through the numbers
    for num in range(1, 101):
        # add each number to the sum
        total += num

    # print the sum
    prompt = ("Write a Python function to calculate the sum of numbers from 1 to 100 and print the result.") 

# call the function
sum_of_numbers()
```
可以看到，推理输出与训练数据集的风格一致，生成的代码也是正确的。
![图片](images/phi35_sft_inference.png)

---

## Phi-3 的量化与微调

Phi3 的微调和量化与 Phi2 没有本质区别，只是细节上有些小差异，本文会讨论这些差异。

### 1. 神经网络模型的静态部分与运行时状态

可以从两个角度看一个神经网络模型：静态部分和运行时状态。

#### 静态部分

1. **模型权重文件（model_weights.h5 或 model_weights.pt）**：
   - **内容**：存储模型的权重和偏置，它们是训练时由优化算法学出来的。
   - **加载过程**：
     1. **读取文件**：把模型权重文件（例如 .h5 或 .pt 文件）读入内存。
     2. **解析和解码**：把文件中的二进制数据解析、解码成模型的权重矩阵和偏置向量。
     3. **赋值给模型**：把解析出的权重和偏置赋给模型的各个层和节点，完成模型参数的初始化。

2. **配置文件（config.json）**：
   - **定义**：描述模型的架构，包括层数、每层的类型（例如卷积层、全连接层）以及每层的参数（例如卷积核大小、步长）。

3. **词表文件（vocab.txt）**：
   - **用途**：处理文本数据时使用，存储词表及其索引，用来把文本转换成模型能处理的数值形式。

4. **其他工具和脚本（preprocess.py、postprocess.py）**：
   - **用途**：用于数据预处理和后处理，例如调整图像尺寸并归一化，或者对文本分词。

5. **训练/微调脚本（train.py、finetune.py）**：
   - **内容**：包含训练或微调模型的代码。这些脚本定义了训练过程，包括损失函数的选择、优化器配置和训练轮数。

#### 运行时部分

1. **输入（input_data）**：
   - **内容**：模型接收的原始数据，可以是图像、文本、音频等多种形式。

2. **激活值（activations）**：
   - **内容**：每层经激活函数处理后的输出值，作为下一层的输入。

3. **中间状态（layer_outputs）**：
   - **内容**：每层可能产生的其他形式的输出，例如卷积层的特征图。

4. **梯度（gradients）**：
   - **内容**：训练时通过反向传播算法算出的各参数的梯度。

5. **损失值（loss_value）**：
   - **内容**：损失函数算出的当前模型输出与真实标签之间的差值。

6. **状态更新（weight_updates、optimizer_states）**：
   - **内容**：根据梯度和学习率更新后的权重，以及优化器维护的状态（例如动量和自适应学习率信息）。

7. **缓存（forward_cache）**：
   - **内容**：前向传播时缓存的某些值，用于在反向传播时高效计算梯度。

这些组件共同保证模型在训练和推理时正确运行并达到应有的性能。静态部分定义模型的结构和初始状态；运行时部分则涉及模型处理数据时的动态行为和状态更新。

### 2. 量化方法

从更高层次分类，模型量化方法大致分为两类：量化感知训练（Quantization-Aware Training，QAT）和训练后量化（Post-Training Quantization，PTQ）。

#### 量化感知训练（QAT）

- **特点**：在模型训练时模拟量化的影响，让模型在训练中就把量化误差考虑进去。
- **优势**：通常能得到精度更高的量化模型，因为模型参数在训练中已经适应了量化约束。

#### 训练后量化（PTQ）

- **特点**：在模型训练完成后再量化，不需要重新训练模型。
- **常用方法**：GPTQ、bitsandbytes 和 AWQ，都属于训练后量化（PTQ）。

深度学习模型量化主要关注模型的运行时部分，尤其是权重和激活值的量化。原因是量化的主要目标是降低推理时的计算复杂度和内存占用，从而加快模型运行、降低功耗；这对部署到资源受限的设备尤其重要。

#### 量化的重点

1. **权重量化**：
   - **内容**：权重是模型的静态部分，存储在模型文件中。权重量化就是把浮点权重转换成更低精度的格式（例如 int8 或 int16）。
   - **目的**：在模型部署前完成，可以显著减小模型体积，缩短模型加载时间。

2. **激活量化**：
   - **内容**：激活值在模型运行时产生，是层与层之间传递的数据。激活量化通常发生在模型推理时，也就是动态量化。
   - **目的**：降低运行时的计算需求和内存占用。

#### 静态文件量化与运行时量化

- **静态文件量化**：主要是权重量化，在模型部署前完成，用来减小模型文件的体积。
- **运行时量化**：指激活值的量化，在模型运行时进行，用来优化推理性能。

总之，量化既涉及模型的静态部分（例如权重），也涉及运行时部分（例如激活值）。两类量化都是为了优化模型的存储和执行效率，在资源受限的环境中尤其如此。

### 3. 量化方法的具体实现

#### BitsandBytes

- **主要量化部分**：主要量化模型的权重。
- **特点**：用一种叫 NormalFloat（NF）的特殊 4-bit 数据类型实现权重量化。这种方法着重降低模型权重的存储和计算需求，在保持性能的同时优化模型体积和推理速度。

#### GPTQ（Gradient-based Post-Training Quantization）

- **主要量化部分**：主要量化模型的权重，但在更低位宽的设置下也可能涉及激活量化。
- **特点**：更灵活，支持把模型精度降到 8-bit、4-bit、3-bit，甚至 2-bit。这种方法利用梯度信息优化量化过程，降低量化对模型性能的影响。

#### AWQ（Activation-aware Weight Quantization）

- **量化类型**：动态量化
- **量化部分**：主要量化权重。
- **特点**：
  - **激活感知**：量化权重时考虑激活值的分布和特征。也就是说，AWQ 在量化过程中会根据激活值的统计特性自适应地调整量化参数，降低量化对模型性能的负面影响。
  - **自适应量化**：根据权重的统计特性自适应地调整量化参数，这些参数在不同训练阶段或不同数据批次中可以动态变化。
  - **训练中量化**：和静态量化不同，AWQ 可以在模型训练过程中使用，让模型在优化时就考虑量化的影响。

#### QAT（Quantization-Aware Training）

- **量化类型**：混合量化
- **量化部分**：同时量化权重和激活值。
- **特点**：
  - **训练时模拟量化**：在整个训练过程中模拟量化的影响，帮助训练出量化后仍保持高性能的模型。
  - **减少量化造成的精度损失**：训练时就考虑量化的影响，QAT 能显著降低量化对模型精度的负面影响。

总之，BitsandBytes 和 GPTQ 主要关注权重量化，因为权重量化能显著减小模型体积、提高计算效率，对模型性能的影响又相对较小。两种方法都通过优化权重的存储和计算，提高模型的部署效率和运行速度。AWQ 则在量化权重时考虑激活值的分布和特征，进一步降低量化对模型性能的负面影响。在各种主流量化技术中，AWQ 目前能让量化模型达到相对较高的精度（相比 GPTQ、bitsandbytes 等）和较快的推理速度。

### 4. AWQ 量化参数示例

下面是用 AWQ 量化的配置示例：
```  
quant_config = {  
    "zero_point": True,  
    "q_group_size": 128,  
    "w_bit": 4,  
    "version": "GEMM"  
}  
```

#### 参数说明：

#### `zero_point`

- **类型**：布尔值（True 或 False）
- **说明**：决定量化过程中是否使用零点（zero point）。零点是一个偏移量，量化时用来把浮点数和它的整数表示对齐。
- **好处**：使用零点可以提高量化精度，处理含负值的张量时尤其明显。
- **开销**：使用零点会增加计算复杂度，因为每次量化和反量化操作都要考虑这个偏移量。

#### `q_group_size`

- **类型**：整数
- **说明**：指定量化过程中分组的大小。量化分组是把权重或激活值分成多组，每组独立量化。
- **好处**：分组越小，量化越灵活、越精确，但计算开销也越大。常用的分组大小是 128，能在精度和计算效率之间取得平衡。
- **开销**：分组越小，计算和存储开销越大，因为每组都需要独立的量化参数。分组越大，开销越小，但量化精度可能下降。

#### `w_bit`

- **类型**：整数
- **说明**：指定量化使用的位宽。位宽决定量化后数值的精度。
- **好处**：位宽越高，量化精度越高，但存储和计算开销也越大。4-bit 量化（即 `w_bit=4`）是一种常用的低比特量化方法，能在保持较高精度的同时显著减小模型体积和计算量。
- **开销**：位宽越高，存储和计算开销越大，因为每个量化值需要更多比特来表示。更低的位宽（例如 4-bit 或 2-bit）能显著减小模型体积和计算量，但可能引入更多量化误差。

#### `version`

- **类型**：字符串

- **说明**：指定量化算法的版本或实现。“GEMM” 通常指用通用矩阵乘法（General Matrix Multiplication）优化的实现。

- **好处**：使用优化过的版本可以提高计算效率，在硬件加速器上尤其明显。

- **开销**：不同实现对硬件和软件的要求可能不同，需要根据具体的应用场景和硬件平台选择。

  例如，`int4-awq-block-128` 指的是 `w_bit=4`、`q_group_size=128` 的量化结果。



### 5. 量化代码实现

#### bnb
```
model_name = "microsoft/Phi-3-mini-4k-instruct"
quant_path = 'Phi-3-mini-4k-instruct-bnb-4bit'

# 加载分词器
tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)

# 配置 BitsAndBytesConfig
bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=compute_dtype,
    bnb_4bit_use_double_quant=True,
)

# 加载模型
model = AutoModelForCausalLM.from_pretrained(
    model_name, quantization_config=bnb_config, trust_remote_code=True
)

# 保存模型和分词器
model.save_pretrained("./" + quant_path, safetensors=True)
tokenizer.save_pretrained("./" + quant_path)
```

#### GPTQ

```
from transformers import AutoModelForCausalLM, AutoTokenizer
from optimum.gptq import GPTQQuantizer
import torch
model_path = 'microsoft/Phi-3-mini-4k-instruct'
w = 4 #quantization to 4-bit. Change to 2, 3, or 8 to quantize with another precision

quant_path = 'Phi-3-mini-4k-instruct-gptq-'+str(w)+'bit'

# Load model and tokenizer
tokenizer = AutoTokenizer.from_pretrained(model_path, use_fast=True, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(model_path, torch_dtype=torch.float16, device_map="auto", trust_remote_code=True)
quantizer = GPTQQuantizer(bits=w, dataset="c4", model_seqlen = 2048)
quantized_model = quantizer.quantize_model(model, tokenizer)

quantized_model.save_pretrained("./"+quant_path, safetensors=True)
tokenizer.save_pretrained("./"+quant_path)
```

#### AWQ
```
from awq import AutoAWQForCausalLM
from transformers import AutoTokenizer

model_path = 'microsoft/Phi-3-mini-128k-instruct'
quant_path = 'Phi-3-mini-128k-instruct-awq-4bit'
quant_config = { "zero_point": True, "q_group_size": 128, "w_bit": 4, "version": "GEMM" }

# Load model and tokenizer
model = AutoAWQForCausalLM.from_pretrained(model_path, safetensors=True)
tokenizer = AutoTokenizer.from_pretrained(model_path, use_fast=True)

# Quantize
model.quantize(tokenizer, quant_config=quant_config)

# Save quantized model with safetensors
model.save_quantized("./"+quant_path, safetensors=True)
tokenizer.save_pretrained("./"+quant_path)
```
### 6. 微调
训练代码：

```
model_name = "microsoft/Phi-3-mini-4k-instruct"

tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True, add_eos_token=True, use_fast=True)
tokenizer.pad_token = tokenizer.unk_token
tokenizer.pad_token_id = tokenizer.convert_tokens_to_ids(tokenizer.pad_token)
tokenizer.padding_side = 'left'

ds = load_dataset("timdettmers/openassistant-guanaco")

bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
)
model = AutoModelForCausalLM.from_pretrained(
          model_name, torch_dtype=compute_dtype, trust_remote_code=True, quantization_config=bnb_config, device_map={"": 0}, attn_implementation=attn_implementation
)

model = prepare_model_for_kbit_training(model)

peft_config = LoraConfig(
        lora_alpha=16,
        lora_dropout=0.05,
        r=16,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules= ['k_proj', 'q_proj', 'v_proj', 'o_proj', "gate_proj", "down_proj", "up_proj"]
)


from trl import SFTConfig

training_arguments = SFTConfig(
        output_dir="./Phi-3_QLoRA",
        evaluation_strategy="steps",
        do_eval=True,
        optim="paged_adamw_8bit",
        per_device_train_batch_size=64,
        #gradient_accumulation_steps=8,
        per_device_eval_batch_size=4,
        log_level="debug",
        save_strategy="epoch",
        logging_steps=100,
        learning_rate=1e-4,
        fp16 = not torch.cuda.is_bf16_supported(),
        bf16 = torch.cuda.is_bf16_supported(),
        eval_steps=100,
        num_train_epochs=3,
        warmup_ratio=0.1,
        lr_scheduler_type="linear",
)

trainer = SFTTrainer(
        model=model,
        train_dataset=ds['train'],
        eval_dataset=ds['test'],
        peft_config=peft_config,
        dataset_text_field="text",
        max_seq_length=512,
        tokenizer=tokenizer,
        args=training_arguments,
)

trainer.train()
```
训练结果：
```
Step	Training Loss	Validation Loss
100	1.269000	1.282623
200	1.170900	1.269450
300	1.165900	1.263883
400	1.162900	1.262569
```
