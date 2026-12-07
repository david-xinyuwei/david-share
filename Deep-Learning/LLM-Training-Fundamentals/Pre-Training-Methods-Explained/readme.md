# Pre-Training Methods Explained

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

This article provides a comprehensive guide to pre-training methods for large language models (LLMs), covering the fundamental concepts of pre-training vs fine-tuning, continuous pre-training (CPT), instruction pre-training with synthetic data, code demonstrations, and distributed training tools.

---


## Running on Azure

All experiments in this project were conducted on an **Azure GPU VM**.

| Item | Details |
|---|---|
| **Azure VM** | [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) |
| **GPU** | NVIDIA H100 NVL 94GB |


## Table of Contents

- [Part I: Pre-Training, Continuous Pre-Training, and Fine-Tuning — Core Concepts](#part-i-pre-training-continuous-pre-training-and-fine-tuning--core-concepts)
- [Part II: Pre-Training Code Demonstration (GPT-2)](#part-ii-pre-training-code-demonstration-gpt-2)
- [Part III: The Nature and Code Implementation of Continuous Pre-Training (CPT)](#part-iii-the-nature-and-code-implementation-of-continuous-pre-training-cpt)
- [Part IV: Instruction Pre-Training — Synthetic Data Approach](#part-iv-instruction-pre-training--synthetic-data-approach)
- [Part V: Fine-Tuning Methods Comparison](#part-v-fine-tuning-methods-comparison)
- [Part VI: Distributed Implementation of Training](#part-vi-distributed-implementation-of-training)

---

## Part I: Pre-Training, Continuous Pre-Training, and Fine-Tuning — Core Concepts

The goals of pre-training, the datasets used, and the number of GPUs required are all different. However, if we are to explain the difference from the essence of deep learning training, it is:

**Pre-training involves randomly initializing model parameters, constructing the model, and then training it on a large amount of unlabeled data to learn general features of the corpus; whereas fine-tuning loads parameters from the pre-trained model, retains the general features learned during pre-training, and trains the model on a small amount of high-quality labeled data to enhance the model's capability and performance on specific tasks.**

The parameters mentioned above include: weights, biases, Word Embeddings, Positional Encoding, attention mechanism parameters, etc.

### Pre-Training

**Pre-Training** aims to learn the fundamental structure and semantic features of a language using large-scale unsupervised datasets (such as text corpora). Pre-training typically involves the following steps:

1. **Random Initialization of Weights**: The model's parameters, such as weights and biases, are randomly initialized at the start of pre-training.
2. **Large-Scale Dataset**: Training is conducted using a vast amount of unsupervised data.
3. **Learning General Features**: The model learns the general features of the language by optimizing a loss function (e.g., the cross-entropy loss of a language model).

#### Key Points of Pre-Training

- **Random Initialization**: All model parameters (weights, biases, etc.) are random at the beginning of pre-training.
- **Large-Scale Data**: Training is done using a large-scale unsupervised dataset.
- **General Features**: The model learns the basic structure and semantic features of the language, providing a good starting point for subsequent tasks.

Recent foundation LLMs are pre-trained on trillions of tokens. Pre-training data is typically text extracted from the web, not targeted at any specific domain or task.

### Continuous Pre-Training (CPT)

**Continuous Pre-Training** is the process of continuing pre-training on a model that has already been pre-trained. This typically occurs when a model has already been trained on a large general dataset, but we want it to better understand a specific domain or type of data.

Technically, the weights of a continuously pre-trained model are no longer random, as they have been trained during the initial pre-training phase. CPT is especially useful when we want to teach a pre-trained LLM a new language or a very specific domain (where we have millions of tokens of domain data). You can think of it as fine-tuning, but without any specific task in mind.

For example, if we want to turn a base LLM into a Japanese legal assistant, continuously pre-training on millions of tokens from Japanese legal documents would make the LLM perform better in both the legal domain and the Japanese language. After CPT, we can fine-tune the model with a Japanese legal instruction dataset to create a chatbot specialized for that domain. This fine-tuning dataset would be relatively small. If we fine-tuned the base LLM directly on this small dataset without CPT, the model might struggle to generate Japanese text and understand legal terminology.

### Fine-Tuning

**Fine-Tuning** aims to optimize the model's performance on a specific task using a task-specific dataset. Fine-tuning typically involves the following steps:

1. **Loading Pre-Trained Weights**: The model's weights and biases are loaded from the pre-trained model.
2. **Task-Specific Data**: Training is conducted using a dataset specific to the task.
3. **Optimizing Task Performance**: The model adjusts its parameters by optimizing a loss function to improve performance on the specific task.

#### Key Points of Fine-Tuning

- **Loading Pre-Trained Weights**: The model's parameters are loaded from the pre-trained model, retaining the general features learned during pre-training.
- **Task-Specific Data**: Training is done using a dataset specific to the task.
- **Task Optimization**: The model's parameters are further adjusted to optimize performance on the specific task.

Fine-tuning does not necessarily involve labeled data, but in practice today it is basically performed with labeled datasets. For example, for a binary classification task, we need labeled sequences paired with labels (0 or 1). For instruction tuning, we need prompt-answer pairs so the model learns to generate correct answers given prompts.

### The Boundaries Between CPT and Fine-Tuning

The boundary between continuous pre-training and fine-tuning can be subtle:

| Dimension | Continuous Pre-Training | Fine-Tuning |
|-----------|------------------------|-------------|
| **Data Type** | Large amounts of unlabeled data | Relatively small labeled data |
| **Objective** | Better understanding of a specific domain or data type | Performing a specific task |
| **Weight Initialization** | Loaded from a pre-trained model | Loaded from a pre-trained model |
| **Task Specificity** | No specific task | Task-specific |

From a technical standpoint, continuous pre-training is actually a form of fine-tuning — the goal is to make the model better adapt to a specific domain. The key distinction lies in the nature of the datasets used and the training objective.

### Summary

1. **Training Efficiency**: Pre-training usually requires substantial computational resources and time because it involves training all model parameters on a large-scale dataset. Fine-tuning is relatively efficient as it builds on the pre-trained model and only requires further optimization on task-specific data.
2. **Model Performance**: The pre-trained model has already learned general language features, allowing fine-tuning to converge faster and perform better on specific tasks. Training a task-specific model from random initialization typically requires more data and time, and its performance may not match that of the pre-training + fine-tuning approach.
3. **Application Scenarios**: Pre-trained models can serve as general-purpose base models suitable for various downstream tasks. Fine-tuning allows for quick adaptation to different task requirements without the need to train a model from scratch. CPT bridges the gap when adapting to new domains or languages before task-specific fine-tuning.

---

## Part II: Pre-Training Code Demonstration (GPT-2)

*Reference: https://huggingface.co/docs/transformers/v4.44.0/en/model_doc/gpt2#transformers.GPT2LMHeadModel*

To pre-train GPT-2, we need to use the classes `GPT2LMHeadModel` and `GPT2Config`.

```python
# 配置
config = GPT2Config()

# Initialize the model from scratch
model = GPT2LMHeadModel(config)

# Initialize tokenizer
tokenizer = GPT2Tokenizer.from_pretrained("gpt2")
tokenizer.pad_token = tokenizer.eos_token

# 数据集
dataset = load_dataset("wikitext", "wikitext-2-raw-v1")

# Define tokenization function
def tokenize_function(examples):
    return tokenizer(examples["text"], truncation=True, padding="max_length", max_length=512, return_special_tokens_mask=True)

# 数据集
tokenized_datasets = dataset.map(tokenize_function, batched=True, remove_columns=["text"])

# Check dataset sizes
print("Train dataset size:", len(tokenized_datasets["train"]))
print("Validation dataset size:", len(tokenized_datasets["validation"]))

# 数据
data_collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)

# 训练
training_args = TrainingArguments(
    output_dir="./results",
    overwrite_output_dir=True,
    num_train_epochs=5,
    per_device_train_batch_size=64,
    save_steps=10_000,
    save_total_limit=2,
    remove_unused_columns=False,
    report_to=[],
    learning_rate=5e-4
)

# Create Trainer
trainer = Trainer(
    model=model,
    args=training_args,
    data_collator=data_collator,
    train_dataset=tokenized_datasets["train"],
    eval_dataset=tokenized_datasets["validation"]
)

# Move model to GPU if available
if torch.cuda.is_available():
    model.cuda()

# 训练
trainer.train()
```

Since the model is small, pre-training can be done with a single H100 GPU:

![image](images/wx-b121ed2dff77.webp)

The training result is as follows:

![image](images/wx-61c27553cdef.webp)

### Inference Validation

The trained model can be used for inference validation:

```python
# Load model and tokenizer
model = GPT2LMHeadModel.from_pretrained("./results/checkpoint-2870")
tokenizer = GPT2Tokenizer.from_pretrained("gpt2")

# Set pad_token
tokenizer.pad_token = tokenizer.eos_token

# Move model to GPU if available
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)

# Set model to evaluation mode
model.eval()

# Input text
input_text = "Once upon a time"

# Encode input text
inputs = tokenizer(input_text, return_tensors="pt", padding=True).to(device)

# Generate text
with torch.no_grad():
    outputs = model.generate(
        inputs.input_ids,
        attention_mask=inputs.attention_mask,
        max_length=100,
        num_return_sequences=1,
        no_repeat_ngram_size=2,
        early_stopping=True,
        temperature=0.7,
        top_p=0.9,
        do_sample=True,
        pad_token_id=tokenizer.eos_token_id
    )

# Decode generated text
generated_text = tokenizer.decode(outputs[0], skip_special_tokens=True)
print(generated_text)
```

The inference result is as follows:

![image](images/wx-c57f58e7a803.webp)

---

## Part III: The Nature and Code Implementation of Continuous Pre-Training (CPT)

### I. Pre-Training, Continued Pre-Training and Fine-Tuning

Let's start with three concepts: pre-training, continued pre-training and fine-tuning.

- Pre-training is the process of training a model from scratch, starting from randomly initialized weights. It usually happens at the very beginning of model training, and its purpose is to let the model learn general knowledge and patterns. Recent foundation large language models (LLMs) are pre-trained on trillions of tokens. Pre-training data is usually text extracted from the web and is not aimed at any particular domain or task.

- Continued pre-training is the process of further pre-training a model that has already been pre-trained. It usually happens when a model has already been trained on a large general-purpose dataset, but we want it to better understand a particular domain or type of data. Technically, the weights of a model in continued pre-training are no longer random, because they were already trained during pre-training. Continued pre-training is especially useful when we want to teach a pre-trained LLM a new language or a very specific domain (for which we have millions of tokens). You can think of it as fine-tuning without any specific task.

- Fine-tuning is performed on a model whose weights have already been trained on some data. Fine-tuning does not necessarily involve labeled data, but in practice it is almost always done with labeled datasets today. The main idea of fine-tuning is to use the knowledge the pre-trained model has learned and, through small parameter adjustments, make the model perform better on a new task. For fine-tuning, we need training examples that illustrate our target task. For example, for a binary classification task, we need token sequences paired with the label 0 or 1. We want the model to learn the label given the token sequence. For instruction fine-tuning, we need prompt-answer pairs. We want the model to learn the answer given the prompt.

Overall, pre-training, continued pre-training and fine-tuning are all important steps of model training, and each of them trains the model on large amounts of data to extract useful features and knowledge. Their focus and use cases differ, however: pre-training is about learning general knowledge from large amounts of general-purpose data; continued pre-training builds on an existing pre-trained model to learn more about a specific domain or type of data; and fine-tuning builds on an existing pre-trained model and uses small parameter adjustments to make the model perform better on a new task.

In practice, for example, if we want to turn a base LLM into a Japanese legal assistant, continued pre-training on millions of tokens of legal documents written in Japanese will make the LLM perform better both in the legal domain and in Japanese.

The boundary between continued pre-training and fine-tuning is admittedly a bit tricky. Let's go over it once more:

- Continued pre-training: further training of an already pre-trained model on large amounts of unlabeled data. The goal is to make the model better understand a particular domain or type of data, not to target any specific task. For example, if we have a model pre-trained on English internet text, we might continue pre-training it on medical text so that it better understands medical terms and concepts.
- Fine-tuning: further training of an already pre-trained model on a relatively small labeled dataset. Note that although fine-tuning can be done with unlabeled data, today it is usually done with labeled datasets. The goal is to make the model able to perform a specific task. For example, we might fine-tune on a dataset of medical questions and their answers so that the model can answer medical questions.

So the boundary lies in:

- The type of data: continued pre-training uses large amounts of unlabeled data, while fine-tuning uses relatively small labeled data.
- The goal: continued pre-training aims to make the model better understand a particular domain or type of data, while fine-tuning aims to make the model able to perform a specific task.

### CPT Dataset Analysis: HuggingFaceFW/fineweb-edu

Back to the Japanese training scenario: let's see whether the dataset is actually labeled or unlabeled.

HuggingFaceFW/fineweb-edu

![image](images/wx-44860e126113.webp)

Let's analyze the dataset shown in the image.

#### Dataset Fields

1. **text**:
   - **Type:** string
   - **Description:** the content of the text data, probably passages extracted from web pages or other documents.
2. **id**:
   - **Type:** string
   - **Description:** a unique identifier (UUID) that identifies each record.
3. **dump**:
   - **Type:** category (classes)
   - **Description:** the category of the data source. In this dataset, all records come from "CC-MAIN-2013-20".
4. **url**:
   - **Type:** string
   - **Description:** the URL of the data source, pointing to the original web page.
5. **file_path**:
   - **Type:** string
   - **Description:** the file path, pointing to where the data is stored.
6. **language**:
   - **Type:** category (classes)
   - **Description:** the language of the text. In this dataset, all records are English ("en").
7. **language_score**:
   - **Type:** floating point (float64)
   - **Description:** the confidence score of language identification, i.e. how confident the detector is that the text is in a given language.
8. **token_count**:
   - **Type:** integer (int64)
   - **Description:** the number of tokens in the text, i.e. the number of words or symbols it contains.
9. **score**:
   - **Type:** floating point (float64)
   - **Description:** a score, possibly rating the quality or relevance of the text.
10. **int_score**:
    - **Type:** integer (int64)
    - **Description:** an integer score, possibly another rating of the quality or relevance of the text.

#### Data Analysis

- **Size:** the dataset contains 1.28B rows, which makes it a very large dataset.
- **Field distribution:** most fields have uniform values. For example, every record in the `language` field is "en", meaning all of the text is English. Every record in the `dump` field is "CC-MAIN-2013-20", meaning the data comes from the same source.
- **Text length:** the length of the `text` field ranges from 150 to 59.3k characters, which shows the diversity of the text data.
- **Token count:** the `token_count` field gives the number of tokens in each text, ranging from 35 to 16k, which reflects the length and complexity of the texts.
- **Scores:** the `language_score` and `score` fields score the text, possibly to assess text quality or the confidence of language identification. Most records have a `language_score` between 0.86 and 0.89, which indicates high confidence.

#### Conclusion

This dataset mainly contains text extracted from web pages or documents. Each record has a unique identifier, data source, URL, file path, language, language-confidence score, token count, text score and so on. Although these fields provide rich context, they do not provide explicit input-output pairs, so the data should be treated as **unlabeled data**. It can be used for unsupervised learning tasks or for further data processing and analysis.

### II. Digging Deeper into Continued Pre-Training and Fine-Tuning

Technically, continued pre-training is really a form of fine-tuning. Our goal is to adapt the model better to a specific domain. The main differences between continued pre-training and fine-tuning lie in the nature of the datasets used and in the goal.

Fine-tuning needs concrete training examples that show our target task. For example, in a binary classification task, we need token sequences and their labels (0 or 1), so that the model learns to predict the label for a given token sequence. For instruction fine-tuning, we need prompt-answer pairs, so that the model learns to generate the correct answer for a given prompt.

Continued pre-training, on the other hand, only aims to adapt the model's weights to a new domain and involves no specific task. Any text from the target domain will do. For example, if we want to turn a base LLM into a Japanese legal assistant, we can pre-train it on a large number of tokens from Japanese legal documents, which makes the LLM perform better in the legal domain and in Japanese. After this pre-training, we can fine-tune the model on a Japanese legal instruction dataset to turn it into a chatbot dedicated to that domain. This fine-tuning dataset will be relatively small. If we fine-tuned the base LLM directly on it without continued pre-training, the model might struggle to generate Japanese and to understand legal terminology.

Continued pre-training also uses slightly different hyperparameters from fine-tuning, especially with LoRA or QLoRA. Because we want the model to adapt to a new domain or language, the token embeddings and the language-model head must be updated, so that the model can better model the in-domain tokens and terms that are rare in the base LLM's pre-training data. With LoRA or QLoRA, it is also recommended to use a higher rank than usual, that is, more trainable parameters, so that the adapter has enough capacity to learn the features of the new domain.

### CPT Code Implementation with Unsloth

The core code is as follows:

```python
# Load a pre-quantized version of Llama 3
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name = "unsloth/llama-3-8b-bnb-4bit",
    max_seq_length = max_seq_length,
    dtype = dtype,
    load_in_4bit = load_in_4bit,
)

model = FastLanguageModel.get_peft_model(
    model,
    r = 128,
    target_modules = ["q_proj", "k_proj", "v_proj", "o_proj",
                      "gate_proj", "up_proj", "down_proj",
                      "embed_tokens", "lm_head",], # Add for continual pretraining
    lora_alpha = 32,
    lora_dropout = 0, # Supports any, but = 0 is optimized
    bias = "none",    # Supports any, but = "none" is optimized
    use_gradient_checkpointing = "unsloth", # True or "unsloth" for very long context
    random_state = 3407,
    use_rslora = True,
)

dataset = load_dataset("HuggingFaceFW/fineweb-edu", "sample-10BT", split = "train[:10%]",)

trainer = UnslothTrainer(
    model = model,
    tokenizer = tokenizer,
    train_dataset = dataset,
    dataset_text_field = "text",
    max_seq_length = max_seq_length,
    dataset_num_proc = 8,

    args = UnslothTrainingArguments(
        per_device_train_batch_size = 2,
        gradient_accumulation_steps = 8,
        warmup_ratio = 0.1,
        max_steps = 2000,

        # Select a 2 to 10x smaller learning rate for the embedding matrices!
        learning_rate = 5e-6,
        embedding_learning_rate = 1e-6,

        fp16 = not is_bfloat16_supported(),
        bf16 = is_bfloat16_supported(),
        logging_steps = 10,
        save_steps = 100,
        save_total_limit = 10,
        optim = "adamw_8bit",
        weight_decay = 0.00,
        lr_scheduler_type = "cosine",
        seed = 3407,
        output_dir = "./Llama-3-8B-fineweb-edu-r128a32wd0lstcosinelr5e06-10BT",
    ),
)

trainer_stats = trainer.train()
```

Compared with standard QLoRA fine-tuning, the code above differs roughly as follows:

- **r=128**: we want to give the model enough capacity to learn new knowledge, and the more trainable parameters, the better. That is why continued pre-training is best done with a high rank, higher than the rank commonly used for LoRA fine-tuning.
- **"embed_tokens", "lm_head"**: continued pre-training wants the model to learn new token embeddings so that it can better model the in-domain terms or words in the training data. The token embeddings and the language-modeling head need to be fully fine-tuned.
- **use_rslora = True**: use rank-stabilized LoRA.
- **dataset = load_dataset("HuggingFaceFW/fineweb-edu", "sample-10BT", split = "train[:10%]")**: pre-train on FineWeb-Edu. I used the smallest sample Hugging Face has released, which is still very large (10B tokens).
- **embedding_learning_rate = 1e-6**: Unsloth recommends a lower learning rate for the embeddings. They have already been pre-trained on billions of tokens and do not need to be updated too aggressively.

Continued pre-training is very important for preparing an LLM for tasks in domains or languages it rarely saw during pre-training.

On the other hand, continued pre-training on data from a domain the LLM has already largely mastered will not have much effect.

In addition, because it needs a lot of data, continued pre-training can be quite expensive. With QLoRA and Unsloth, we can speed up pre-training and make it more memory-efficient at the same time.

### III. LoRA vs rsLoRA

LoRA (Low-Rank Adaptation) is a method for fine-tuning large language models (LLMs) that adds a small number of trainable parameters to the model while keeping the original model parameters unchanged. Specifically, LoRA decomposes a large weight matrix into two smaller weight matrices, approximating full supervised fine-tuning with much higher parameter efficiency. In practice, LoRA uses very low ranks (for example 4 to 32), far below the model dimension of 4096 of models such as Mistral 7B or Llama 2 7B.

One limitation of LoRA, however, is that performance does not improve further as the adapter rank increases. This is mainly because LoRA's learning is limited beyond very low adapter ranks.

Rank-Stabilized LoRA (rsLoRA) is an improved LoRA method that corrects this limitation simply by dividing the LoRA adapters by the square root of their rank. As a result, rsLoRA makes better use of higher adapter ranks than LoRA and achieves better performance.

In short, the main difference between rsLoRA and LoRA is that rsLoRA stabilizes the rank to solve LoRA's performance saturation at high ranks, which yields better fine-tuning performance. This lets rsLoRA outperform LoRA in some cases. The rsLoRA method is also now available in Hugging Face's PEFT package.

*Reference: https://kaitchup.substack.com/p/continued-pre-training-llama-3-and*

---

## Part IV: Instruction Pre-Training — Synthetic Data Approach

### Concept of Instruction Pre-Training

[Instruction Pre-Training](https://huggingface.co/instruction-pretrain/instruction-synthesizer) is a new pre-training method proposed by Microsoft, which details how to generate and use synthetic instruction-response pairs to pre-train large language models (LLMs).

Traditional pre-training methods involve directly pre-training on raw corpora. In contrast, instruction pre-training enhances the raw text by generating instruction-response pairs through an instruction synthesizer. Microsoft's evaluation shows that LLMs pre-trained with instruction pre-training significantly outperform those pre-trained with standard methods across various tasks.

### Working Principle of the Instruction Synthesizer

Given raw text, the instruction synthesizer generates paired instructions and responses, which can be one-to-one or a few examples. Microsoft fine-tuned the instruction synthesizer using multiple datasets covering a wide range of tasks and domains.

### Process of Generating Instructions

Microsoft extracted 200M segments (200B tokens) of text samples from the RefinedWeb dataset. The instruction synthesizer generated instruction-response pairs from these samples, which were then re-input into the synthesizer to generate more examples. Ultimately, 200M instruction-response pairs were generated and mixed with the original samples for pre-training.

### Experimental Results

Microsoft conducted pre-training experiments on LLMs of different sizes. The results showed that models using instruction pre-training performed better on public benchmarks than those pre-trained only on raw text. They also conducted continued pre-training experiments, showing that the advantages of instruction pre-training vary by task.

### Data

Microsoft has released the instruction synthesizer on the Hugging Face Hub and provided code examples. The article demonstrates how to use this code to generate instruction-response pairs for a financial dataset, which can be used for training or continued pre-training of models.

The current synthesizer model is based on the Mistral-7B model. The synthetic instruction-response pair method proposed by Microsoft is currently the best, outperforming previous methods like Ada-instruct. Future improvements can be made by fine-tuning larger models.

![image](images/wx-5a3e1eb9634c.webp)

### Can Instruction Pre-Training Generate Labeled Data from Unlabeled Data?

Microsoft's instruction pre-training method can be used to generate labeled data from unlabeled data. Specifically, the instruction synthesizer can convert raw, unlabeled text into paired instructions and responses, thereby generating labeled data. This method can be applied to various tasks and domains, including but not limited to question answering, text classification, and named entity recognition. Below is a brief step-by-step guide on how to use the instruction synthesizer to generate labeled data:

1. **Prepare Raw Data**: Collect raw, unlabeled text data, such as financial news, social media posts, technical documents, etc.
2. **Load the Instruction Synthesizer Model**: Use the instruction synthesizer model released by Microsoft, available for download on the Hugging Face Hub. Install necessary dependencies like vLLM.
3. **Generate Instruction-Response Pairs**: Process the raw text using the instruction synthesizer model to generate paired instructions and responses. These pairs can be considered labeled data. For example, for a financial news snippet, the synthesizer might generate a question (instruction) and a corresponding answer (response), thereby labeling the snippet.
4. **Save the Generated Data**: Save the generated instruction-response pairs as a new dataset, which can be used for subsequent model training or evaluation.

### Can Instruction Pre-Training Completely Replace Manual Labeling?

While Microsoft's instruction pre-training method can generate a large number of question-answer pairs, thereby reducing the need for manual data labeling, it is still unrealistic to completely eliminate the need for manual labeling. Here are some factors to consider:

1. **Quality and Accuracy of Generated Data**: Automatically generated data may not be as accurate as manually labeled data. The generated question-answer pairs may contain errors or inaccuracies, especially when dealing with complex or ambiguous text. Therefore, manual review and correction of the generated data are still necessary.

2. **Domain-Specific Knowledge**: Some domains may require specific expertise, and automatically generated question-answer pairs may not fully capture these details. For example, texts in fields like medicine or law may require professional annotation to ensure data accuracy and reliability.

3. **Model Limitations**: Although instruction synthesizer models can generate high-quality question-answer pairs, they still have limitations. For example, the model may generate repetitive question-answer pairs or perform poorly when handling long texts. Human intervention can help identify and correct these issues.

4. **Diversity and Coverage**: Automatically generated question-answer pairs may lack diversity and coverage. Manual annotation can ensure that the dataset covers a wider range of scenarios and question types, thereby improving the model's generalization ability.

5. **Ethical and Legal Issues**: In some cases, automatically generated data may involve ethical and legal issues. For example, the generated question-answer pairs may contain sensitive information or violate privacy. Manual review can help identify and address these issues.

6. **Model Training and Evaluation**: Even if automatically generated data is used for initial training, manually labeled data is still needed for model evaluation and validation. This ensures the model's performance in the real world.

Therefore, the best practice is to combine automatic generation and manual annotation methods to obtain high-quality training data. This approach leverages the efficiency of automatic generation while ensuring data accuracy and reliability.

### Instruction Pre-Training Code Example

```bash
!pip install vllm
!git clone https://github.com/microsoft/LMOps.git
%cd LMOps/instruction_pretrain/
```

```python
from vllm import LLM, SamplingParams
from utils.read_compre import get_dataset, cook_pt_entries, run
from datasets import load_dataset
```

```python
raw_texts = load_dataset("ugursa/Yahoo-Finance-News-Sentences", split="train")
text_field = "text" # column of the dataset that contain the raw text

raw_texts = [text for text in raw_texts[text_field]]
print(f'Number of raw texts: {len(raw_texts)}')

STOP=5 # Stop after this many examples
raw_texts = raw_texts[:STOP]
max_model_len = 4096
max_new_tokens = 1000
sampling_params = SamplingParams(temperature=0, max_tokens=max_new_tokens)
llm = LLM(model="instruction-pretrain/instruction-synthesizer", max_model_len=max_model_len)
```

```python
N = len(raw_texts) # Number of raw texts
M = 2  # M-shot example

prev_examples = []
BSZ = (N+M-1)//M
for round in range(M):
    cur_raw_texts = raw_texts[round*BSZ: (round+1)*BSZ]
    # load data
    split = get_dataset(prev_examples=prev_examples,
                        cur_raw_texts=cur_raw_texts,
                        max_model_len=max_model_len,
                        max_new_tokens=max_new_tokens)
    prev_examples = run(split, llm, sampling_params)
```

```python
instruction_augmented_texts = []
for idx, entry in enumerate(prev_examples):
    texts = cook_pt_entries(read_collection=entry, random_seed=idx+1345)
    instruction_augmented_texts.extend(texts)
```

```python
for idx, text in enumerate(instruction_augmented_texts):
    print(f'## Instruction-augmented Text {idx+1}\n{text}\n')
```

In this context, M represents the number of examples generated, specifically the number of few-shot examples. More precisely, M indicates how many instruction-response pairs will be generated for each raw text segment during the pre-training process:

- **M = 2**: Each raw text segment will generate 2 instruction-response pairs. This setting is used for general pre-training from scratch, aiming to enhance the model's multitask learning capability without significantly increasing the data volume.
- **M = 3**: Each raw text segment will generate 3 instruction-response pairs. This setting is used for domain-adaptive continual pre-training, aiming to generate more examples to better adapt to specific domain requirements while maintaining a certain level of generality.

### Sample Output

```
## Instruction-augmented Text 1
China's CMOC Group, which boosted its cobalt output by 144% during the first three quarters of 2023, is now on track to become the world's biggest cobalt producer, overtaking commodity group Glencore. Curious minds, it's your turn! Answer these questions:

Problem: What is the CMOC Group?
Answer: China's CMOC Group

Problem: What did the CMOC Group increase by 144%?
Answer: its cobalt output

Problem: When did the CMOC Group increase its cobalt output by 144%?
Answer: during the first three quarters of 2023

Problem: Which company is the world's biggest cobalt producer?
Answer: Glencore

Problem: Which group is on track to become the world's biggest cobalt producer?
Answer: CMOC

## Instruction-augmented Text 2
Chinese-owned companies are aggressively expanding cobalt mining in Congo and Indonesia even while prices crash, as they bid to raise market share of the metal used in batteries for the country's electric vehicle (EV) industry. Curious minds, it's your turn! Answer these questions:

Q: What may be the reason for this expansion? ---- Available choices:
[+] They want to take over the EV industry.
[+] They can make more money that way.
[+] They own most of the cobalt mines.
[+] They need the metal for other uses.

A: They can make more money that way.

CMOC is due to lift its market share of the global mined cobalt market from 11% in 2022 to nearly 30% by 2025, said Jorge Uzcategui, an analyst at consultancy Benchmark Mineral Intelligence. Curious minds, it's your turn! Answer these questions:

Q: What may happen if CMOC does not meet it's goals? ---- Available choices:
[+] They will be put out of the company.
[+] They will be seen as incompetent.
[+] They will lose funding.
[+] They will be seen as unambitious.

A: They will be seen as incompetent.
```

### Synthetic Instructions with GPT-4o

*Refer to: https://github.com/Azure/synthetic-qa-generation.git*

---

## Part V: Fine-Tuning Methods Comparison

When we fine-tune a model, it usually refers to Supervised Fine Tuning (SFT). SFT can be divided into Parameter-Efficient Fine-Tuning (PEFT) and Full Fine Tuning. In PEFT implementations, methods like LoRA, QLoRA, and GA-LoRA are quite popular.

### Loading Models for Full Fine-Tuning

We use the `AutoModelForCausalLM.from_pretrained` class, which retrieves the parameters of the pre-trained model:

```python
model = AutoModelForCausalLM.from_pretrained(
    model_name, attn_implementation=attn_implementation, device_map={"": 0}
)
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':True})
```

For the complete Full fine tuning code, refer to:
*https://github.com/davidsajare/david-share/tree/master/Deep-Learning/SmolLM-Full-Fine-Tuning*

### Differences in Loading Models

1. **Full Fine-Tuning**
   - Directly load the complete model for training.
   - Use `AutoModelForCausalLM.from_pretrained` to load the model.
2. **LoRA**
   - Load the model and then use LoRA configuration for parameter-efficient fine-tuning.
   - Use `LoraConfig` from the `peft` library to configure LoRA parameters.
   - Target modules are usually specific projection layers, such as `k_proj`, `q_proj`, etc.
3. **QLoRA**
   - Based on LoRA, it combines quantization techniques (e.g., 4-bit quantization) to reduce memory usage.
   - Use `BitsAndBytesConfig` for quantization configuration.
   - Call `prepare_model_for_kbit_training` to prepare the model.

### Differences in Training Parameters

1. **Full Fine-Tuning**
   - Train all model parameters.
   - Typically requires more memory and computational resources.
   - Use standard optimizers like `adamw_torch`.

2. **LoRA**
   - Only train the low-rank matrices inserted by LoRA, keeping other parameters unchanged.
   - Faster training speed and less memory usage.
   - Use optimizers like `paged_adamw_8bit`.

3. **QLoRA**
   - Combine LoRA and quantization techniques to further reduce memory usage.
   - Suitable for fine-tuning large models in resource-constrained environments.
   - Also use the `paged_adamw_8bit` optimizer.

It should be noted that when performing LoRA or QLoRA fine-tuning, we can specify the modules to be trained, such as:

```python
model = FastLanguageModel.get_peft_model(
    model,
    r = 128,
    target_modules = ["q_proj", "k_proj", "v_proj", "o_proj",
                      "gate_proj", "up_proj", "down_proj",
                      "embed_tokens", "lm_head",], # Add for continual pretraining
    lora_alpha = 32,
    lora_dropout = 0, # Supports any, but = 0 is optimized
    bias = "none",    # Supports any, but = "none" is optimized
    use_gradient_checkpointing = "unsloth", # True or "unsloth" for very long context
    random_state = 3407,
    use_rslora = True,
)
```

For detailed information on continuous pre-training with LoRA, refer to [Part III](#part-iii-the-nature-and-code-implementation-of-continuous-pre-training-cpt) above.

---

## Part VI: Distributed Implementation of Training

There is no doubt that pre-training large language models requires multi-node and multi-GPU setups. This necessitates distributed training. Currently, the underlying distributed pre-training can be implemented by calling NCCL. Higher-level tools such as Megatron, DeepSpeed, and HF's accelerate library (which currently supports FSDP) can be used. These tools effectively implement DP/PP/TP.

### Tool Comparison

| Tool Name              | Features                                                     | Use Cases                                                    | Advantages                                                   | Disadvantages                                                | Distinctions                                                 | Underlying Implementation of Distributed Training and Fine-Tuning | Ability to Perform Inference                                 |
| ---------------------- | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| **Megatron-DeepSpeed** | - Integrates NVIDIA's Megatron-LM and Microsoft's DeepSpeed - Supports training of ultra-large-scale models (tens of billions to trillions of parameters) - Provides advanced model parallelism and pipeline parallelism techniques | - Organizations or researchers needing to train ultra-large-scale models - Conducting distributed training on multiple GPUs or large computing clusters | - Extremely high training efficiency, fully utilizing hardware resources - Supports multiple parallel strategies, optimizing memory and computation resource usage | - Complex configuration and usage; requires deep understanding of distributed training and model parallelism - High hardware resource requirements; not suitable for resource-constrained environments | - More focused on high-performance training of ultra-large-scale models compared to other tools - Combines Megatron-LM's model parallelism and DeepSpeed's optimization techniques | - Based on PyTorch - Utilizes Megatron-LM's tensor parallelism - DeepSpeed's ZeRO optimizer for memory and computation optimization | Mainly focused on training; inference support is limited and requires users to implement it themselves |
| **Axolotl**            | - Flexible fine-tuning framework supporting multiple fine-tuning techniques - Provides a simple configuration method, simplifying data preparation and model setup | - Users wishing to quickly set up and run fine-tuning experiments - Need flexible configuration of the fine-tuning process without writing a lot of code | - High ease of use; simplifies operations through configuration files and command-line interface - Supports multiple models and fine-tuning methods; compatible with mainstream deep learning libraries | - Community support may be limited; resources for problem-solving may be scarce - Limited support for distributed training; not suitable for ultra-large-scale training | - Provides high-level encapsulation, between fully manual and highly automated - Emphasizes flexibility and ease of use in fine-tuning | - Based on Hugging Face's Transformers and PEFT library - Supports partial distributed training, mainly targeting single-machine multi-GPU environments | Supports inference; can use fine-tuned models for prediction |
| **DeepSpeed**          | - Deep learning optimization library launched by Microsoft - Provides ZeRO optimizer, significantly reducing memory footprint for large model training - Supports efficient distributed training and optimization techniques | - Researchers and engineers training large models in multi-GPU or multi-node environments - Need to optimize training efficiency and resource utilization | - Substantially reduces memory usage; supports training larger models - Provides advanced parallel and optimization strategies to improve training performance | - Complex configuration and usage; steep learning curve - Not user-friendly for novices and resource-limited users | - Focuses on optimization of distributed training rather than specific fine-tuning techniques - Deep integration with PyTorch; provides low-level performance optimization | - Based on PyTorch - Uses ZeRO optimizer and parallel strategies - Supports pipeline parallelism, tensor parallelism, etc. | Mainly focuses on training; inference support requires additional configuration and implementation |
| **Accelerate**         | - Hardware abstraction library launched by Hugging Face - Simplifies training and deployment code across different hardware configurations | - Developers needing to run the same code on various hardware environments - Wish to simplify the writing and management of distributed training code | - Masks the complexity of hardware and distributed training - Good compatibility with upper-level libraries like Transformers | - Needs to be combined with other libraries to implement specific fine-tuning techniques (e.g., LoRA) - Limited capability for complex optimization and performance tuning | - Focuses on abstraction of hardware and distributed training rather than fine-tuning methods themselves - Provides a simplified training loop interface | - Based on PyTorch's distributed functionality - Encapsulates distributed training interfaces - Needs to be used in conjunction with PEFT, Transformers, etc. | Supports inference; can be deployed and used for prediction on different devices |
| **Unsloth**            | - Designed specifically for efficient fine-tuning of large language models - Supports 4-bit quantization, significantly reducing memory and computation requirements - Integrates LoRA and other parameter-efficient fine-tuning techniques | - Fine-tuning large models in resource-constrained environments (e.g., single GPU, Colab) - Users wishing to perform fine-tuning quickly and simply without focusing on underlying details | - High memory and computational efficiency; suitable for small hardware setups - Provides high-level encapsulation, lowering the usage threshold | - Lower flexibility; may not meet special customization needs - Limited support for distributed training; unable to handle ultra-large-scale models | - Focuses on efficient fine-tuning in resource-constrained environments; provides specific optimizations like quantization - High level of encapsulation; simple to use | - Based on PyTorch and Transformers - Uses 4-bit quantization and LoRA for efficient fine-tuning - Limited distributed training support; mainly used in single GPU environments | Supports inference; can perform efficient prediction on a single GPU |

**Tool Summary:**

- **Megatron-DeepSpeed**: Suitable for organizations training ultra-large-scale models on large clusters but requires rich distributed training experience and hardware resources.
- **Axolotl**: Provides convenience for users wishing to fine-tune quickly and flexibly; suitable for small to medium-scale models and resource environments.
- **DeepSpeed**: Focuses on optimizing distributed training and large model training; requires a certain level of technical depth; suitable for users pursuing performance.
- **Accelerate**: Simplifies the writing of training code across hardware; suitable for developers needing to run models in different environments.
- **Unsloth**: Provides an efficient fine-tuning solution in resource-constrained environments; suitable for individual researchers or small teams.

### Megatron-DeepSpeed

For detailed information on pre-training using Megatron combined with DeepSpeed, refer to:
*https://github.com/davidsajare/david-share/tree/master/Deep-Learning/Megatron%2BDeepspeed-Pretrain-GPT2*

### DeepSpeed

For an example of SFT implementation using DeepSpeed, refer to:
*https://github.com/davidsajare/david-share/tree/master/Multimodal-Models/DeepSpeed-FT-Stable-Diffusion*

### Axolotl

Currently, some open-source fine-tuning tools like Axolotl can also directly interface with DeepSpeed. For an example, refer to:
*https://github.com/davidsajare/david-share/tree/master/Deep-Learning/Fine-tuning-with-Axolotl*

### Accelerate

When using FSDP with `accelerate`, other parallel strategies can be combined to achieve more efficient training.

1. **Data Parallelism (DP)**
   - FSDP itself is a data parallel strategy, achieved by sharding model parameters.

2. **Pipeline Parallelism (PP)**
   - The model can be divided into multiple stages, with each stage running on different devices. This requires manual partitioning of the model and managing the data flow.

3. **Tensor Parallelism (TP)**
   - The computation of a single layer is distributed across multiple devices. This requires modifications to the model's computation graph.

Combining these strategies usually requires significant customization and adjustments to the model and training scripts. `accelerate` provides some tools to simplify these processes, but specific implementations may require combining other PyTorch libraries (such as `torch.distributed`) and custom code.

For an example of FSDP with `accelerate`, refer to:
*https://github.com/xinyuwei-david/david-share/tree/master/Deep-Learning/Llama-3.1-Fine-Tuning-Guide*
