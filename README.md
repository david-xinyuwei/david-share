# AI Agents & Deep Learning: Code, Benchmarks and Explainers

<div align="center">

[![GitHub stars](https://img.shields.io/github/stars/david-xinyuwei/david-share?style=for-the-badge)](https://github.com/david-xinyuwei/david-share/stargazers)
[![GitHub issues](https://img.shields.io/github/issues/david-xinyuwei/david-share?style=for-the-badge)](https://github.com/david-xinyuwei/david-share/issues)
[![License](https://img.shields.io/github/license/david-xinyuwei/david-share?style=for-the-badge)](LICENSE)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Xinyu%20Wei-0A66C2?style=for-the-badge)](https://www.linkedin.com/in/xinyu-wei-947a0b105/)
[![WeChat Channels (视频号): 大魏聊科技](https://img.shields.io/badge/WeChat%20%E8%A7%86%E9%A2%91%E5%8F%B7-%E5%A4%A7%E9%AD%8F%E8%81%8A%E7%A7%91%E6%8A%80-07C160?style=for-the-badge&logo=wechat&logoColor=white)](#video-explainers-in-chinese-视频号)

**Hands-on projects on building AI agents and on training, serving and measuring the models behind them, mostly on Azure**

</div>

---

## 🌟 Overview

This repository collects the hands-on work of **[Xinyu Wei (魏新宇)](https://www.linkedin.com/in/xinyu-wei-947a0b105/)**, AI Global Black Belt at Microsoft, in two connected areas:

- **AI agents**: building, hosting and operating agents on Microsoft Foundry and Azure, the model APIs and gateways they call, voice agents, retrieval and MCP.
- **Deep learning**: fine-tuning and reinforcement learning, inference optimization, precision and quantization, GPU selection on NVIDIA and AMD hardware, multimodal models, and one-topic algorithm explainers.

Each folder is a self-contained project with its own README. Many recent projects also include the scripts, raw results and CI checks that produced their numbers.

**Follow the work**: [LinkedIn](https://www.linkedin.com/in/xinyu-wei-947a0b105/) for short English posts on new results from this repository; WeChat Channels (视频号) [大魏聊科技](#video-explainers-in-chinese-视频号) for Chinese video explainers on related topics.

## Video Explainers in Chinese (视频号)

I also explain these topics in Chinese videos, with animation and narration, on my WeChat Channels (视频号) account **大魏聊科技**.

The player below shows the first 2 minutes 54 seconds of the episode *From CUDA Graph to torch.compile* (从 CUDA Graph 到 torch.compile). The full episode (43 minutes, December 2026) follows one line of model code, `y = x × w + 2`, on an H100: the CPU launching each kernel, then CUDA Graph, then torch.compile, and finally a kernel written in CuTe DSL.

https://github.com/user-attachments/assets/bdfc0259-f5bb-45eb-9892-0134b5395bbe

<p align="center">
<a href="https://weixin.qq.com/sph/A8XSI0JtX"><img src="./IMAGES/wechat-channels-cuda-graph-episode-qr.png" width="240" alt="WeChat Channels card of 大魏聊科技 with the QR code of the episode From CUDA Graph to torch.compile and the line 扫一扫，观看视频 (scan to watch)"></a>
</p>

If you want to watch my video explainers in Chinese, follow 大魏聊科技 on WeChat Channels: scan the QR code with WeChat to watch the full episode, or search 大魏聊科技 in WeChat. The videos are in Chinese.

想看我讲解的中文视频，可以关注我的视频号「大魏聊科技」：用微信扫码看这一集的完整版，或在微信里搜索「大魏聊科技」。

## 📚 Browse by Area

| Area | What you will find |
|---|---|
| 🤖 [AI Agents](./Agents/) | Building, hosting and operating agents on Microsoft Foundry; agent applications; voice agents; model, API and gateway benchmarks on Azure; retrieval and evaluation |
| 🧠 [Deep Learning](./Deep-Learning/) | Fine-tuning, RL and alignment; inference optimization (vLLM, SGLang, speculative decoding, KV cache); precision and quantization (FP8, FP4); GPU selection and benchmarks on NVIDIA and AMD; distributed training |
| 🔬 [DL Algorithm Insights](./DL-Algorithm-Insights/) | One algorithm or systems topic per folder, explained in depth with experiments |
| 🎨 [Multimodal Models](./Multimodal-Models/) | Image generation benchmarks (MAI-Image, GPT-Image), speech and voice, vision-language models, medical imaging |
| 📘 [Edge-Side AI book code](./Code-of-Book-Edge-AI/) | Companion code for *Edge-Side AI: Training, Optimizing and Deploying Small Models* (2026) |
| 📗 [LLM book code](./Code-of-Book/) | Companion code for *Principles, Training, and Applications of Large Language Models* (2024) |

Each area page groups its projects by topic. Projects whose models or APIs have since been superseded stay in place under **Archive** on their area page, so existing links keep working.

---

## 🛠️ Technology Stack

<div align="center">

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)
![Transformers](https://img.shields.io/badge/🤗_Transformers-FFD21E?style=for-the-badge)
![CUDA](https://img.shields.io/badge/CUDA-76B900?style=for-the-badge&logo=nvidia&logoColor=white)
![ROCm](https://img.shields.io/badge/ROCm-ED1C24?style=for-the-badge&logo=amd&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Azure](https://img.shields.io/badge/Microsoft_Azure-0089D0?style=for-the-badge&logo=microsoft-azure&logoColor=white)

**Agents & platforms**: Microsoft Foundry • Azure OpenAI • Microsoft Agent Framework • MCP • Azure AI Speech / Voice Live  
**Training & serving**: vLLM • SGLang • DeepSpeed • FSDP • LoRA / QLoRA • GRPO  
**Infrastructure**: Azure ND / NC GPU VMs (H100, H200, MI300X) • AKS • InfiniBand / RDMA

</div>

---

## 📚 Published Works

### 📘 Latest Publication (Pre-order, December 3, 2026)
**"Edge-Side AI: Training, Optimizing and Deploying Small Models"**

<div align="center">
<img src="./IMAGES/edge-ai-book-cover.jpg" width="400">
</div>

- 🔗 **Repository**: [Code Examples](https://github.com/david-xinyuwei/david-share/tree/master/Code-of-Book-Edge-AI)
- 🛒 **Purchase**: [JD Mall](https://item.m.jd.com/product/10238645405080.html)

### 📗 Previous Publications

#### 🤖 Principles, Training, and Applications of Large Language Models (2024)
<div align="center">
<img src="./IMAGES/5.png" width="250" height="350">
</div>

- 🔗 **Repository**: [Code Examples](./Code-of-Book/)
- 🛒 **Purchase**: [JD Mall](https://item.jd.com/14776306.html)

#### 🏦 Financial Services IT Construction (2022)
<div align="center">
<img src="./IMAGES/4.png" width="250" height="350">
</div>

- 🔗 **Repository**: [FSI-IT-Construction](https://github.com/xinyuwei-david/FSI-IT-construction)

#### ☁️ Microservices & DevOps (2021)
<div align="center">
<img src="./IMAGES/3.png" width="250" height="350">
</div>

- 🔗 **Repository**: [MSA-DevOps](https://github.com/ocp-msa-devops/Version-2.git)

#### 🐳 Cloud Native Applications with OpenShift (2020)
<div align="center">
<img src="./IMAGES/2.png" width="250" height="350">
</div>

- 🔗 **Repository**: [OpenShift Applications](https://github.com/xinyuwei-david/Building-Cloud-Native-Applications-with-OpenShift.git)

#### 🚀 Foundational Work (2019)
<div align="center">
<img src="./IMAGES/1.png" width="250" height="350">
</div>

---

## 📦 Get a Single Project

The full repository is large (over 3 GB). To download only the folder you need:

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Speculative-Decoding
```

Replace `Deep-Learning/Speculative-Decoding` with any project folder. Videos, audio and some large result files are stored with Git LFS; if a project needs them, install Git LFS and run `git lfs pull --include="Deep-Learning/Speculative-Decoding/**"`.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

<div align="center">

**⭐ Star this repository if you find it useful.**

</div>
