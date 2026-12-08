# Flux.1 Solution Test

Author: Xinyu Wei · [中文](README-CN.md) · back to the [Content-Safety-with-Flux-Image-Generation README](../README.md)

FLUX.1 is an open-source image generation model developed by Black Forest Labs. It comes in several versions for different needs, including [pro], [dev] and [schnell]. This article tests the dev version of FLUX.1. FLUX.1 supports resolutions up to 2K (2048 x 2048 pixels).


## Running on Azure

All experiments in this project were conducted on an **Azure GPU VM**.

| Item | Details |
|---|---|
| **Azure VM** | [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) |
| **GPU** | NVIDIA H100 NVL 94GB |


## FLUX.1 architecture and processing flow

<img src="images/7.png" width="900" alt="Figure: FLUX.1 architecture and processing flow">

FLUX.1 is a Transformer-based multimodal text-to-image generation model. Its overall generation flow consists of the following:

### 1. Model inputs:

- **Text Prompt**: the description, instruction or keywords given by the user.
- **CLIP text encoder (CLIP)**: handles short text or visual keywords.
- **T5 text encoder (T5 Encoder)**: handles long text and structurally complex text conditions.
- **Image latent (Latent)**: the image latent compressed by the VAE (the input for image editing or joint image + text tasks).
- **Timesteps**: the current stage of the diffusion process.
- **Guidance**: the guidance parameter for the generated result (Classifier-free guidance).
- **Frequency Positional Embedding**: encodes spatial position and frequency information.
- **Text token IDs (Text Ids) and image token IDs (Image Ids)**: markers that tell text tokens and image tokens apart.

### 2. Model processing (Processing & Architecture):

#### 1) Text encoding:

- Two text encoders are used together (CLIP & T5):
  - **CLIP (Contrastive Language-Image Pre-training)**: good at extracting keywords and visually related concepts;
  - **T5 (Text-to-Text Transfer Transformer)**: good at understanding long, complex descriptive prompts; it parses longer text effectively (up to 512 tokens) and gives the model precise, rich language understanding and semantic guidance;
- The text representations from the two encoders are projected through a Transformer structure into the model's unified internal representation space.

#### 2). Transformer feature processing (Transformer Processing):

- The core is a "double-stream" diffusion Transformer with two levels (shown explicitly in the architecture diagram):

  ##### (1) N "Double Stream Multimodal" Transformer blocks:

  - Take the image latent (Latent) and the text embeddings (Text) separately and process the features of each modality on its own.
  - Use cross-attention for immediate, two-way information flow between image <--> text, so each modulates and fuses with the other's features and image and text agree more closely.

  ##### (2) N "Single Stream" Transformer blocks:

  - Further refine a single modality (such as the image latent features).
  - Use rotary position embedding (RoPE), modulation and the GELU activation function to increase the model's expressiveness.

#### 3). Intermediate processing (Processing & Flow Matching training):

- FLUX.1 is trained with Flow Matching, specifically Rectified Flow:
  - Rectified Flow does not use the step-by-step denoising of traditional diffusion models. It learns a continuous transformation path (ODE) directly in latent space, which makes training more direct and the generation path better, improving sampling efficiency and image quality.
  - During training the model is also optimized on the frequency scales that matter for visual perception.

### 3. Model outputs:

- The Transformer outputs a latent prediction:
  - During generation the model progressively predicts and updates the image latent.
- VAE decoder:
  - Decodes the latent produced by the diffusion Transformer back into the final image.
- Final output image: the image the model outputs after the steps above.

## FLUX.1 vs. a traditional U-Net (such as Stable Diffusion):

- Traditional diffusion models (Stable Diffusion) use a convolutional U-Net with one-way text conditioning: the image process does not feed back into the text, text features are processed once and stay fixed, and there is no real-time interaction.
- FLUX.1 uses Transformers in a multimodal double-stream design in which image and text features interact in both directions in real time. This clearly removes the limitation of text being only a one-way conditioning input and gives more precise detail rendering and text understanding.

