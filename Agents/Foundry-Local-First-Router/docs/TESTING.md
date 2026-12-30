# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md) · [Results](RESULTS.md) · [Models](MODELS.md)

This page says what each check of the repository proves, how answers are checked, how the numbers in the README were measured, and what has not been tested.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python only | the rules of the program: where a question goes, what happens on a failure, how an answer is checked, how a cut-off is chosen; the default cut-off and the tables on the pages are those that the saved answers give | that a model answers well; that Azure accepts a call |
| Live check | `./infra/verify.ps1` | the setup of step 2; asks the cloud model once | with the real models: the byte question is answered on the PC, the PIN puzzle in the cloud, `keep_on_device=True` calls no cloud, and an unreachable cloud ends in an error | that the cut-off fits your questions |
| Measurement | `tools/collect.py`, then `tools/calibrate.py` | the setup of step 2; the `router` and `cloud` runs cost about 2.5 and 3.5 US cents | the figures of results 2, 3, 4 and 6 on your own PC | how other kinds of questions do |
| Preview of the removal | `./infra/down.ps1 -WhatIf` | `az login` | which resource group and which folder would be deleted | that the deletion goes through |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 23 tests call no model and no service. Stand-ins take the place of the models, so the tests prove the rules and nothing about answer quality.

| Test class | Tests | What it asserts |
|---|---:|---|
| `Routing` | 5 | a score below the cut-off is answered on the PC, one at or above it in the cloud, and the other place never receives the question; a question kept on the PC reaches neither the selector nor the cloud; a failure in the cloud or on the PC is reported and not answered by the other side; an empty question is refused before any model runs |
| `SignIn` | 1 | the program fetches the cloud token while the models load, and leaves even that out with `--keep-on-device` |
| `OwnProcess` | 2 | the selector's own process is started for real, with stand-ins for PyTorch and the model package: scores come back, a question that cannot be judged and a model that cannot be loaded come back as the reason, and the process ends with the program |
| `Settings` | 1 | a missing configuration file or a misspelled setting stops the program with the name of the file or the setting |
| `AnswerCheck` | 2 | 26 answers, right and wrong, for the five rules: `12567` does not count as `2567`, and an honest refusal that mentions a year or a list is not taken for an invented answer |
| `CutOff` | 2 | each question is judged with a cut-off chosen without it, in both languages; the default cut-off is the one that the saved answers give |
| `RunningExample` | 1 | in the saved runs the byte question stays on the PC and gives 8, the PIN puzzle goes to the cloud and gives 2567, and the answer of the on-device model to the puzzle counts as wrong |
| `TwoReadings` | 2 | with two readings the score is the average over both orders of the two places; `infra/up.ps1` gives d3-lite the cut-off that belongs to its two readings |
| `Pages` | 7 | the tables of cut-offs, right answers, selectors and models on the pages show what the files in `data/` give; both languages have the same headings, tables and pictures |

## Live check

```powershell
./infra/verify.ps1
```

After the offline tests, [`tools/verify.py`](../tools/verify.py) loads d3.1-nano and the Foundry Local model and calls your deployment once:

1. The byte question, in English and in Chinese, is answered on the PC, correctly, and the cloud call counter stays at 0.
2. The PIN puzzle with `keep_on_device=True` is answered on the PC, and the counter still stays at 0. The answer itself is usually wrong; that is why the puzzle normally goes to the cloud.
3. The PIN puzzle without it goes to the cloud and comes back correct, with exactly one call.
4. The same puzzle with an address where nothing listens ends in an error. No answer is made up.

`verify.json` records each check with what was seen, and the exit code is 1 when one fails.

## How answers are checked

[`tools/grading.py`](../tools/grading.py) compares every answer with the expected one by rule; no model judges an answer. Each question names one of five rules:

| Rule | An answer is right when |
|---|---|
| `numeric` | its first or its last number is the expected one, within the tolerance |
| `exact` | it is the expected text, or contains it as a whole word; `strict` allows nothing around it |
| `list` | its comma-separated items are the expected ones, in order |
| `json` | the JSON object in it has the expected values |
| `declines` | it says that the thing does not exist or cannot be done, and does not go on to invent a result |

Known limit: a phrase list can misjudge a refusal. The answers to the refusal questions were therefore also read one by one, and the wrong decisions found that way became test cases.

## How the numbers in the README were measured

Each line is one run over all 48 questions. The files of the runs behind the README are in [`data/measured/`](../data/measured) under the same names.

