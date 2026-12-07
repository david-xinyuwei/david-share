# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page says what each check in `Code-of-Book/Chapter7` proves, how to run the offline test suite, what each test class asserts, and what is not tested offline.

## The three checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | both notebooks are valid nbformat 4.2 JSON; Python code cells pass `ast.parse` (skipping `%`/`!` magics, shell continuations and Cell 27's bare `curl`); extracted pure helpers (`generate_helper` and `split_sentence_into_chunks`) execute as expected; saved outputs in `osschat-successfully.ipynb` match the recorded Mistral response, Gradio startup, `ValueError` traceback, 3 Bark synthesis logs and shutdown; `OLMchat.mp4` matches its Git LFS pointer (`2,171,304` bytes, SHA-256) or pulled binary; `requirements.txt` lists all 8 packages; every number reported in `README.md` and `README-CN.md` matches its source file | that 2024 package pins install on current CUDA toolchains, that GPTQ quantization reproduces comment latency/memory, or that `OLMchat.mp4` plays |
| Live 4-bit GPTQ notebook | Run `optimize-llama-2-gptq.ipynb` Cells 1 to 22 | NVIDIA GPU with CUDA (FP16 baseline recorded at `12.62 GB`), isolated Python `3.9` env with Cell 1 pins, Hugging Face access | end-to-end 4-bit GPTQ quantization of `philschmid/llama-2-7b-instruction-generator`, `quantized_llama` export and live memory/latency measurement | not run offline and has `0` saved cell outputs in the repository |
| Live voice chat notebook | Run `osschat-successfully.ipynb` Cells 0 to 2 | NVIDIA GPU with CUDA, local `mistral` OpenAI-compatible server on port `8000`, isolated Python `3.10` env with `requirements.txt` and NLTK `punkt` data | live Whisper large-v2 ASR, local `mistral` completion, Bark TTS and Gradio web UI on port `7860` | not run offline (only the 2 April 2024 UTC saved outputs in the notebook are verified) |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 18 tests run with no GPU, no network access, no LFS binary download and no third-party packages installed.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestCompanionFilesAndLfs` | 4 | all required project files exist and are non-empty; `OLMchat.mp4` either matches the pinned `132`-byte Git LFS pointer (`size 2171304`, `oid sha256:357ce425...`) or, after `git lfs pull`, has exact size `2,171,304` bytes and matching SHA-256; `requirements.txt` contains exactly 8 unique packages (`IPython`, `gradio`, `nltk`, `numpy`, `openai`, `optimum`, `torch`, `transformers`); every package in `requirements.txt` aligns with imports or `to_bettertransformer()` across the notebooks |
| `TestGptqNotebookStructureAndSyntax` | 4 | `optimize-llama-2-gptq.ipynb` is valid nbformat 4.2 JSON (`Python 3.9.16`, `30` cells: `14` code, `16` markdown, `0` saved outputs, all `execution_count` `None`); all Python code cells pass `ast.parse` once `!`/`%` magics and continuations are stripped and Cell 27 is verified as a bare `curl` command; Cell 1 pins `transformers==4.32.1`, `optimum==1.12.0`, `auto-gptq==0.4.2`, `accelerate==0.22.0`, `safetensors>=0.3.1` and quantization/TGI cells hold `wikitext2`, `bits=4`, `model_seqlen=4096`, `quantized_llama`, `disable_exllama = False`, `text-generation-inference:1.0.3`, `1562`, `4096`; extracted `generate_helper` runs `5` `"Warm up"` calls and formats `ms/token`, and Cell 17/22/28 comments and prose hold `37.49ms/token`, `12.62 GB`, `36.0ms/token`, `3.83 GB` and `22.942983ms` |
| `TestOsschatNotebookStructureAndPureLogic` | 4 | `osschat-successfully.ipynb` is valid nbformat 4.2 JSON (`3` code cells, `0` markdown, `3` cells with saved outputs, `execution_count` `[1, 3, 5]`); all `3` code cells pass `ast.parse` directly and define `split_sentence_into_chunks`, `transcribe_and_query_llm_voice`, `transcribe_and_query_llm_text`, `WORDS_PER_CHUNK = 25`, `sample_rate = 48000` and `voice_preset = "v2/en_speaker_9"`; extracted `split_sentence_into_chunks` preserves short inputs and splits long inputs by word count; pipeline code wires `http://localhost:8000/v1`, `mistral`, `openai/whisper-large-v2`, `suno/bark`, `to_bettertransformer()`, `BATCH_SIZE = 12`, `0.25` s silence and `demo.launch(ssl_verify=False, share=True, debug=True)` |
| `TestOsschatSavedOutputs` | 3 | Cell 0 saved stdout records `model='mistral'`, `finish_reason='stop'`, `Sydney, Australia`, `created=1712061118` (2 April 2024 UTC), `prompt_tokens=65`, `completion_tokens=38`, `total_tokens=103`; Cell 1 saved stderr records the special-tokens advisory without errors; Cell 2 holds `6` outputs recording Python `3.10` env path, `http://127.0.0.1:7860`, `https://77c505f3a238ad775b.gradio.live`, `72 hours`, `1` empty-audio `ValueError`, `3` Bark generation logs (`eos_token_id:10000`, `float64` to `16-bit int`) and keyboard-interrupt shutdown |
| `TestEvidenceNumberParity` | 3 | every count, configuration value, comment figure and saved output number extracted dynamically from the notebooks, `OLMchat.mp4` pointer and `requirements.txt` appears in `README.md` (`## Results`) and `README-CN.md` (`## 实现效果`); both README pages name the book, Chapter 7, `0` saved outputs for the GPTQ notebook and `3` saved outputs for the voice chat notebook |

## What is not tested offline

- **Package installation and GPU execution.** Installing the 2024-era pins (`auto-gptq==0.4.2`, `transformers==4.32.1`, `optimum==1.12.0`) and loading Llama 2 7B, Whisper large-v2 and Bark on CUDA GPUs are not run offline.
- **GPTQ quantization accuracy and speed.** Because `optimize-llama-2-gptq.ipynb` has `0` saved cell outputs, the `12.62 GB`, `3.83 GB`, `37.49 ms/token`, `36.0 ms/token` and `22.942983 ms/token` figures are checked only against the notebook's comments and markdown text, not re-measured on hardware.
- **Demo video playback.** Only the Git LFS pointer (or file size and SHA-256 if pulled) of `OLMchat.mp4` is checked; video frames, audio and duration are not decoded.