- Latent diffusion VAE: 16-channel, high-detail latents vs. the traditional 4 channels, which improves image fidelity, with native support for 1024×1024 resolution.
- Guidance distillation (schnell): fast sampling (1～4 steps) for efficient inference.
- Parallel attention: image and text attention run at the same time inside the double-stream blocks, strengthening cross-modal interaction and interpretability.

### **Flux**.1 components: use cases and combinations

| **Task type / scenario** | **Core components** | **How the components are combined and used** |
| ----------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| **1. Text-only image generation (Text-to-Image)** | **CLIP text encoder** / **T5 text encoder** / **Diffusion Transformer (double-stream architecture)** / **VAE decoder** | - **CLIP text encoder**: extracts keywords (for short, keyword-style prompts such as "Tokyo neon lights at night"). <br>- **T5 text encoder**: handles complex, long prompts (such as multi-part or detailed descriptions). <br>- **Diffusion Transformer**: generates the image in latent space. <br>- **VAE decoder**: turns the latent representation back into a high-resolution image. |
| **2. Joint image + text generation (Image+Text-to-Image)** | **Visual encoder (VAE Encoder)** / **CLIP text encoder** / **T5 text encoder** / **Diffusion Transformer** / **VAE decoder** | - **Visual encoder**: encodes the input image into a latent vector that serves as the initial condition for generation or as a reference background image.<br>- **CLIP + T5**: the text specifies certain generation details of the target image (such as layering or style).<br>- **Diffusion Transformer**: combines image and text features in latent space to generate the result.<br>- **VAE decoder**: decodes the latent vector into an image. |
| **3. Image editing** | **Visual encoder (VAE Encoder)** / **Text encoder (T5 or CLIP)** / **Diffusion Transformer** / **VAE decoder** | - **Visual encoder**: converts the input image into a latent representation as the starting point of the edit.<br>- **Text encoder**: parses the prompt to guide what to change (such as "make the sky pink").<br>- **Diffusion Transformer**: generates the result from the text condition and the image latent.<br>- **VAE decoder**: decodes the edited latent features into the final image. |
| **4. Style transfer** | **Visual encoder (VAE Encoder)** / **Text encoder (CLIP or T5)** / **Diffusion Transformer** / **VAE decoder** | - **Visual encoder**: maps the original input image into latent space, keeping its basic content.<br>- **Text encoder**: understands the target style description (such as "Van Gogh style").<br>- **Diffusion Transformer**: blends the style information in latent space and generates the stylized image.<br>- **VAE decoder**: outputs a high-resolution image in the new style. |
| **5. Sharpness/resolution enhancement (Super-Resolution)** | **Visual encoder (VAE Encoder)** / **Diffusion Transformer (low-efficiency version)** / **VAE decoder** | - **Visual encoder**: compresses the low-resolution image into latent space.<br>- **Diffusion Transformer**: enhances details and removes artifacts in latent space.<br>- **VAE decoder**: decodes the result into a high-resolution image. |
| **6. Local edits (Inpainting/local fill)** | **Visual encoder (VAE Encoder)** / **Auxiliary tool modules (such as a depth-mapping module)** / **Diffusion Transformer** / **VAE decoder** | - **Visual encoder**: takes the image with the painted-over area as input and converts it to latent space.<br>- **Auxiliary modules**: such as depth mapping and edge detection, which give diffusion generation extra guidance.<br>- **Diffusion Transformer**: generates the fill for the removed area.<br>- **VAE decoder**: decodes the final complete image. |
| **7. Fast generation (Quick Synthesis)** | **CLIP (text encoding)** / **Simplified diffusion Transformer (Few-Step inference)** / **Lightweight VAE decoder** | - **CLIP**: quickly parses keywords or simple text descriptions (mainly for fast generation).<br>- **Simplified diffusion model (Schnell Version)**: few-step inference (usually 4 steps).<br>- **Lightweight VAE**: a faster latent decoder. |
| **8. Focus on semantic alignment (Prompt-to-Image precision variable tests)** | **CLIP** / **T5** / **Full Diffusion Transformer (high-parameter version)** / **VAE decoder** | - **CLIP & T5**: semantic parsing and precision alignment are tightly coupled.<br>- **High-parameter diffusion Transformer**: uses more tokens to generate multi-level prompts more precisely.<br>- **VAE decoder**: decodes high-fidelity detail. |
| **9. Strong control (custom, e.g. Depth-to-Image/edge detection)** | **Visual encoder (with added control modules)** / **Diffusion Transformer** / **Auxiliary modules (such as ControlNet)** / **VAE decoder** | - **Control tool modules (extensions)**: an input depth map or edge map serves as an extra generation condition.<br>- **Diffusion Transformer**: combines the control signal and the modalities to generate the result.<br>- **VAE decoder**: produces a final image that follows the edge constraints precisely. |

