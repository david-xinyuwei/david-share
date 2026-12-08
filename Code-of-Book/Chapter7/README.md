# 4-Bit GPTQ Quantization of Llama 2 7B and an Open-Model Voice Chat App (Book Chapter 7)

[![Quantization](https://img.shields.io/badge/GPTQ-Llama%202%207B%204--bit-0078D4)](#result-2-4-bit-gptq-quantization-of-llama-2-7b-and-recorded-tgi-figures)
[![Voice chat](https://img.shields.io/badge/voice%20chat-Whisper%20%C2%B7%20Mistral%20%C2%B7%20Bark-0078D4)](#result-3-local-mistral-chat-and-gradio-voice-app-saved-outputs)
[![Book](https://img.shields.io/badge/book-China%20Machine%20Press%202024%20%C2%B7%20Ch.%207-0078D4)](../README.md)
[![Offline tests](https://img.shields.io/badge/offline%20tests-18%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Running a 7B language model in FP16 takes more than 12 GB of GPU memory, and assembling a local voice assistant without cloud APIs requires wiring speech recognition, an open language model and speech synthesis on one GPU host. This folder holds the companion notebooks, dependency list and Git LFS demo video for Chapter 7, *Small language models and edge deployment* (语言模型小型化及在边缘端的部署), of [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md) (China Machine Press, September 2024, 272 pages; [Douban listing](https://book.douban.com/subject/37196036/)). The files in this folder answer 3 questions:

1. What companion files, notebook structures, Git LFS media and Python dependencies make up Chapter 7?
2. How does [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) configure 4-bit GPTQ quantization for `philschmid/llama-2-7b-instruction-generator`, and what memory and latency figures are recorded in its comments and text?
3. What saved execution outputs does [`osschat-successfully.ipynb`](osschat-successfully.ipynb) record for the local `mistral` server, `openai/whisper-large-v2`, `suno/bark` and the Gradio voice chat app?

The answers are under [Results](#results). Verification scope and offline checks are documented in [`docs/TESTING.md`](docs/TESTING.md) and implemented in [`tests/test_offline.py`](tests/test_offline.py). To verify the files offline or run either notebook on a GPU machine, follow [Steps](#steps).

Four things to know before you start:

- **Saved outputs exist in only one notebook.** [`osschat-successfully.ipynb`](osschat-successfully.ipynb) stores saved execution outputs in all 3 code cells (with a live `mistral` completion timestamped 2 April 2024 UTC). [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) stores 0 saved cell outputs; its GPU memory and latency figures appear only inside code comments and markdown prose from the original AWS EC2 `g5.2xlarge` (NVIDIA A10G) tutorial.
- **Book era and library drift (as of September 2024).** [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) records Python `3.9.16` and pins `transformers==4.32.1`, `optimum==1.12.0`, `auto-gptq==0.4.2`, `accelerate==0.22.0` and `safetensors>=0.3.1` in Cell 1. [`osschat-successfully.ipynb`](osschat-successfully.ipynb) ran in a Python `3.10` conda environment (`/opt/miniconda/envs/assistant`) and calls `voice_model.to_bettertransformer()`, which newer `transformers` releases replaced with PyTorch SDPA. The earliest commit of these files in this repository is 15 June 2026 (`0f9ffd4b`).
- **Git LFS demo video.** [`OLMchat.mp4`](OLMchat.mp4) is stored with Git LFS (`2,171,304` bytes, about `2.17 MB` / `2.07 MiB`, previously rounded to `2.2 MB`). Without `git lfs pull`, the working tree holds a `132`-byte pointer file, so video duration, resolution and playback are not checked offline.
- **Unmodified quirks kept in the original notebooks.** Both notebooks stay untouched to match the published book: in [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb), Cell 4 misspells `optimum.gptq` as `optimum.qptq`, Cell 8 omits the duration number (`took ~minutes.`), Cell 11 nests `open(..., "w")` inside `open(..., "r")` on `config.json`, Cell 25 hardcodes `/home/ubuntu/test-gptq` instead of `quantized_llama`, and Cell 27 is a code cell with a bare `curl` command (no leading `!`). In [`osschat-successfully.ipynb`](osschat-successfully.ipynb), `transcribe_and_query_llm_voice` does not guard `audio_file_path is None`, the Bark batch slice `BATCH_SIZE*i` skips sentences `12` to `143` if a reply exceeds `12` sentences, `nltk.download("punkt")` is not invoked, and `split_sentence_into_chunks`, `WORDS_PER_CHUNK = 25` and `sample_rate = 48000` are defined without being called.

## Results

3 results, in the order of the chapter assets:

1. [Companion files, notebook structures, LFS media and dependencies](#result-1-companion-files-notebook-structures-lfs-media-and-dependencies): 2 nbformat 4.2 notebooks (`30` cells with `0` saved outputs in [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb); `3` code cells with `3` saved outputs in [`osschat-successfully.ipynb`](osschat-successfully.ipynb)), 1 Git LFS video ([`OLMchat.mp4`](OLMchat.mp4), `2,171,304` bytes behind a `132`-byte pointer), and `8` unpinned packages in [`requirements.txt`](requirements.txt) plus `5` version-pinned packages in GPTQ Cell 1.
2. [4-bit GPTQ quantization of Llama 2 7B and recorded TGI figures](#result-2-4-bit-gptq-quantization-of-llama-2-7b-and-recorded-tgi-figures): quantizes `philschmid/llama-2-7b-instruction-generator` with `bits=4`, `dataset="wikitext2"`, `model_seqlen=4096` and ExLlama enabled; code comments record GPU memory dropping from `12.62 GB` to `3.83 GB` (`69.7%` less, `3.30x` smaller; prose writes `~4x`) at `37.49 ms/token` vs `36.0 ms/token`, and markdown records `22.942983 ms/token` with Text Generation Inference `1.0.3` (`0` saved cell outputs).
3. [Local Mistral chat and Gradio voice app saved outputs](#result-3-local-mistral-chat-and-gradio-voice-app-saved-outputs): on 2 April 2024 UTC (`created=1712061118`), Cell 0 queried `mistral` at `http://localhost:8000/v1` and returned `Sydney, Australia` in `103` total tokens (`65` prompt, `38` completion); Cell 1 loaded `openai/whisper-large-v2` on `cuda:0`; Cell 2 served the Whisper + Mistral + `suno/bark` Gradio app on port `7860` with a `72`-hour share link, logged `1` empty-audio `ValueError` and `3` Bark speech generations, then closed on keyboard interrupt.

Where they come from: all 3 results come directly from [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb), [`osschat-successfully.ipynb`](osschat-successfully.ipynb) (saved live execution on 2 April 2024 UTC), [`OLMchat.mp4`](OLMchat.mp4) (Git LFS pointer) and [`requirements.txt`](requirements.txt) (earliest repository commit 15 June 2026), and are verified offline by the `18` unit tests in [`tests/test_offline.py`](tests/test_offline.py) (details in [`docs/TESTING.md`](docs/TESTING.md)).

### Result 1: companion files, notebook structures, LFS media and dependencies

Four untouched companion files ship in `Code-of-Book/Chapter7`. Static parsing in [`tests/test_offline.py`](tests/test_offline.py) checks both notebook JSON trees, Python syntax via `ast.parse` (skipping `%`/`!` magics, shell continuations and Cell 27's bare `curl`), the Git LFS pointer metadata and package alignment.

| Companion asset | Verified details in this folder |
|---|---|
| [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) | `16,981` bytes, nbformat `4.2`, Python `3.9.16` (`pytorch` kernel), `30` cells (`14` code, `16` markdown), `0` cells with saved outputs (`execution_count: null` on all `14` code cells) |
| [`osschat-successfully.ipynb`](osschat-successfully.ipynb) | `16,027` bytes, nbformat `4.2`, Python `3.10` (`Python 3 (ipykernel)` in `/opt/miniconda/envs/assistant`), `3` cells (`3` code, `0` markdown), `3` cells with saved outputs (`execution_count`: `1`, `3`, `5`) |
| [`OLMchat.mp4`](OLMchat.mp4) | Git LFS pointer (`132` bytes in this checkout) referencing `2,171,304` bytes (`2.17 MB` / `2.07 MiB`, previously listed as `2.2 MB`), `oid sha256:357ce42510b7896e30d41e869071e99c801eb0ab9d4dff2f280a3c8cd1c952fb` |
| [`requirements.txt`](requirements.txt) | `60` bytes, `8` unpinned packages: `IPython`, `gradio`, `nltk`, `numpy`, `openai`, `optimum`, `torch`, `transformers` — covers all `7` direct imports of [`osschat-successfully.ipynb`](osschat-successfully.ipynb) plus `optimum` for `to_bettertransformer()` |
| GPTQ Cell 1 pinned installs | `5` packages installed via `!pip install`: `transformers==4.32.1`, `optimum==1.12.0`, `auto-gptq==0.4.2`, `accelerate==0.22.0`, `safetensors>=0.3.1` (`auto-gptq`, `accelerate` and `safetensors` are not listed in [`requirements.txt`](requirements.txt)) |

Limit: offline verification checks JSON validity, AST syntax, LFS pointer integrity and package alignment; it does not install packages, pull the LFS video binary or measure live GPU performance.

### Result 2: 4-bit GPTQ quantization of Llama 2 7B and recorded TGI figures

[`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) applies [GPTQ](https://arxiv.org/abs/2210.17323) post-training quantization through Hugging Face Optimum and AutoGPTQ to [`philschmid/llama-2-7b-instruction-generator`](https://huggingface.co/philschmid/llama-2-7b-instruction-generator) (adapted from [Phil Schmid's instruction-tuning guide](https://www.philschmid.de/instruction-tune-llama-2), originally run on an AWS EC2 `g5.2xlarge` instance with an NVIDIA A10G GPU).

Cells 3 to 11 configure calibration on `dataset_id = "wikitext2"` (Cell 2 recommends at least `128` samples), `GPTQQuantizer(bits=4, dataset=dataset_id, model_seqlen=4096)`, `AutoTokenizer.from_pretrained(model_id, use_fast=False)` (`# bug with fast tokenizer`), and FP16 weight loading (`torch.float16`, `low_cpu_mem_usage=True`). Quantized weights are saved to `quantized_llama` with `safe_serialization=True`, and both `quantize_config.json` and `config.json` set `disable_exllama = False` for ExLlama kernels. Cell 13's `generate_helper` runs `5` `"Warm up"` calls before timing `max_new_tokens=100` (`do_sample=True`, `top_p=0.9`, `temperature=0.9`).

| Mode in `optimize-llama-2-gptq.ipynb` | Serving stack and key parameters | Recorded GPU memory | Recorded per-token latency | Evidence source in notebook |
|---|---|---|---|---|
| FP16 baseline (Cells 15, 17) | `transformers` `pipeline`, `torch.float16`, `device_map="auto"`, `max_new_tokens=100` | `12.62 GB` | `37.49 ms/token` | Cell 17 code comments (`0` saved outputs) |
| 4-bit GPTQ (Cells 20, 22) | `transformers` `pipeline` loading `quantized_llama`, `torch.float16`, `disable_exllama = False` | `3.83 GB` (`69.7%` less; `3.30x` smaller vs FP16; Cell 23 prose says `~4x`) | `36.0 ms/token` | Cell 22 code comments (`0` saved outputs) |
| 4-bit GPTQ via TGI (Cells 25, 27, 28) | `ghcr.io/huggingface/text-generation-inference:1.0.3`, port `8080:80`, `num_shard=1`, `quantize="gptq"`, `max_input_length=1562`, `max_total_tokens=4096`, `max_new_tokens=256`, `temperature=0.2`, `top_p=0.95` | not recorded | `22.942983 ms/token` (`1.57x` faster than `36.0`; Cell 28 prose says `2x`) | Cell 28 markdown prose (`0` saved outputs) |

Verbatim recorded comment outputs from Cells 17 and 22:

```text
# Cell 17 (FP16 baseline comments)
# Latency: 37.49ms/token
# GPU memory: 12.62 GB
# Generated Instruction: Write a request for PTO letter to my boss

# Cell 22 (4-bit GPTQ comments)
# Latency: 36.0ms/token
# GPU memory: 3.83 GB
# Generated Instruction: Write a letter requesting time off
```

Limit: because [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) contains `0` saved cell outputs, none of the latency, GPU memory or TGI numbers are backed by executed cell output logs in this folder; quantization wall-clock time is also missing (Cell 8 leaves `took ~minutes.` blank). The offline suite extracts `generate_helper` from Cell 13 and verifies its `5`-iteration warm-up and `ms/token` formatting against a mock pipeline.

### Result 3: local Mistral chat and Gradio voice app saved outputs

[`osschat-successfully.ipynb`](osschat-successfully.ipynb) wires three open models on one GPU host: `openai/whisper-large-v2` (FP16 on `cuda:0`) for speech recognition, a local `mistral` endpoint at `http://localhost:8000/v1` for dialogue, and `suno/bark` (`AutoProcessor`, `BarkModel`, FP16 on `cuda:0`, `to_bettertransformer()`, preset `v2/en_speaker_9`, `BATCH_SIZE = 12`, `min_eos_p=0.2`, `0.25` s silence padding) for speech synthesis inside a Gradio `Blocks` interface (`Submit Text` and `Submit Voice`).

| Cell and execution count | Stage executed | Key saved output recorded in notebook |
|---|---|---|
| Cell 0 (`execution_count: 1`, `1` output) | Local OpenAI-compatible `mistral` API smoke test (`http://localhost:8000/v1`) | `finish_reason='stop'`, answered `Sydney, Australia` for the 2000 Olympics, `created=1712061118` (2 April 2024 12:31:58 UTC), `prompt_tokens=65`, `completion_tokens=38`, `total_tokens=103` |
| Cell 1 (`execution_count: 3`, `1` output) | Whisper ASR pipeline load (`openai/whisper-large-v2`, `torch.float16`, `cuda:0`) | Loaded with 1 stderr special-tokens advisory and no exception |
| Cell 2 (`execution_count: 5`, Outputs 0–2) | Gradio voice chat app startup (`ssl_verify=False`, `share=True`, `debug=True`) | Served on `http://127.0.0.1:7860` and temporary public URL `https://77c505f3a238ad775b.gradio.live` (`72` hours expiry) inside a `100%` × `500` px iframe; paths show `/opt/miniconda/envs/assistant/lib/python3.10` |
| Cell 2 (`execution_count: 5`, Output 3) | Live interactive requests | `1` traceback (`ValueError: We expect a numpy ndarray as input, got <class 'NoneType'>`) on empty voice submission, `1` Whisper multilingual notice (`pull/28687`), and `3` completed Bark speech synthesis passes (`eos_token_id:10000`, `float64` to `16-bit int` conversion) |
| Cell 2 (`execution_count: 5`, Outputs 4–5) | Shutdown | `Keyboard interruption in main thread... closing server.` and tunnel shutdown for `127.0.0.1:7860` |

Key excerpts verbatim from the saved cell outputs:

```text
# Cell 0 stdout (2024-04-02 12:31:58 UTC)
ChatCompletion(id='chatcmpl-<resource-id>', choices=[Choice(finish_reason='stop', index=0, logprobs=None, message=ChatCompletionMessage(content='The 2000 Olympics actually refer to the Summer Olympics of the year 2000. They were held in Sydney, Australia.\n', role='assistant', function_call=None, tool_calls=None))], created=1712061118, model='mistral', object='chat.completion', system_fingerprint=None, usage=CompletionUsage(completion_tokens=38, prompt_tokens=65, total_tokens=103))

# Cell 2 stdout + stderr highlights
Running on local URL:  http://127.0.0.1:7860
Running on public URL: https://77c505f3a238ad775b.gradio.live
This share link expires in 72 hours.
...
ValueError: We expect a numpy ndarray as input, got `<class 'NoneType'>`
...
Setting `pad_token_id` to `eos_token_id`:10000 for open-end generation.   # logged 3 times
...
Keyboard interruption in main thread... closing server.
Killing tunnel 127.0.0.1:7860 <> https://77c505f3a238ad775b.gradio.live
```

Limit: the saved stderr proves `3` Bark generation passes completed, but the Gradio UI did not log the user prompts, audio waveforms, response texts or per-request latencies to stdout.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| 4-bit GPTQ quantization of Llama 2 7B ([`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) Cells 1 to 11) | AWS EC2 `g5.2xlarge` with 1 × NVIDIA A10G (the tutorial's note in Cell 0) | not recorded (Cell 8 leaves the duration blank: `took ~minutes.`) | no price: an AWS instance, no Azure VM size recorded |
| FP16 and 4-bit GPTQ latency benchmark (Cells 13 to 22) | the same `g5.2xlarge` | not recorded (Cells 17 and 22 record only per-token latency, in comments: `37.49 ms/token` and `36.0 ms/token`) | no price: no Azure VM size recorded |
| Serving the 4-bit model with TGI `1.0.3` (Cells 25 to 28) | the same `g5.2xlarge`, in Docker | not recorded (Cell 28 records only per-token latency, in prose: `22.942983 ms/token`) | no price: no Azure VM size recorded |
| Voice chat app with local `mistral`, Whisper large-v2, Bark and Gradio ([`osschat-successfully.ipynb`](osschat-successfully.ipynb) Cells 0 to 2) | a GPU host with CUDA (`cuda:0`) and the conda env `/opt/miniconda/envs/assistant`; GPU model and VM size not recorded | not recorded (Cell 0 records only when the completion was created: 2 April 2024 12:31:58 UTC) | no price: VM size not recorded |
| Offline tests (step 1) | your machine; measured on Windows with Python 3.13.17 | under 1 second: 0.016 to 0.026 seconds for the 18 tests, 0.163 to 0.225 seconds including Python start-up (3 runs on 8 December 2026) | no Azure charge |

Where these come from: the host and GPU in the first three rows come from the tutorial's own note in Cell 0 of [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) (`g5.2xlarge AWS EC2 Instance, including an NVIDIA A10G GPU`); that notebook has `0` saved outputs, and its Cell 8 leaves out the quantization time. The only time in [`osschat-successfully.ipynb`](osschat-successfully.ipynb) is `created=1712061118` in the Cell 0 output, and its host is known only from the `cuda:0` device in the code and the `/opt/miniconda/envs/assistant` paths in the Cell 2 output. Neither notebook stores cell timing metadata. The offline test times come from 3 runs of `python -m unittest discover -s tests` on 8 December 2026. No row has an Azure list price, because neither notebook records an Azure VM size; the price list checked is the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026). The table leaves out storage, network, idle time, model downloads from Hugging Face and any AWS charge; no Azure OpenAI tokens are involved, because the voice app calls a local `mistral` server.

## Steps

These steps verify the chapter files offline first, then reproduce either notebook in its own GPU environment.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-clone this folder and run the `18` offline tests | `git clone`, `python -m unittest discover -s tests -v` | under 1 second for tests |
| 2 | your machine (optional) | pull the `2,171,304`-byte demo video from Git LFS | `git lfs pull --include "Code-of-Book/Chapter7/OLMchat.mp4"` | not recorded |
| 3 | GPU host (isolated Python `3.9` env) | run 4-bit GPTQ quantization and benchmark in [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) | run Cell 1 pinned `pip install`, then Cells 3 to 22 | not recorded |
| 4 | GPU host (isolated Python `3.10` env) | start local `mistral` on port `8000`, install packages and run [`osschat-successfully.ipynb`](osschat-successfully.ipynb) | `pip install -r requirements.txt`, then run Cells 0 to 2 | not recorded |

Prerequisites:

- **Offline tests (step 1).** Python 3 standard library only; no GPU, CUDA, Git LFS binary or network access needed. Verified with Python 3.13.
- **Hardware (steps 3 and 4).** A machine with an NVIDIA GPU and CUDA (the GPTQ tutorial notes an AWS EC2 `g5.2xlarge` with 1 NVIDIA A10G GPU; FP16 Llama 2 7B baseline uses `12.62 GB` GPU memory in Cell 17 comments, and the voice app loads Whisper large-v2 and Bark simultaneously in FP16 on `cuda:0`).
- **Two separate Python environments.** Run [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) in its own environment because Cell 1 installs `transformers==4.32.1`, `optimum==1.12.0`, `auto-gptq==0.4.2`, `accelerate==0.22.0` and `safetensors>=0.3.1` (recorded on Python `3.9.16`). Run [`osschat-successfully.ipynb`](osschat-successfully.ipynb) in a separate Python `3.10` environment using [`requirements.txt`](requirements.txt) plus NLTK `punkt` data.
- **Local LLM server (step 4).** An OpenAI-compatible server exposing model name `mistral` at `http://localhost:8000/v1` (for example vLLM).
- **Docker with NVIDIA Container Toolkit (optional TGI bonus).** Needed only for Cells 25 and 27 of [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb).

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter7
cd Code-of-Book/Chapter7
python -m unittest discover -s tests -v
```

Expected tail of the offline test output:

```text
Ran 18 tests in <n>s

OK
```

If you also want to play the [`OLMchat.mp4`](OLMchat.mp4) demo video locally, pull its LFS object from the repository root (`david-share`):

```bash
git lfs pull --include "Code-of-Book/Chapter7/OLMchat.mp4"
```

Expected: `Code-of-Book/Chapter7/OLMchat.mp4` grows from the `132`-byte pointer to `2,171,304` bytes.

### 2. Run 4-bit GPTQ quantization (`optimize-llama-2-gptq.ipynb`)

Create a dedicated Python environment (Python `3.9` matches the notebook metadata), launch Jupyter and execute Cells 1 to 22 of [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb):

```bash
pip install "transformers==4.32.1" "optimum==1.12.0" "auto-gptq==0.4.2" "accelerate==0.22.0" "safetensors>=0.3.1" --upgrade
jupyter notebook optimize-llama-2-gptq.ipynb
```

Expected artifacts and printed fields from Cells 9, 17 and 22:

```text
quantized_llama/config.json          # quantization_config.disable_exllama = false
quantized_llama/quantize_config.json # disable_exllama = false
Latency: <n>ms/token
GPU memory: <n> GB
Generated Instruction: <text>
```

For the optional TGI bonus (Cells 25 and 27), change `model="/home/ubuntu/test-gptq"` in Cell 25 to the absolute path of `quantized_llama` and run Cell 27's `curl` command from a shell (or prefix it with `!`).

### 3. Run the open-model voice chat app (`osschat-successfully.ipynb`)

1. Start an OpenAI-compatible server serving `mistral` on `http://localhost:8000/v1` (for example with vLLM).
2. In a separate Python `3.10` environment, install [`requirements.txt`](requirements.txt) and download the NLTK sentence tokenizer data:

```bash
pip install -r requirements.txt
python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab')"
jupyter notebook osschat-successfully.ipynb
```

3. Run Cells 0, 1 and 2 in order. Expected startup output from Cell 2:

```text
Running on local URL:  http://127.0.0.1:7860
Running on public URL: https://<id>.gradio.live
```

Use `Submit Text` or record microphone audio before clicking `Submit Voice`. Set `share=False` in `demo.launch(...)` if you do not want a `72`-hour public Gradio tunnel.

### If a step stops

| You see | Do |
|---|---|
| `ValueError: We expect a numpy ndarray as input, got <class 'NoneType'>` (saved in `osschat-successfully.ipynb` Cell 2) | record or upload audio in the microphone widget before clicking `Submit Voice`, or use `Submit Text` instead |
| Connection refused on `http://localhost:8000/v1` in `osschat-successfully.ipynb` Cells 0 or 2 | start an OpenAI-compatible server serving model `mistral` on port `8000` (for example vLLM) before running the notebook |
| `LookupError: Resource punkt not found` when `sent_tokenize` runs | run `python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab')"` once in the active environment |
| `AttributeError` on `voice_model.to_bettertransformer()` or `auto-gptq` build error | keep the two notebooks in isolated environments pinned to 2024 versions (`transformers==4.32.1`, `optimum==1.12.0`, `auto-gptq==0.4.2` for GPTQ; `optimum` + matching `transformers` for BetterTransformer, or remove `.to_bettertransformer()` on newer PyTorch SDPA) |
| `SyntaxError` on `curl 127.0.0.1:8080/generate` in `optimize-llama-2-gptq.ipynb` Cell 27 | add a leading `!` in Jupyter or run the `curl` command in a terminal |
| Docker in Cell 25 cannot mount `/home/ubuntu/test-gptq` | replace `model="/home/ubuntu/test-gptq"` with the absolute path to `quantized_llama` created in Cell 9 |
| Fast tokenizer error in `optimize-llama-2-gptq.ipynb` Cell 7 | keep `use_fast=False` in `AutoTokenizer.from_pretrained(model_id, use_fast=False)` during quantization |
| `OLMchat.mp4` is `132` bytes and will not play | run `git lfs pull --include "Code-of-Book/Chapter7/OLMchat.mp4"` from the repository root to fetch the `2,171,304`-byte file |
| `PermissionError` or truncated `config.json` in `optimize-llama-2-gptq.ipynb` Cell 11 on Windows | close the read handle before reopening `config.json` in write mode (Cell 11 nests `open(..., "w")` inside `open(..., "r")`) |
| Bark drops sentences after sentence `12` in long replies | fix the slice in `osschat-successfully.ipynb` Cell 2 from `model_input[BATCH_SIZE*i:min(BATCH_SIZE*(i+1), len(model_input))]` to `model_input[i:i+BATCH_SIZE]` |
