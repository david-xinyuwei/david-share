# 用 LLM 做评判：用大语言模型评估大语言模型

[![Area: Agents](https://img.shields.io/badge/Area-Agents-0078D4)](../../../Agents/README.md) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

*一种有效的评估方法，能快速提供反馈和监控*

## 在 Azure 上运行

本项目用 **Azure OpenAI Service**（GPT-4）作为评判模型来评估 LLM。

| 项目 | 详情 |
|---|---|
| **Azure 服务** | [Azure OpenAI Service](https://learn.microsoft.com/en-us/azure/ai-services/openai/) |
| **模型** | GPT-4（作为评判模型） |
| **计算资源** | 不需要 GPU VM — 通过 API 调用，按 token 付费 |

人工智能领域发展迅速，评估大语言模型（LLM）也变得越来越复杂。这些模型的能力范围很广，很难为它们生成的回答制定清晰、简单的评判标准。例如，LLM 的回答可能缺少上下文、内容重复、有语法错误、过于冗长，有时甚至不合逻辑。

为了解决这个问题，一个有效的办法是让大语言模型去评估其他大语言模型，也就是“LLM as Judge”方法。Chatbot Arena 等热门 benchmark 已经在用这种方法。让一个 LLM 给其他模型的回答打分或排序，可以在减少人工参与的同时拿到有价值的反馈。由于整个过程是自动化的，我们不必过多依赖人工评审，就能更方便地评估和改进这些模型。另外，模型在训练时可能已经见过传统公开 benchmark（如 MMLU）的数据；相比之下，用 LLM 做评判也是很好的替代方案。

**LLM as Judge 方法概述**

LLM as Judge 方法的核心，是用一个外部大语言模型，按照预先定义的标准审查和评估其他模型的输出。例如，评估聊天机器人的回复时，评判模型可以考察礼貌程度、偏见、语气、情感和准确性等方面。

**评判模型的几种实现方式**

- **成对比较**：评判模型比较同一个问题或 prompt 的两个回答，选出更好的一个。这种方法在模型开发阶段特别有用：可以比较模型的不同版本，也可以测试各种 prompt，找出最有效的选择。

- **单一评估**：评判模型根据特定的质量指标（例如语气或清晰度）评估单个回答，不需要额外的上下文信息。这种无参考的评估适用于没有标准答案、又需要评估回答质量的场景。

- **基于参考的评估**：把模型的回答与已知的参考答案（例如人工撰写的答案）做对比。这在摘要等应用中特别有用，因为这类应用需要确保回答准确反映原始材料。

  **设计有效的评判模型**

  要构建高效的 LLM 评判模型，应遵循以下步骤：

1. **明确评估标准**：定义清晰的评估标准，例如准确性、清晰度或礼貌程度。标准要简单、具体，确保评判模型每次只关注质量的一个方面。

2. **准备标注数据集**：构建一个标注数据集作为评估的基础，用来衡量评判模型的评估结果与预期结果的吻合程度。

3. **设计评估 prompt**：为评判模型编写清晰的 prompt，给出明确的指令。prompt 中应包含直接的打分选项，比如二选一（如“有帮助”与“没有帮助”），以提高评估的一致性和准确性。有时还可以要求评判模型解释它的判断，进一步提升评估质量。

4. **测试与优化**：在标注数据集上测试评判模型的表现，用精确率和召回率等指标来评估。如果结果不符合预期，可能需要调整 prompt 或模型参数。

5. **专家参与**：在设计和优化 prompt 时请领域专家参与，提高评估的相关性和准确性，满足产品的具体需求。

   **评判模型的优势与局限**

   **优势：**

- **灵活性高**：评判模型可以根据不同的评估标准和需求调整，适用于实时监控、微调新模型、参数优化等场景。

- **节省人力**：自动化的评估流程减少了对人工评审的依赖，加快了模型的开发和迭代。

  **局限：**

- **可能存在偏见**：评判模型可能带有训练数据中的偏见；如果指令不够清晰，还可能导致评估结果不一致。

- **隐私问题**：使用第三方 LLM API 做评估，可能引发数据隐私和安全方面的顾虑，处理敏感信息时尤其如此。

- **需要其他方法补充**：评判模型的评估结果最好与人工标注、用户反馈、传统机器学习模型和基于规则的检查结合使用，以获得更全面的质量评估。

  **注意事项：**

- **透明度要求**：撰写包含 LLM 评估的科研论文时，除非评判模型完全透明（其预训练数据、训练方法和模型架构的全部信息都已公开），否则不应使用 LLM 作为评判者。这有助于判断评判模型与被评估模型在训练数据、架构或词表上可能存在的重叠，从而避免评估结果出现偏差。

## 代码
我写了一个程序，在一个数据集上比较两个模型的表现，并让 GPT-4 来评判。先来看结果。代码稍后会推送到对应的 GitHub 仓库。

![图片](images/wx-f383bce18bd4.webp)

![图片](images/wx-9bf9dc20f12c.webp)

```
# Import libraries  
from datasets import load_dataset    
from vllm import LLM, SamplingParams    
import openai    
import gc    
import torch    
import matplotlib.pyplot as plt    
import asyncio    
import aiohttp    
import nest_asyncio    
import matplotlib  

# Fix event loop issues  
nest_asyncio.apply()    

# Set default font family for Matplotlib  
matplotlib.rcParams['font.family'] = 'DejaVu Sans'  # Or another available font  

# Set up Azure OpenAI API configuration  
openai.api_type = "azure"    
openai.api_base = "https://***.openai.azure.com/"  # Replace with your Azure OpenAI resource name    
openai.api_version = "2024-02-15-preview"          # Use the API version that supports GPT-4    
openai.api_key = "***"            # Replace with your Azure OpenAI API key    

# Define model names  
model_a = "HuggingFaceTB/SmolLM-135M-Instruct"    
model_b = "microsoft/Phi-3.5-mini-instruct"    
# The evaluation model is Azure OpenAI's GPT-4    

# Load dataset  
dataset = load_dataset("fka/awesome-chatgpt-prompts", split="train")    
prompts = dataset["prompt"]    

# Double the number of prompts used, if possible  
total_prompts = len(prompts)  
desired_prompts = total_prompts * 2  # Attempt to double  
prompts = prompts[:desired_prompts]  

print(f"Using {len(prompts)} prompts for evaluation.")  

# Use a small amount of data for testing (optional)  
# prompts = prompts[:10]  # Uncomment to use the first 10 prompts for testing    

# Define sampling parameters  
sampling_params = SamplingParams(temperature=0.0, top_p=0.95, max_tokens=500)    

def generate_model_outputs(model_name, prompts):    
    """Generate outputs from the specified model."""    
    llm = LLM(model=model_name, gpu_memory_utilization=0.2,max_model_len=1024)    
    outputs = llm.generate(prompts, sampling_params)    
    completions = [output.outputs[0].text.strip() for output in outputs]    
    del llm    
    torch.cuda.empty_cache()    
    gc.collect()    
    return completions    

# Generate outputs for Model A and Model B  
model_a_completions = generate_model_outputs(model_a, prompts)    
model_b_completions = generate_model_outputs(model_b, prompts)    

# Define evaluation template  
DEFAULT_PAIRWISE_SYSTEM_PROMPT = """I need to create a ranking list for various large language models. I will provide you with prompts and corresponding outputs from these models. Your task is to evaluate these responses and choose the model that produces the best output from a human perspective.  

## Instruction  

{prompt}  

## Model Outputs  

Below are the outputs from the models, each labeled with a specific model identifier.  

Output from Model 0:    
{response0}  

Output from Model 1:    
{response1}  

## Task  

Please evaluate these two models based on the quality and relevance of the results, and choose the model that generates the best result. Please reply only with the identifier of the best model ("0" or "1"), nothing else.  
"""    

# Prepare evaluation prompts  
judge_prompts = [    
    DEFAULT_PAIRWISE_SYSTEM_PROMPT.format(prompt=prompt, response0=c0, response1=c1)    
    for prompt, c0, c1 in zip(prompts, model_a_completions, model_b_completions)    
]    

# Asynchronously get evaluation results  
async def get_judgments(prompts):    
    headers = {    
        "api-key": openai.api_key,    
        "Content-Type": "application/json"    
    }    
    async with aiohttp.ClientSession() as session:    
        tasks = []    
        for prompt in prompts:    
            messages = [    
                {"role": "system", "content": "You are an expert language model evaluator."},    
                {"role": "user", "content": prompt}    
            ]    
            task = asyncio.ensure_future(    
                call_openai_api(session, headers, messages)    
            )    
            tasks.append(task)    
        responses = await asyncio.gather(*tasks)    
    return responses    

async def call_openai_api(session, headers, messages):    
    try:    
        async with session.post(    
            url=f"{openai.api_base}openai/deployments/gpt-4/chat/completions?api-version={openai.api_version}",    
            headers=headers,    
            json={    
                "messages": messages,    
                "temperature": 0.0,    
                "max_tokens": 1,    
            },    
            timeout=30    
        ) as resp:    
            result = await resp.json()    
            return result['choices'][0]['message']['content'].strip()    
    except Exception as e:    
        return "-1"  # Return '-1' if an exception occurs    

# Get evaluation results  
ranks = asyncio.run(get_judgments(judge_prompts))    

# Process evaluation results  
model_a_wins = ranks.count("0")    
model_b_wins = ranks.count("1")    
valid_judgments = [r for r in ranks if r in ["0", "1"]]    
total_judgments = len(valid_judgments)    

print(f"Model A wins: {model_a_wins}")    
print(f"Model B wins: {model_b_wins}")    
print(f"Total valid evaluations: {total_judgments}")    
print(f"Model A win rate: {model_a_wins / total_judgments * 100:.2f}%")    
print(f"Model B win rate: {model_b_wins / total_judgments * 100:.2f}%")    

# Visualize win rates  
labels = ['Model A', 'Model B']    
wins = [model_a_wins, model_b_wins]    
win_rates = [win / total_judgments * 100 for win in wins]    

plt.bar(labels, win_rates, color=['blue', 'orange'])    
plt.xlabel('Model')    
plt.ylabel('Win Rate (%)')    
plt.title('Model Comparison: Win Rates')    
plt.show()    
```