------

#### **Component usage summary: pick modules as needed**

1. **Components that are always used**:
   - The **Diffusion Transformer** is the core engine of FLUX.1; every generation and editing task needs it.
   - The **VAE decoder** turns the latent back into the final high-quality image; no task can do without it.
2. **Components enabled per task:**
   - The **visual encoder (VAE Encoder)** runs only for tasks such as image input and local edits; it is not used for text-only generation.
   - The **text encoders (CLIP/T5)** are chosen according to the prompt type (long text vs. short description); you can even enable only CLIP (for fast generation, for example).
   - **Auxiliary modules (such as Depth Map tools)** are task-driven: they are called only for special generation tasks that need depth maps or edge detection.
3. **Simplified versions for specific scenarios:**
   - Fast generation relies mainly on the **simplified Schnell diffusion model** and the **CLIP encoder**, keeping multi-component complexity to a minimum.

#### **Summary: FLUX.1's modular design adapts well to different scenarios and performance needs**

FLUX.1 does not call all of its components every time; loose coupling between the modules lets the system combine them as needed. This design supports high-performance generation and also fast inference in low-resource environments.

### Flux compared with other models

| **Dimension / formula sketch** | **Florence-2** | **Phi-3 Vision** | **LLaVA-1.5** | **CLIP** | **ViT-L/14-336 (vision only)** | **FLUX.1** |
| ---------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | -------------------------------------------------------- | ------------------------------------------------------------ |
| **Core formula (components listed stage by stage)** | DaViT (4-stage) → 1024-d linear projection → Text-Encoder (12 layers) → Text-Decoder (12 layers) + Decoder-Cross-Attention ← visual patches | CLIP ViT-L/14-336 → HD-Transform + MLP 1024→3072 → Phi-3 Text-Decoder (32 layers) + Decoder-Cross-Attention ← visual patches | CLIP ViT-L/14-336 → linear / MLP projector (768→4096) → Vicuna-7B Decoder; visual embeddings as Prefix Tokens (concatenated into the autoregressive sequence) | Vision Encoder (ViT-L/14-336 or ResNet-50/101) ∥ Text Encoder (12 layers, 768 hid) + proj-head-768; the two towers' outputs feed a contrastive loss | ViT-L/14-336 single tower; the 1024-d CLS/EOS vector serves as the image representation | CLIP text encoder + T5 text encoder → double-stream diffusion Transformer (cross-modal interaction: visual latent ←→ text embedding) → parallel attention layers → VAE decoder generates the image |
| **Model category** | Seq2Seq full-featured vision-text generation model | Decoder-only lightweight vision-text generation model | "CLIP vision tower + LLM" generative VLM | Dual-tower contrastive retrieval model | Vision-only encoder | High-quality visual generation model supporting multiple tasks: Text-to-Image, Image+Text-to-Image, local editing, style transfer, etc. |
| **Source of the vision tower weights** | DaViT pre-training (FLD-5B, COCO, etc.) | Reuses the OpenAI CLIP ViT-L/14-336 weights directly | Reuses the OpenAI CLIP ViT-L/14-336 weights directly | The model itself is the CLIP vision Encoder weights | Can come from ImageNet-21k / self-supervised training (DINO, MAE …); no cross-modal alignment | CLIP ViT-L weights + a custom-trained CNN encoder (used for the VAE Encoder and the Kontext tools) |
| **Text Encoder** | ✅ 12 layers (d=1024, heads=16) | — | — | ✅ 12 layers (d=768, heads=12) | None | ✅ Combines the CLIP text encoder (12 layers) and the T5 text encoder (XXL version, 24 layers, d=4096) to parse semantics and long prompts |
| **Text Decoder** | ✅ 12 layers (d=1024) | ✅ 32-layer Phi-3 (d=3072) | ✅ Vicuna-7B Decoder (32 layers, d=4096) | ❌ No text generation; only compares vision / text features | ❌ None | A diffusion Transformer generates the image in latent space, and the VAE decoder finally decodes it into a high-resolution image |
| **Cross-modal interaction** | Decoder-Side Cross-Attention (visual patches ←→ text Decoder) | Decoder-Side Cross-Attention | Prefix Token (visual embeddings concatenated into the autoregressive sequence; interaction happens through Self-Attn) | ❌ No interaction layer, contrast only | ❌ No cross-modal interaction | Double-stream interaction: the visual latent and the text embedding are processed separately, then fused through self-attention and cross-modal interaction (fusion point → parallel attention) |
| **Training paradigm** | Large-scale multi-task image-text pre-training + instruction SFT / RLHF | Reuses the CLIP vision tower + multi-task pre-training + instruction SFT | Frozen vision tower / LoRA alignment, LLM instruction tuning | Contrastive learning on 400 million image-text pairs (InfoNCE) | ImageNet supervised or self-supervised (MAE, DINO …) | - Flow Matching: an improved linear-path generator<br>- Large-scale supervised image-text learning (LAION-2B, COCO, etc.)<br>- Guidance distillation: more efficient few-step inference (e.g. "Schnell" supports 4-step generation) |
| **Main capabilities** | Caption / VQA / OD / segmentation / multi-turn dialogue | Caption / VQA / lightweight reasoning | Caption / VQA / dialogue | Zero-shot classification / image-text retrieval | Classification, object detection, feature extraction | Image generation: Text-to-Image, multimodal input processing, image editing (Inpainting), style transfer, local generation |

