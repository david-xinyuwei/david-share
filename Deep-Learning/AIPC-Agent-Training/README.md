# AI Agent Training Flywheel

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

> **"DevOps for AI"** — A complete, reproducible training pipeline demonstrating how to incrementally improve domain-specific AI agents through **SFT → GRPO → DPO** stages.


## Running on Azure

All experiments in this project were conducted on an **Azure GPU VM**.

| Item | Details |
|---|---|
| **Azure VM** | [Standard_NC24ads_A100_v4](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series) |
| **GPU** | NVIDIA A100 80GB PCIe |


## 🎯 Overview

This repository implements an **AI Agent Flywheel** training methodology, where each model version builds upon the previous one through targeted training strategies. Starting from `meta-llama/Llama-3.2-3B-Instruct`, we incrementally train a specialized **AI PC Expert** agent through 5 stages.

**Key Results:**
| Version | Training Method | Focus | GPT-5.2 Score |
|---------|-----------------|-------|:-------------:|
| V1.0 | - | Base Model | 4.0/10 |
| V1.1 | SFT (850 samples) | Domain Knowledge | - |
| V1.1+ | GRPO (Hybrid Reward) | Quality via RL | - |
| V1.2 | DPO (Style) | Concise Output | - |
| V1.3 | DPO (Feedback) | Practical Guidance | - |
| V1.4 | DPO (Code) | Code Generation | **5.0/10 (+25%)** |

> **Key Finding**: Pure GPT-as-Judge reward fails on small models (all-negative rewards → model "learns to be worse"). A **hybrid reward** (rule-based baseline + GPT quality adjustment) is essential for GRPO to work on 3B models. See [Experiment Report](EXPERIMENT-REPORT.md) for details.

---

## 🧠 Technical Architecture

### Training Flywheel Diagram

```mermaid
graph TB
    subgraph "Stage 1: Knowledge Injection"
        V0[V1.0: Llama-3.2-3B-Instruct<br/>Pre-trained Base]
        SFT[SFT Training<br/>896 domain QA pairs]
        V1[V1.1: SFT Model<br/>Domain Knowledge]
        V0 --> SFT --> V1
    end
    
    subgraph "Stage 2: Reinforcement"
        GRPO[GRPO Training<br/>4 candidates/prompt<br/>Reward Function]
        V1_GRPO[V1.1: GRPO Model<br/>Quality Improved]
        V1 --> GRPO --> V1_GRPO
    end
    
    subgraph "Stage 3: Style Optimization"
        DPO1[DPO Training<br/>50 style pairs<br/>Concise vs Verbose]
        V2[V1.2: Style Model<br/>Concise Output]
        V1_GRPO --> DPO1 --> V2
    end
    
    subgraph "Stage 4: IT Feedback"
        DPO2[DPO Training<br/>10 feedback pairs<br/>Practical vs Theoretical]
        V3[V1.3: IT Pro Model<br/>Step-by-step]
        V2 --> DPO2 --> V3
    end
    
    subgraph "Stage 5: Code Specialist"
        DPO3[DPO Training<br/>10 code pairs<br/>Valid vs Invalid AST]
        V4[V1.4: Code Model<br/>Python Expert]
        V3 --> DPO3 --> V4
    end
    
    style V0 fill:#e1f5fe
    style V4 fill:#c8e6c9
```

### Core Methodology

| Method | Description | When to Use |
|--------|-------------|-------------|
| **SFT** (Supervised Fine-Tuning) | Learn from labeled (prompt, completion) pairs | Initial domain knowledge injection |
| **GRPO** (Group Relative Policy Optimization) | Generate N candidates, rank by reward function, update policy | When you have quality metrics but no preference data |
| **DPO** (Direct Preference Optimization) | Learn from (prompt, chosen, rejected) triples | When you have preference pairs |

### GRPO Reward Function

The GRPO stage uses a custom reward function with 4 dimensions:

