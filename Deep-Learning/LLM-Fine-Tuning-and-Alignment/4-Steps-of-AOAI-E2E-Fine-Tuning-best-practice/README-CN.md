# AOAI 端到端微调 4 步最佳实践

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

本仓库先介绍如何基于 Persona 合成训练数据，再一步步微调 GPT-3.5 或其他开源模型。本文还会讨论如何通过调整微调参数提升微调效果。


## 在 Azure 上运行

本项目使用 **Azure OpenAI Service**。

| 项目 | 详情 |
|---|---|
| **Azure 服务** | [Azure OpenAI Service](https://learn.microsoft.com/en-us/azure/ai-services/openai/) |
| **计算资源** | 无需 GPU VM — 通过 API 调用，按 token 计费 |


## 第 1 步：从 HF 获取人物描述信息

argilla/FinePersonas-v0.1 是 HF（Hugging Face）上一个高质量的开放数据集，包含 2100 万（21 million）条详细的人物描述，用于生成多样、可控的合成文本。

指定一个 Persona，就能拿到对应的人物描述信息，再用 LLM 分别生成问题和答案。本仓库获取的是 Programmer 这一人物的信息，最终目的是微调模型的编程能力。

下图是根据 Programmer Persona 从 argilla/FinePersonas-v0.1 获取的初始信息。
此时数据集里只有 Persona 的描述：

![图片](images/wx-da28016f599a.webp)

我使用的代码：1.generatedata.py

```
(base) root@YOUR-VM:./ cat 1.generatedata.py
import sys
from tqdm import tqdm
from datasets import load_dataset
import json 

# 加载数据集
dataset = load_dataset("argilla/FinePersonas-v0.1", split="train", streaming=True)

# 过滤数据集以包含 "Programmer" 标签的条目
dataset = dataset.filter(lambda example: "Programmer" in example["labels"])

questions = []
counter = 0
max_personas = 500

# 遍历数据集并生成问题列表
for d in tqdm(dataset):
    questions.append([{      
        "role": "user",
        "content": "Generate a question that this persona can answer with expertise:\n\n"+d['persona']
    }])
    if max_personas == counter + 1:
        break
    counter += 1

print(len(questions))

# 将生成的问题列表持久化到本地的 JSON 文件中
with open('questions.json', 'w', encoding='utf-8') as f:
    json.dump(questions, f, ensure_ascii=False, indent=4)

print(f"Generated {len(questions)} questions and saved to questions.json")
```

## 第 2 步：基于 Persona 生成问题和答案

这一步根据从 HF 获取的 Persona 描述和我指定的 prompt，用 GPT-4 生成特定领域的问题和答案。此外，这一步还会过滤掉无关数据。

### 用 4o 生成问题

![图片](images/wx-71f9facc1db4.webp)

用 4o 生成答案

![图片](images/wx-6bb157d8fcd1.webp)

我使用的代码：2.generateanswer.py

```
import openai
import json
import re
import os  # Added to use environment variables

# Configure Azure OpenAI API key and endpoint
openai.api_type = "azure"
openai.api_base = "https://aoai*.azure.com/"
openai.api_version = "2024-02-15-preview"
openai.api_key ="*"

def generate_answer_with_aoai(question):
    print(f"Generating answer for question: {question[:50]}...")  # Print first 50 chars of the question
    response = openai.ChatCompletion.create(
        engine="gpt-4o-2",  # Using GPT-4 model
        messages=[
            {"role": "system", "content": "You are this persona: Programmer, Answer the following question."},
            {"role": "user", "content": question}
        ],
        temperature=0.7,
        max_tokens=1024,
        top_p=0.95,
        frequency_penalty=0,
        presence_penalty=0
    )
    answer = response.choices[0].message['content'].strip()

    # Use regular expression to remove sentences containing "a question", including newlines and double quotes
    pattern = r'\b[^.]*a question[^.]*[\.\n]*"'
    answer = re.sub(pattern, '', answer, flags=re.IGNORECASE).strip()

    print(f"Generated answer: {answer[:50]}...")  # Print first 50 chars of the answer
    return answer

def process_json_file(input_file, output_file, max_questions=50):
    print(f"Reading input file: {input_file}")
    # Read the input JSON file
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Create a list to store generated results
    results = []
    question_count = 0

    # Iterate through each conversation and generate answers
    for i, conversation in enumerate(data):
        for j, message in enumerate(conversation):
            if message['role'] == 'user':
                question = message['content']
                answer = generate_answer_with_aoai(question)

                # Add the result to the list
                results.append({
                    "question": question,
                    "answer": answer
                })
                print(f"Processed conversation {i+1}, message {j+1}")

                question_count += 1
                if question_count >= max_questions:
                    print(f"Reached the maximum number of questions: {max_questions}")
                    break
        if question_count >= max_questions:
            break

    # Save the results as a JSONL format file
    print(f"Writing output file: {output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        for result in results:
            json.dump(result, f, ensure_ascii=False)
            f.write('\n')
    print("Processing complete.")

def process_jsonl_file(input_file, output_file, max_questions=50):
    print(f"Reading input file: {input_file}")
    # Read the input JSONL file
    with open(input_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    # Create a list to store generated results
    results = []
    question_count = 0

    # Iterate through each line and generate answers
    for line in lines:
        if question_count >= max_questions:
            print(f"Reached the maximum number of questions: {max_questions}")
            break

        data = json.loads(line)
        if 'answer' in data:
            question = data['answer']
            answer = generate_answer_with_aoai(question)

            # Add the result to the list
            results.append({
                "prompt": question,
                "completion": answer
            })
            print(f"Processed question {question_count + 1}")

            question_count += 1
        else:
            print(f"Skipping line without 'answer' field: {line}")

    # Save the results as a JSONL format file
    print(f"Writing output file: {output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        for result in results:
            json.dump(result, f, ensure_ascii=False)
            f.write('\n')
    print("Processing complete.")

# Input and output file paths
input_file_1 = 'questions.json'
output_file_1 = 'answers.jsonl'
# Process the JSON file and generate answers, only process the first 50 questions
process_json_file(input_file_1, output_file_1, max_questions=300)

# Input and output file paths
input_file_2 = 'answers.jsonl'
output_file_2 = 'fine_tune_data.jsonl'
# Process the JSONL file and generate answers, only process the first 50 questions
process_jsonl_file(input_file_2, output_file_2, max_questions=300)

# Read fine_tune_data.jsonl file
with open('fine_tune_data.jsonl', 'r', encoding='utf-8') as f:
    fine_tune_data = [json.loads(line) for line in f]

# Read answers.jsonl file
with open('answers.jsonl', 'r', encoding='utf-8') as f:
    answers_data = [json.loads(line) for line in f]

# Generate answers and save to final-sft.jsonl file
with open('final-sft.jsonl', 'w', encoding='utf-8') as f:
    for answer_obj in answers_data:
        question = answer_obj['answer']

        # Use Azure OpenAI service to generate the answer
        response = openai.ChatCompletion.create(
            engine="gpt-4o-2",
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": question}
            ],
            temperature=0.7,
            max_tokens=150,
            top_p=0.95,
            frequency_penalty=0,
            presence_penalty=0
        )
        answer = response.choices[0].message['content'].strip()

        # If the answer is the default assistant's greeting, skip it
        if answer == "Hello! How can I assist you today?":
            print(f"Skipping question due to undesired response: {question}")
            continue  # Skip this entry

        # Build new JSON object
        new_obj = {
            "prompt": question,
            "completion": answer
        }
        # Write to final-sft.jsonl file
        f.write(json.dumps(new_obj, ensure_ascii=False) + '\n')

print("Generated file saved as final-sft.jsonl")
```

## 第 3 步：生成 AOAI 微调所需格式的训练数据

按照 AOAI 对微调语料的要求，生成可以直接用于微调的 JSONL 文件。

![图片](images/wx-2298a4f85152.webp)

我使用的代码：

```
import json

# 定义输入和输出文件路径
input_file = 'final-sft.jsonl'
output_file = 'aoai-final-sft.jsonl'

try:
    # 打开输入和输出文件
    with open(input_file, 'r', encoding='utf-8') as infile, open(output_file, 'w', encoding='utf-8') as outfile:
        total_lines = sum(1 for _ in infile)  # 计算总行数
        infile.seek(0)  # 重置文件指针到开头

        for i, line in enumerate(infile, start=1):
            # 读取每一行并解析为JSON对象
            data = json.loads(line)

            # 创建微调格式的消息列表
            messages = [
                {"role": "system", "content": "You are a professional and friendly programmer."},
                {"role": "user", "content": data["prompt"]},
                {"role": "assistant", "content": data["completion"]}
            ]

            # 将消息列表写入输出文件
            json.dump({"messages": messages}, outfile, ensure_ascii=False)
            outfile.write('\n')

            # 显示处理进度
            print(f"Processed {i}/{total_lines} lines")

    print(f"转换完成，输出文件为: {output_file}")

except FileNotFoundError:
    print(f"文件 {input_file} 未找到，请检查文件路径。")
except json.JSONDecodeError:
    print("JSON 解码错误，请检查输入文件格式。")
except Exception as e:
    print(f"发生错误: {e}")
```

## 第 4 步：AOAI SFT 最佳实践

这一步用第 3 步生成的 `aoai-final-sft.jsonl` 文件微调 AOAI GPT-3.5。微调过程中，我调整了训练参数和数据集，微调效果明显提升。

效果对比如下：

### 优化前

![图片](images/wx-b2ba783912ea.webp)

![图片](images/wx-91098148826a.webp)

### 优化后

![图片](images/wx-6926256a1b72.webp)

![图片](images/wx-efd5402e490d.webp)

### 优化过程中我做了什么

损失函数的波动主要靠调整 batch size 解决，过拟合主要靠扩大训练数据集解决。经过三轮优化，得到了更好的微调效果。

### 第一次 SFT

```
Number of epochs: 1
Batch size: 1
Learning rate multiplier: 1
100 Training data
```

### 第二次 SFT

```
Number of epochs: 3
Batch size: 1
Learning rate multiplier: 1
100 Training data
```

### 第三次 SFT

```
Number of epochs: 5
Batch size: 12
Learning rate multiplier: 1
500 Training data
```



## 同一 prompt 的测试结果

### SFT 前：

```
What are the key considerations when selecting a microcontroller for an embedded system in terms of power consumption, processing power, and peripheral support?

```

```
When selecting a microcontroller for an embedded system, there are several key considerations to keep in mind in terms of power consumption, processing power, and peripheral support. These considerations include:

Power Consumption: Power consumption is a critical factor, especially for battery-powered or energy-efficient devices. Look for microcontrollers with low power modes, sleep modes, and efficient power management features to minimize power consumption during idle or low activity periods.
Processing Power: The processing power of the microcontroller determines its ability to handle complex tasks and execute instructions quickly. Consider the required computational capabilities for your application and choose a microcontroller with an appropriate clock speed, number of cores, and performance-enhancing features like hardware accelerators or DSP capabilities.
Peripheral Support: Peripheral support is crucial as it determines the microcontroller's ability to interface with external devices and sensors. Consider the required peripherals for your application, such as UART, SPI, I2C, USB, Ethernet, ADC, PWM, etc. Ensure that the microcontroller has sufficient and compatible peripheral support to meet your system's requirements.
Memory: The amount of memory available on the microcontroller is essential for storing program code, data, and variables. Consider the size of your application and the required memory for efficient execution. Look for microcontrollers with sufficient Flash memory for program storage and RAM for data storage.
Development Tools and Ecosystem: Consider the availability and quality of development tools, software libraries, and community support for the microcontroller. A well-supported microcontroller with a robust ecosystem can significantly ease the development process and provide access to a wide range of resources and expertise.
Cost: Cost is an important consideration, especially for mass production or cost-sensitive projects. Evaluate the cost of the microcontroller, associated development tools, and any additional components required for your application.
Longevity and Availability: Consider the longevity and availability of the microcontroller. Ensure that the microcontroller is not at the end of its lifecycle and will be available for the desired duration of your product's lifecycle. This helps in avoiding potential issues with component availability and long-term support.

By considering these factors, you can select a microcontroller that best suits your embedded system's power consumption, processing power, and peripheral support requirements.
```

### SFT 后：

```
What are the key considerations when selecting a microcontroller for an embedded system in terms of power consumption, processing power, and peripheral support?
```

```
Power Consumption:
Operating Voltage: Choose a microcontroller that operates at a voltage suitable for your application. Lower voltage typically means lower power consumption.
Sleep Modes: Look for microcontrollers with multiple sleep modes to minimize power consumption during idle periods.
Dynamic Power Management: Some microcontrollers have features like clock gating, which can reduce power consumption by turning off unused peripherals.
Low-Power Modes: Some microcontrollers have specific low-power modes designed for specific tasks, such as low-power timers or low-power analog-to-digital converters (ADCs).
Processing Power:
Clock Speed: Consider the clock speed of the microcontroller. A higher clock speed generally means more processing power, but it also typically results in higher power consumption.
Core Architecture: Different core architectures (e.g., ARM, AVR, PIC) have different performance characteristics. Choose one that best suits your processing needs.
Instruction Set: Some microcontrollers have specialized instruction sets for specific tasks, such as digital signal processing (DSP) or floating-point arithmetic.
```

### 训练数据

```
{"messages": [{"role": "system", "content": "You are a professional and friendly programmer."}, {"role": "user", "content": "What are the key considerations when selecting a microcontroller for an embedded system in terms of power consumption, processing power, and peripheral support?"}, {"role": "assistant", "content": "When selecting a microcontroller for an embedded system, several key considerations need to be taken into account to ensure optimal performance, efficiency, and compatibility with the intended application. Here are the primary factors to consider:\n\n### 1. Power Consumption\n- **Operating Voltage:** Choose a microcontroller that operates at a suitable voltage level for your application. Low-voltage microcontrollers are beneficial for battery-powered devices.\n- **Active and Sleep Modes:** Evaluate the current consumption in active mode as well as in various low-power or sleep modes. Microcontrollers with efficient power management features can significantly extend battery life.\n- **Power-Saving Features:** Look for features like dynamic voltage scaling, clock gating, and low-power peripherals, which can help reduce power consumption.\n\n###"}]}
```

### 结果分析

为了评估 SFT 模型（即第二个模型）与训练集的一致性，可以从以下几个方面分析：

1. 结构
训练集和第二个模型的回答都采用分层结构，分别讨论“Power Consumption”（功耗）和“Processing Power”（处理能力）这两个主要方面。

2. 内容
功耗
工作电压：训练集提到了“Operating Voltage”，第二个模型也提到了。
休眠模式：训练集提到了“Active and Sleep Modes”，第二个模型提到了“Sleep Modes”。
节能特性：训练集提到了“Power-Saving Features”，第二个模型提到了“Dynamic Power Management”和“Low-Power Modes”，这两项都属于节能特性。
处理能力
时钟频率：训练集没有明确提到“Clock Speed”，但它是处理能力的一个重要方面，第二个模型提到了。
内核架构：训练集没有提到这一点，但它是处理能力的另一个重要方面，第二个模型提到了。
指令集：训练集没有提到这一点，但它是处理能力的一个具体方面，第二个模型提到了。
3. 详细程度
第二个模型回答的详细程度与训练集相当。虽然它在“Processing Power”部分补充了一些训练集里没有的细节（如“Core Architecture”和“Instruction Set”），但这些细节合理且相关。

4. 语言风格
第二个模型的语言风格与训练集一致，都专业而友好。

一致性评分
根据上面的分析，可以认为第二个模型与训练集的一致性相当高。具体评分如下：

- 结构一致性：100%

- 内容一致性：90%（因为它在“Processing Power”部分补充了一些训练集里没有的细节）

- 详细程度：95%（与训练集相当）

- 语言风格：100%

  

### 训练时间参考

4o SFT，229,000 个 token，batch size 为 12，耗时 41 分钟：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/1.png)

#### 总结

第二个模型与训练集的一致性评分约为 95%。它在结构、内容和语言风格上都与训练集高度一致，只是在“Processing Power”部分多了一些细节，而这些细节合理且相关。