## Flux.1 open models

## 

## Flux.1 open models

*Refer to: https://github.com/black-forest-labs/flux?tab=readme-ov-file*

Flux.1 has many Open-weight models:

| Name                      | Usage                                                        | HuggingFace repo                                             | License                                                      |
| ------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| `FLUX.1 [schnell]`        | [Text to Image](https://github.com/black-forest-labs/flux/blob/main/docs/text-to-image.md) | https://huggingface.co/black-forest-labs/FLUX.1-schnell      | [apache-2.0](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-schnell) |
| `FLUX.1 [dev]`            | [Text to Image](https://github.com/black-forest-labs/flux/blob/main/docs/text-to-image.md) | https://huggingface.co/black-forest-labs/FLUX.1-dev          | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |
| `FLUX.1 Fill [dev]`       | [In/Out-painting](https://github.com/black-forest-labs/flux/blob/main/docs/fill.md) | https://huggingface.co/black-forest-labs/FLUX.1-Fill-dev     | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |
| `FLUX.1 Canny [dev]`      | [Structural Conditioning](https://github.com/black-forest-labs/flux/blob/main/docs/structural-conditioning.md) | https://huggingface.co/black-forest-labs/FLUX.1-Canny-dev    | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |
| `FLUX.1 Depth [dev]`      | [Structural Conditioning](https://github.com/black-forest-labs/flux/blob/main/docs/structural-conditioning.md) | https://huggingface.co/black-forest-labs/FLUX.1-Depth-dev    | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |
| `FLUX.1 Canny [dev] LoRA` | [Structural Conditioning](https://github.com/black-forest-labs/flux/blob/main/docs/structural-conditioning.md) | https://huggingface.co/black-forest-labs/FLUX.1-Canny-dev-lora | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |
| `FLUX.1 Depth [dev] LoRA` | [Structural Conditioning](https://github.com/black-forest-labs/flux/blob/main/docs/structural-conditioning.md) | https://huggingface.co/black-forest-labs/FLUX.1-Depth-dev-lora | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |
| `FLUX.1 Redux [dev]`      | [Image variation](https://github.com/black-forest-labs/flux/blob/main/docs/image-variation.md) | https://huggingface.co/black-forest-labs/FLUX.1-Redux-dev    | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |
| `FLUX.1 Kontext [dev]`    | [Image editing](https://github.com/black-forest-labs/flux/blob/main/docs/image-editing.md) | https://huggingface.co/black-forest-labs/FLUX.1-Kontext-dev  | [FLUX.1-dev Non-Commercial License](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) |

 

## Functional tests

I did the test on Azure NC40 H100 VM.

```bash
conda create --name=FluxKontext  python=3.11
git clone https://github.com/comfyanonymous/ComfyUI
cd ComfyUI
pip install -r requirements.txt
cd ~/ComfyUI/custom_nodes 
git clone https://github.com/ltdrdata/ComfyUI-Manager comfyui-manager  #用于安装缺失的node
python main.py --listen 0.0.0.0 --port 8188
```

### Demo1: Basic text-to-image

***Refer to: code.ipynb***

*image = generate_image("A Handsome chinese man with glasses is holding a book named LLM , the cover of the book is a Astronauts skiing on the moon， the book cover is blue stars in the background. ")*

<img src="images/8.png" width="900" alt="*image = generate_image(&quot;A Handsome chinese man with glasses is holding a book named LLM , the cover of the book is a Astronauts skiing on the moon， the book cover is blue stars in the background. &quot;)*">

image = generate_image("The most beautiful October in Beijing")

<img src="images/9.png" width="900" alt="image = generate_image(&quot;The most beautiful October in Beijing&quot;)">

GPU consumed during image generation:

<img src="images/10.png" width="900" alt="GPU consumed during image generation">

### Demo2: Do Image Inpaint

**Using  models/flux1-fill-dev.safetensors**

<img src="images/3.png" width="900" alt="Using  models/flux1-fill-dev.safetensors">

Detailed test process:

***Please click below pictures to see my demo video on Youtube***:
<a href="https://youtu.be/D5Vt_lPIkNs"><img src="../../../IMAGES/6.webp" width="650" alt="BitNet-demo1"></a>



Image before backfill:

<img src="images/1.png" width="900" alt="Image before backfill">

Prompt:

```text
Please backfill the missing parts of the picture, only the natural landscape
```

Image after backfill:

<img src="images/2.png" width="900" alt="Image after backfill">

GPU usage during before action:

<img src="images/4.png" width="900" alt="GPU usage during before action">

### **Demo3: Flux Kontext Dev(Grouped)**

**Using models:**

- vae/ae.safetensors

- text encoders /t5xxl fp16.safetensors
- diffusion models /fux1-dev-kontext fp8 scaled.safetensors

<a href="https://youtu.be/L7aDBOdz4_U"><img src="../../../IMAGES/6.webp" width="650" alt="BitNet-demo1"></a>

<img src="images/1.jpg" width="900" alt="Figure: Demo3: Flux Kontext Dev(Grouped)">



### **Demo4: Change Background**

*Refer to：[flux-fill+++flux-redux]+Product+Background+Change.json*

***Please click below pictures to see my demo video on Youtube***:
<a href="https://youtu.be/PF1aiSYmUlQ"><img src="../../../IMAGES/6.webp" width="650" alt="BitNet-demo1"></a>

The test result is as following:

<img src="images/11.png" width="900" alt="The test result is as following">