```python
def reward_function(completions, **kwargs):
    """
    AI PC Expert Reward Function (V1.1 GRPO Training)
    
    Dimensions:
    1. Keywords (+0.3): Contains AI PC terminology
    2. Length (+0.2): Optimal 100-500 characters
    3. Structure (+0.2): Uses numbered lists or bullet points
    4. No Hallucination (+0.3): Avoids server/datacenter terms
    """
    keywords = ['NPU', 'Intel Core Ultra', 'Snapdragon X', 'AI PC', 
                'AIPC', 'Copilot', 'DirectML', 'ONNX', 'OpenVINO']
    
    hallucination_words = ['服务器', 'GPU集群', '云端训练', 
                           'A100', 'H100', '数据中心']
    
    rewards = []
    for completion in completions:
        score = 0.0
        
        # Keyword coverage
        keyword_count = sum(1 for kw in keywords if kw.lower() in completion.lower())
        score += min(0.3, keyword_count * 0.05)
        
        # Length penalty
        length = len(completion)
        if 100 <= length <= 500:
            score += 0.2
        elif 50 <= length < 100 or 500 < length <= 800:
            score += 0.1
        
        # Structure bonus
        if any(marker in completion for marker in ['1.', '2.', '•', '-', '首先', '其次']):
            score += 0.2
        
        # Hallucination penalty
        if not any(hw in completion for hw in hallucination_words):
            score += 0.3
        
        rewards.append(score)
    return rewards
```

---

## 🖥️ Environment

| Component | Specification |
|-----------|---------------|
| **GPU** | NVIDIA A100 80GB PCIe |
| **PyTorch** | 2.8.0+ |
| **Transformers** | 4.56.1+ |
| **TRL** | 0.26.1 |
| **Base Model** | `meta-llama/Llama-3.2-3B-Instruct` (3.2B params) |

### Model Architecture (Phi-3-mini-4k-instruct)

```json
{
  "architectures": ["LlamaForCausalLM"],
  "hidden_size": 3072,
  "intermediate_size": 8192,
  "num_attention_heads": 24,
  "num_hidden_layers": 28,
  "max_position_embeddings": 131072,
  "vocab_size": 128256
}
```
> **Note**: This pipeline is model-agnostic. To use a different base model (e.g., LLaMA 3.3 8B), simply change `--model_name_or_path` in Step 1.
---

## 📁 Repository Structure

```
├── Training Scripts (Execution Order)
│   ├── train_sft_aipc.py          # Step 1: V1.0 → V1.1 SFT
│   ├── train_grpo_aipc.py         # Step 2: V1.1 GRPO (rule-based reward)
│   ├── l5_hybrid_pipeline.py      # Step 2+: Full pipeline with hybrid reward (recommended)
│   ├── train_dpo_style.py         # Step 3: V1.1 → V1.2 Style DPO
│   ├── train_dpo_v1.3.py          # Step 4: V1.2 → V1.3 Feedback DPO
│   └── train_dpo_v1.4.py          # Step 5: V1.3 → V1.4 Code DPO
│
├── Data Generation Scripts
│   ├── download_and_prepare_data.py  # Download HF datasets + format conversion
│   ├── generate_aipc_new_data.py     # Generate SFT data via Azure OpenAI
│   ├── generate_style_dpo_data.py    # Generate style preference pairs
│   ├── generate_feedback_v1.3.py     # Simulate customer feedback
│   └── generate_feedback_v1.4.py     # Generate code preference with AST validation
│
├── Training Data (data/)
│   ├── aipc_sft_train.jsonl         # 850 SFT samples (bitext + IT helpdesk)
│   ├── aipc_sft_val.jsonl           # 50 validation samples
│   ├── aipc_style_dpo.jsonl         # 33 style preference pairs
│   ├── aipc_feedback_v1.3.jsonl     # 33 feedback preference pairs
│   └── aipc_code_feedback_v1.4.jsonl # 34 code preference pairs
│
├── Experiment Logs (logs/)
│   ├── sft_train.log               # SFT training log
│   ├── grpo_train.log              # GRPO (rule-based) log
│   ├── l5_pipeline.log             # GRPO (pure GPT judge) log
│   ├── l5_hybrid.log               # GRPO (hybrid reward) log ← best
│   ├── full_pipeline.log           # Full pipeline (rule-based GRPO + DPO) log
│   ├── dpo_style.log               # DPO V1.2 log
│   ├── dpo_v1.3.log                # DPO V1.3 log
│   ├── dpo_v1.4.log                # DPO V1.4 log
│   └── inference_compare.log       # Base vs V1.4 comparison
│
├── Inference & Evaluation
│   ├── inference_aipc_sft.py       # Basic inference
│   ├── inference_compare.py        # Multi-version comparison via vLLM
│   ├── compare_v1.2_v1.3.py        # A/B test: V1.2 vs V1.3
│   └── compare_v1.3_v1.4.py        # A/B test: V1.3 vs V1.4
│
├── EXPERIMENT-REPORT.md            # Detailed 3-round experiment analysis
└── Utilities
    └── convert_checkpoint.py       # Checkpoint format conversion
```