```powershell
$python = "$HOME\.foundry-local-first-router\venv\Scripts\python.exe"
& $python tools/collect.py selector  --out runs/selector.jsonl
& $python tools/collect.py on-device --out runs/on_device.jsonl
& $python tools/collect.py router    --out runs/router.jsonl
& $python tools/collect.py cloud     --out runs/cloud.jsonl
& $python tools/calibrate.py --selector runs/selector.jsonl --on-device runs/on_device.jsonl
```

- **Results 2 and 3** come from `selector.jsonl` and `on_device.jsonl` through `tools/calibrate.py`; the cut-off of the puzzles from the same two runs with `--questions data/puzzles.jsonl`, saved as `selector_puzzles.jsonl` and `on_device_puzzles.jsonl`.
- **Results 4 and 6 and the cost** come from `on_device.jsonl`, `router.jsonl` and `cloud.jsonl`, which hold the answer, the time and the tokens of every question. Memory was read from Windows as the working set of the two processes together, during the router run. The CPU and memory of d3.1-nano alone were read from its own process while it was asked questions; they are in `usage.json`. Memory is the working set, which includes what is shared with other programs, and 1 GB is 1,000 MB. Task Manager shows only the private part by default and counts 1,024 MB, so its figures are smaller.
- **Time and memory** come from `router_time.jsonl`: on 30 December the same 48 questions went through the program as it is now, at high priority, so that other programs on the same machine did not slow it. Every score, every place and every right or wrong answer is the same as on 29 December. The right answers, the tokens and the cost still come from `router.jsonl`, the run of 29 December.
- **The comparison of selectors** uses the scores in `data/measured/selectors/`. To run d3-lite yourself, download it with `tools/get_selector.py --model d3-lite --to <folder>`, point `selector_path` to it and repeat the first line. kev-0.8b was asked through `DecisionSession` of the Foundry Local SDK and the Vela 3.1 models through the Python file in their own download; this repository holds their scores, not a script for them.
- **The 240 public questions** can be measured again with the commands below. `public/` holds the results: question numbers, scores and whether the answer was right, but not the text of the questions.

  ```powershell
  & $python tools/public_questions.py --out runs/public.jsonl
  & $python tools/collect.py selector  --questions runs/public.jsonl --out runs/public_selector.jsonl
  & $python tools/collect.py on-device --questions runs/public.jsonl --out runs/public_on_device.jsonl
  & $python tools/calibrate.py --questions runs/public.jsonl --selector runs/public_selector.jsonl --on-device runs/public_on_device.jsonl
  ```

- **Two readings**: add `"selector_both_orders": true` to `config.json` and run the same commands. The results are in `selectors/two-readings/` and `public/two-readings/`.
- **The figures of the laptop** come from a Surface Laptop Studio: i7-11370H with 4 cores, 32 GB of memory and an RTX A2000 Laptop GPU with 4 GB, plugged in, with everyday programs open. Every configuration ran alone in its own process, one after another. `speed.json` holds the results, and `laptop/` the score and the time of every question. How busy the PC was during the CPU runs, and how much memory was left, is under `laptop_cpu` in `summary.json`. The 48 questions also went through the whole chain on this laptop: `laptop/router.jsonl`, with the INT4 selector on the GPU and the same version of gpt-6-sol.
- **The figures for fewer CPU cores** in [MODELS.md](MODELS.md#where-the-three-models-run) come from one run each, with the program held to that many physical cores before the models were loaded. `cpu_cores.json` holds the results.
- **The figures for llama.cpp** come from its `llama-server`, build b13793, with 8 threads and a context of 8,192 tokens, asked through `/v1/systemone`. `llama_cpp/` holds the score and the time of every question. d3-nano came as the authors' own GGUF file; d3-lite was converted with llama.cpp's `convert_hf_to_gguf.py`.
- **The figures** of all of these are collected in [`summary.json`](../data/measured/summary.json).

d3.1-nano gave exactly the same 48 scores when the run was repeated. The runs of 29 December used Transformers 5.17.0 and huggingface_hub 1.33.0. `requirements.txt` installs 5.25.0 and 2.8.0 instead, because Transformers before 5.25.0 has a [security advisory](https://github.com/advisories/GHSA-p9cj-vqc4-6qf6) about its `serve` command, which this program does not use; with the newer versions d3.1-nano and d3-lite again gave exactly the same scores.

## What has not been tested

- AMD GPUs, NPUs, Windows on Arm, macOS and Linux.
- Several questions at the same time, long documents, and conversations: every question is judged and answered on its own.
- Languages other than English and Chinese.
- Deleting the Azure resources with `infra/down.ps1`: only its preview, `-WhatIf`, was run. Removing the folder on the PC with `-RemoveLocal` was run and works.
