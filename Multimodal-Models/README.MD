# Multimodal Models

Projects on image and video generation, speech and voice, vision and vision-language models, and medical imaging. Each folder is a self-contained project with its own README.

[Back to the main page](../README.md)

- [Image and video generation](#image-and-video-generation)
- [Speech and voice](#speech-and-voice)
- [Vision and vision-language models](#vision-and-vision-language-models)
- [Medical imaging](#medical-imaging)
- [Removed or merged](#removed-or-merged)

## Image and video generation

| Project | What it covers |
|---|---|
| [MAI-Image-2-vs-GPT-Image-Benchmark](MAI-Image-2-vs-GPT-Image-Benchmark/) | MAI-Image-2.6 vs GPT-Image-2 and GPT-Image-2.5 across all quality tiers, measured in one session from one client, account and region |
| [Content-Safety-with-Flux-Image-Generation](Content-Safety-with-Flux-Image-Generation/) | Azure AI Content Safety screening for FLUX image generation |
| [Sora](Sora/) | Sora 2 video generation and remix API on Azure, with an architecture deep dive |

## Speech and voice

| Project | What it covers |
|---|---|
| [Speech-Models-on-Azure](Speech-Models-on-Azure/) | Whisper fine-tuning, wake-word detection, VibeVoice long-form speech, Chinese PII masking in transcripts, far-field meeting transcription measured on six Azure speech paths, and the Azure Voice Live component reference, in one folder |

For voice agents built on Voice Live, see [AI Agents: voice agents](../Agents/README.md#voice-agents).

## Vision and vision-language models

| Project | What it covers |
|---|---|
| [Florence-2](Florence-2/) | Florence-2 vision foundation model: evaluation and usage |
| [Phi3-vision-Fine-tuning](Phi3-vision-Fine-tuning/) | Fine-tuning Phi-3.5-Vision on custom datasets |
| [Blueprint-Region-Detector](Blueprint-Region-Detector/) | Entity detection on architectural floor plans of different styles with SAM 2.1 and an auto-tuned connected-components branch |

## Medical imaging

| Project | What it covers |
|---|---|
| [MedImageParse](MedImageParse/) | Medical image segmentation agent driven by natural-language prompts |

## Removed or merged

On 7 December 2026 these folders were removed so that each topic has one maintained project. "Last version" opens the folder as it was before the change.

| Folder | What it covered | Where it is now |
|---|---|---|
| Computer-Vision | Azure Computer Vision programs for Windows image analysis | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/Computer-Vision); see [Florence-2](Florence-2/) |
| Computer-Vision-Workshop | Hands-on workshop: text-to-image, GPT-4o, Phi-3 Vision and VLM fine-tuning | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/Computer-Vision-Workshop) |
| DeepSpeed-FT-Stable-Diffusion | Fine-tuning Stable Diffusion with DeepSpeed | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/DeepSpeed-FT-Stable-Diffusion) |
| E2E-Stable-Diffussion-on-A100-MIG | Stable Diffusion on A100/H100 with MIG partitioning | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/E2E-Stable-Diffussion-on-A100-MIG) |
| Evolution-of-Computer-Vision | How computer vision evolved from CNNs to vision-language models | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/Evolution-of-Computer-Vision) |
| GPT-Image-1 | One GPT-Image-1 generation call on Azure OpenAI | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/GPT-Image-1); see [MAI-Image-2-vs-GPT-Image-Benchmark](MAI-Image-2-vs-GPT-Image-Benchmark/) |
| Gemini-TTS | Moved notice for VibeVoice-TTS | Moved notice removed; the content is in [VibeVoice-TTS](Speech-Models-on-Azure/VibeVoice-TTS/) |
| Image_super_Resolution | Image super-resolution with Real-ESRGAN at 2x, 4x and 8x | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/Image_super_Resolution) |
| Muse-WHAM | Microsoft Muse / WHAM world model for games | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/Muse-WHAM) |
| OmniParser | OmniParser for screen parsing and UI understanding | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/OmniParser) |
| Phi-3.5-Vision-and-Pixtral-vLLM | Phi-3.5 Vision and Pixtral on vLLM | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/Phi-3.5-Vision-and-Pixtral-vLLM); see [Phi3-vision-Inference-on-Edge](Phi3-vision-Fine-tuning/Phi3-vision-Inference-on-Edge/) |
| SDXL-LoRA-Test | SDXL LoRA training and testing | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/SDXL-LoRA-Test) |
| Training-VIT-Run-Qianwen-VL | Training a ViT and running Qwen-VL | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Multimodal-Models/Training-VIT-Run-Qianwen-VL) |
| Flux | FLUX.1 image generation verification with the dev version | Merged into [Content-Safety-with-Flux-Image-Generation](Content-Safety-with-Flux-Image-Generation/) as [Flux/](Content-Safety-with-Flux-Image-Generation/Flux/) |
| Chinese-PII-With-Azure-Speech-Service | Chinese PII detection and anonymization with Microsoft Presidio and Azure Language | Merged into [Speech-Models-on-Azure](Speech-Models-on-Azure/) as [Chinese-PII-With-Azure-Speech-Service/](Speech-Models-on-Azure/Chinese-PII-With-Azure-Speech-Service/) |
| STT-SFT | Fine-tuning Whisper speech-to-text for the medical domain | Merged into [Speech-Models-on-Azure](Speech-Models-on-Azure/) as [STT-SFT/](Speech-Models-on-Azure/STT-SFT/) |
| VibeVoice-TTS | Microsoft VibeVoice: long-form multi-speaker speech generation | Merged into [Speech-Models-on-Azure](Speech-Models-on-Azure/) as [VibeVoice-TTS/](Speech-Models-on-Azure/VibeVoice-TTS/) |
| voice-wake-word | Wake-word detection with hard negative mining | Merged into [Speech-Models-on-Azure](Speech-Models-on-Azure/) as [voice-wake-word/](Speech-Models-on-Azure/voice-wake-word/) |
| SFT-Phi-4-mm | Supervised fine-tuning of the Phi-4 multimodal audio and vision encoders | Merged into [Phi3-vision-Fine-tuning](Phi3-vision-Fine-tuning/) as [SFT-Phi-4-mm/](Phi3-vision-Fine-tuning/SFT-Phi-4-mm/) |
| Use-Unsloth-to-fine-tune-VLM | Fine-tuning vision-language models with Unsloth | Merged into [Phi3-vision-Fine-tuning](Phi3-vision-Fine-tuning/) as [Use-Unsloth-to-fine-tune-VLM/](Phi3-vision-Fine-tuning/Use-Unsloth-to-fine-tune-VLM/) |
| Azure-Voice-Live | Every component you can plug into Azure Voice Live, for speech recognition, models and voices, with the exact API values | Merged into [Speech-Models-on-Azure](Speech-Models-on-Azure/) as [Azure-Voice-Live/](Speech-Models-on-Azure/Azure-Voice-Live/) |
| Meeting-Transcription-AMI-English | Six Azure speech paths on four far-field AMI meeting clips: word error rate, streaming latency, the clips and human transcripts (CC BY 4.0) | Merged into [Speech-Models-on-Azure](Speech-Models-on-Azure/) as [Meeting-Transcription-AMI-English/](Speech-Models-on-Azure/Meeting-Transcription-AMI-English/) |
| Image-Generation-US-Region-Benchmark | The same comparison on US-region deployments: 9 configurations, 17 prompts, 2 rounds, 306 images | Merged into [MAI-Image-2-vs-GPT-Image-Benchmark](MAI-Image-2-vs-GPT-Image-Benchmark/) as [Image-Generation-US-Region-Benchmark/](MAI-Image-2-vs-GPT-Image-Benchmark/Image-Generation-US-Region-Benchmark/) |
| GPT-Image-2-Token-Bucket-Benchmark | GPT-Image-2 on Azure OpenAI: how the quality and size settings drive token usage, latency and image quality | Merged into [MAI-Image-2-vs-GPT-Image-Benchmark](MAI-Image-2-vs-GPT-Image-Benchmark/) as [GPT-Image-2-Token-Bucket-Benchmark/](MAI-Image-2-vs-GPT-Image-Benchmark/GPT-Image-2-Token-Bucket-Benchmark/) |
| Phi3-vision-Inference-on-Edge | Phi-3 Vision inference on edge devices | Merged into [Phi3-vision-Fine-tuning](Phi3-vision-Fine-tuning/) as [Phi3-vision-Inference-on-Edge/](Phi3-vision-Fine-tuning/Phi3-vision-Inference-on-Edge/) |
| BiomedParse-Fine-Tuning | Fine-tuning BiomedParse for medical image segmentation | Merged into [MedImageParse](MedImageParse/) as [BiomedParse-Fine-Tuning/](MedImageParse/BiomedParse-Fine-Tuning/) |