---

## 🚀 Quick Start

### Prerequisites

```bash
pip install -r requirements.txt
# Or manually:
pip install torch>=2.0.0 transformers>=4.56.1 "trl[all]>=0.26.0" datasets accelerate
pip install openai  # For data generation only
```

### Step 1: Supervised Fine-Tuning (V1.0 → V1.1)

```bash
# Generate training data (requires Azure OpenAI API key)
export AZURE_OPENAI_API_KEY="<your-api-key>"
export AZURE_OPENAI_ENDPOINT="<your-endpoint>"
python generate_aipc_new_data.py --num 500 --output data/aipc_sft_train.jsonl

# Run SFT training
python train_sft_aipc.py \
    --model_name_or_path meta-llama/Llama-3.2-3B-Instruct \
    --train_file data/aipc_sft_train.jsonl \
    --val_file data/aipc_sft_val.jsonl \
    --output_dir checkpoints/aipc_sft_v1
```

**Training Data Format (SFT):**
```json
{"prompt": "在 Windows Studio Effects 中启用背景虚化后视频会议出现掉帧...", "completion": "针对 Windows Studio Effects 视频掉帧问题，建议按以下步骤排查..."}
```

**Expected Output:**
```
🚀 Starting SFT Training...
[Epoch 1/3] Loss: 1.234 | Eval Loss: 1.156
[Epoch 2/3] Loss: 0.876 | Eval Loss: 0.823
[Epoch 3/3] Loss: 0.654 | Eval Loss: 0.612
✅ Training complete. Model saved to checkpoints/aipc_sft_v1
```

### Step 2: GRPO Reinforcement (V1.1)

```bash
python train_grpo_aipc.py
# Input:  checkpoints/aipc_sft_v1
# Output: checkpoints/aipc_grpo_v1.1
```

**GRPO Configuration:**
| Parameter | Value | Explanation |
|-----------|-------|-------------|
| `num_generations` | 4 | Candidates per prompt |
| `temperature` | 0.7 | Sampling diversity |
| `learning_rate` | 1e-6 | Conservative for RL |
| `per_device_batch_size` | 4 | A100 80GB optimized (must be divisible by num_generations) |
| `gradient_accumulation` | 4 | Effective batch = 16 |

### Step 3: DPO Style Optimization (V1.1 → V1.2)

```bash
# Generate style preference pairs
python generate_style_dpo_data.py
# Creates: data/aipc_style_dpo.jsonl (50 pairs)

# Train DPO
python train_dpo_style.py
# Input:  checkpoints/aipc_grpo_v1.1
# Output: checkpoints/aipc_dpo_v1.2
```

**DPO Data Format:**
```json
{
  "prompt": "什么是 AI PC？",
  "chosen": [
    {"role": "user", "content": "什么是 AI PC？"},
    {"role": "assistant", "content": "AI PC 是集成了 NPU 的个人电脑，支持本地 AI 推理..."}
  ],
  "rejected": [
    {"role": "user", "content": "什么是 AI PC？"},
    {"role": "assistant", "content": "AI PC（人工智能 PC）是指具备高性能计算... [300+ 字冗长回答]"}
  ]
}
```

### Step 4: DPO IT Feedback (V1.2 → V1.3)

```bash
# Simulate customer feedback
python generate_feedback_v1.3.py
# Creates: data/aipc_feedback_v1.3.jsonl (10 pairs)

# Train DPO
python train_dpo_v1.3.py
# Input:  checkpoints/aipc_dpo_v1.2
# Output: checkpoints/aipc_dpo_v1.3
```

**Customer Preference Signals:**
- ✅ Contains numbered steps: `1.`, `2.`, `3.`
- ✅ Includes specific numbers: `32GB`, `INT8`, `pip install`
- ✅ Practical instructions over theory
- ❌ Rejects overly long responses (>600 chars)

### Step 5: DPO Code Specialist (V1.3 → V1.4)

```bash
# Generate code preference data with AST validation
python generate_feedback_v1.4.py
# Creates: data/aipc_code_feedback_v1.4.jsonl (10 pairs)

# Train DPO
python train_dpo_v1.4.py
# Input:  checkpoints/aipc_dpo_v1.3
# Output: checkpoints/aipc_dpo_v1.4
```

**AST Validation Logic:**
```python
import ast
import re

def has_valid_python(text):
    """Check if text contains syntactically valid Python code blocks"""
    code_blocks = re.findall(r'```python(.*?)```', text, re.DOTALL)
    if not code_blocks:
        return False, 0
    
    valid_blocks = 0
    for block in code_blocks:
        try:
            ast.parse(block)
            valid_blocks += 1
        except SyntaxError:
            pass
    return valid_blocks > 0, valid_blocks
```

---

## 📊 Training Data Summary

| Stage | Dataset | Size | Source | Format |
|-------|---------|:----:|--------|--------|
| V1.1 SFT | `aipc_sft_train.jsonl` | 850 | HuggingFace (bitext + Console-AI) | `{prompt, completion}` |
| V1.1 SFT Val | `aipc_sft_val.jsonl` | 50 | Same | `{prompt, completion}` |
| V1.2 DPO | `aipc_style_dpo.jsonl` | 33 | Auto-generated from bitext | `{prompt, chosen, rejected}` |
| V1.3 DPO | `aipc_feedback_v1.3.jsonl` | 33 | Auto-generated from bitext | `{prompt, chosen, rejected}` |
| V1.4 DPO | `aipc_code_feedback_v1.4.jsonl` | 34 | Auto-generated from bitext | `{prompt, chosen, rejected}` |

**Data Sources:**
- SFT: [bitext/Bitext-customer-support-llm-chatbot-training-dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) (26.9K samples, 400 used) + [Console-AI/IT-helpdesk-synthetic-tickets](https://huggingface.co/datasets/Console-AI/IT-helpdesk-synthetic-tickets) (500 IT tickets)
- DPO: Auto-generated preference pairs from bitext (shorter=chosen, verbose=rejected)

---

## 📈 Experiment Results

### Three Rounds of GRPO Reward Function Iteration

We iterated through 3 reward function designs to find what works for small (3B) models:

| Round | Reward Design | Reward Mean | GPT-5.2 Score | Result |
|:-----:|---------------|:-----------:|:-------------:|--------|
| 1 | Rule-based only | +0.50 | - | GRPO loss=0 (reward saturated, no learning signal) |
| 2 | GPT-5.2 only | **-0.50** | 2.8/10 (-12.5%) | All-negative rewards → model degraded |
| 3 | **Hybrid (Rule + GPT)** | **+0.22** | **5.0/10 (+25%)** | ✅ Positive baseline + quality adjustment |

### Why Hybrid Reward Works

```
Pure GPT Judge (Round 2):           Hybrid Reward (Round 3):
┌─────────────────────┐              ┌─────────────────────┐
│ GPT scores 3B model │              │ Rule-based: 0~0.5   │
│ → Always 2-3/10     │              │ (keywords, structure,│
│ → Normalized: -0.5  │              │  length, no refusal) │
│ → ALL negative!     │              │        +             │
│ → Model learns      │              │ GPT adjustment:      │
│   "everything bad"  │              │ -0.3 ~ +0.5          │
│ → Degrades          │              │ (quality scoring)    │
└─────────────────────┘              │        =             │
                                     │ Total: -0.3 ~ +1.0  │
                                     │ → Positive baseline  │
                                     │ → GPT differentiates │
                                     │ → GRPO can learn!    │
                                     └─────────────────────┘
```

**Key Insight**: For small models (3B), the reward function must provide a **positive baseline** so GRPO receives directional signal. Pure LLM-as-Judge with absolute scoring creates an all-negative reward landscape where the model cannot find improvement directions.

### SFT Training Curve

```
Epoch 1: Loss 2.22 → 0.09 (rapid knowledge injection)
Epoch 2: Loss 0.07 → 0.05 (convergence)
Epoch 3: Loss 0.06 → 0.05 (stable)
```

### GRPO Reward Trend (Hybrid, 2 epochs, 100 steps)

```
Step 5:   reward=0.230  std=0.097
Step 25:  reward=0.239  std=0.116
Step 50:  reward=0.219  std=0.107  (epoch 1 complete)
Step 65:  reward=0.254  std=0.114  ← peak
Step 100: reward=0.266  std=0.102  ← new high at end
```

### Final Evaluation (GPT-5.2 as Judge, 8 questions)

| Question | Base | V1.4 |
|----------|:----:|:----:|
| AI PC vs regular laptop | 3 | **6** |
| Deploy 7B model locally | 4 | 1 |
| VPN troubleshooting | 7 | 6 |
| NPU vs GPU benefits | 4 | **5** |
| Check NPU utilization | 2 | 2 |
| Windows update install | 4 | **6** |
| Reset AD account | 4 | **7** |
| CPU diagnosis | 4 | **7** |
| **Average** | **4.0** | **5.0 (+25%)** |

---

## 🔍 Inference & Comparison

### Basic Inference

```bash
python inference_aipc_sft.py \
    --model checkpoints/aipc_dpo_v1.4 \
    --prompt "如何在 AI PC 上部署 Llama 3 8B 模型？"
```

### Version Comparison

```bash
# Compare V1.2 vs V1.3
python compare_v1.2_v1.3.py

# Compare V1.3 vs V1.4
python compare_v1.3_v1.4.py
```

**Sample Comparison Output (Actual):**

```
============================================================
 V1.1 GRPO Final Responses
============================================================

Q: 如何选购一台适合开发 AI 应用的 AI PC？
A: 选购 AI PC 时，核心是要把"AI 算力与续航"放在最高位，而"整机性能"与"电池生命"则下沉。
建议按以下流程：

1) 明确目标与应用场景
- 目标：是轻薄、强劲 AI 推理（如 NPU/GPU/CPU 协同）、还能维持"一台电池长时间"的电池供电能力？
- 场景：游戏/视频/语音/端侧生态（如摄像头推理、语音助手、企业应用）。

2) 选型要点
- 主要选择：搭载 NPU（如 Intel Core Ultra 笔记本、Snapdragon X Elite）

Q: 在笔记本上运行 7B 模型需要多少内存？
A: 7B 模型的推理对内存的需求取决于推理算子优化、量化、输入形状...
以优化后的 INT8/INT4 算子执行为例，可预计在 10~16 GB 内存下推理启动。

============================================================
 V1.4 Code Specialist Responses
============================================================

Q: 如何选购一台适合开发 AI 应用的 AI PC？
A: 选购一台适合开发 AI 应用的 AI PC 时，需要关注以下几个核心要素：
显卡、内存、存储、处理器、电池/续航、热管理与系统支持。

1) 显卡：
- 选择 NPU/AI 加速卡（如 Snapdragon X Elite、Intel Core Ultra 笔记本/客户端）
- 评估带宽与功耗：确保 GPU/NPU 能够高效运行常用模型

Q: 在笔记本上运行 7B 模型需要多少内存？
A: 笔记本在"7B 模型"上的要求依赖以下几点：推理方式、内存压力、精度。

1) 精度与推理方式
- FP16/BF16：通常需要 16GB-24GB
- INT8/INT4（量化）：可能降低到 8GB-16GB，但需要对模型做校准与评估
具体配置：pip install onnxruntime-directml 测试 NPU 是否可用。
```

---

## ⚠️ Known Issues & Solutions

### Issue 1: GRPO OOM on Small GPUs

**Symptom:** `OutOfMemoryError` during GRPO training with `num_generations=4`

**Solution:**
```python
# Reduce generations and batch size
GRPO_CONFIG = {
    "num_generations": 2,  # Reduced from 4
    "per_device_train_batch_size": 1,  # Reduced from 2
    "gradient_accumulation_steps": 16,  # Increased to maintain effective batch
}
```

### Issue 2: DPO Loss Not Decreasing

**Symptom:** DPO loss stays flat or increases

**Root Cause:** Learning rate too high for incremental training

**Solution:**
```python
# Use very small LR for incremental DPO
training_args = DPOConfig(
    learning_rate=1e-7,  # Very conservative
    beta=0.1,  # Standard DPO beta
    num_train_epochs=5,  # More epochs at lower LR
)
```

### Issue 3: Generated Code Has Syntax Errors

**Symptom:** V1.4 generates code that fails `ast.parse()`

**Root Cause:** Insufficient code preference data

**Solution:** Increase `generate_feedback_v1.4.py` sample size and ensure clear chosen/rejected distinction.

---

## 💡 Design Decisions

### Why Incremental DPO Instead of One Big DPO?

| Approach | Pros | Cons |
|----------|------|------|
| **One Big DPO** | Simpler pipeline | Catastrophic forgetting, hard to debug |
| **Incremental DPO** | Targeted improvements, easier rollback | More stages to manage |

We chose incremental DPO because:
1. Each stage has **clear success criteria** (style → feedback → code)
2. **Easier debugging**: if V1.4 code quality drops, check V1.3→V1.4 stage only
3. **Rollback friendly**: can deploy V1.3 if V1.4 has issues

### Why GRPO Before DPO?

GRPO establishes a **quality baseline** before preference learning:
- GRPO teaches "what makes a good answer" (via reward function)
- DPO then teaches "which style/format is preferred"
- Without GRPO, DPO would try to learn content quality AND style simultaneously

### Why Hybrid Reward for GRPO?

Through 3 rounds of experimentation, we discovered:
1. **Rule-based only** → Reward saturates at ~0.5, GRPO gets zero gradients
2. **GPT-only judge** → Scores small models too harshly (2-3/10), all rewards negative, model degrades
3. **Hybrid** → Rule-based gives positive baseline (0~0.5), GPT adjusts for quality (-0.3~+0.5), GRPO has directional signal

This finding is critical for anyone applying GRPO to small (<8B) models.

---

## 📚 References

- **Base Model**: [meta-llama/Llama-3.2-3B-Instruct](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct)
- **TRL Library**: [Transformer Reinforcement Learning](https://github.com/huggingface/trl)
- **GRPO Paper**: [DeepSeekMath: Pushing the Limits of Mathematical Reasoning](https://arxiv.org/abs/2402.03300)
- **DPO Paper**: [Direct Preference Optimization](https://arxiv.org/abs/2305.18290)

---

*Author: Xinyu Wei (Microsoft AI Lead Senior System Engineer) | Verified: 2026-01-02*

## Earlier material merged into this folder

Until 7 December 2026 these folders were separate projects. Each keeps its own README and files; dates, versions and results are those of the original work.

- [Agent-Lighting/](Agent-Lighting/): Agent Lightning: end-to-end training of reasoning agents
