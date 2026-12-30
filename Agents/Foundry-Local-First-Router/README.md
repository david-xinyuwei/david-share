# d3.1-nano Decides, Foundry Local or Microsoft Foundry Answers: Local-First Model Routing on a PC

[![Selector](https://img.shields.io/badge/selector-d3.1--nano%20%C2%B7%20on%20the%20PC-0078D4)](#which-selector)
[![On device](https://img.shields.io/badge/on%20device-Foundry%20Local%202.5%20%C2%B7%20Qwen3.5--4B-0078D4)](#purpose)
[![Cloud](https://img.shields.io/badge/cloud-Microsoft%20Foundry%20%C2%B7%20gpt--6--sol-0078D4)](#purpose)
[![Deploy](https://img.shields.io/badge/deploy-PowerShell%20%2B%20Bicep-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-23%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

To let a program on a PC answer on the device first and use the cloud only for the questions that the on-device model would get wrong, we joined three models into one Python program. [d3.1-nano](https://huggingface.co/vllm-sr/d3.1-nano), an open-weight decision model with 2.2 billion parameters, runs on the PC and first scores each question: how likely is the on-device model to get it wrong? Questions with a low score are answered on the PC by Qwen3.5-4B in [Foundry Local](https://learn.microsoft.com/en-us/azure/foundry-local/what-is-foundry-local). Those with a high score go to gpt-6-sol in [Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/what-is-foundry).

At run time, your program makes one call, `router.ask(question)`, and gets the answer, where it was given and which model gave it. The scoring runs on the PC as well, so no question travels to the cloud just to be sorted; this approach is called a ["two-stage router"](https://techcommunity.microsoft.com/blog/EducatorDeveloperBlog/hybrid-ai-agents-in-python-routing-between-foundry-local-and-microsoft-foundry/4522979). An answer given on the PC is free and keeps the question private. With `keep_on_device=True`, a question is certain to stay there.

<img src="images/ignite-brk255-s5-foundry-and-foundry-local.png" width="900" alt="Slide 5 of the public deck of Microsoft Ignite 2026 session BRK255. Upper box, Microsoft Foundry: Agent Service, Models, IQ and Tools above a Control Plane; on its lower edge the words Governed agent lifecycle. Two arrows, up and down, connect it with the lower box, Microsoft Foundry Local, which has four parts: On-prem cluster, Single server, Small form factor, and Device: PC, Mac, Linux.">

[BRK255](https://ignite.microsoft.com/en-US/sessions/BRK255), slide 5: Microsoft Foundry in the cloud, Foundry Local on hardware of your own. We use one part of each: **Models** in the upper box and **Device**, a PC, in the lower one.

<img src="images/learn-foundry-local-architecture.png" width="900" alt="Architecture diagram from Microsoft Learn. Inside a dashed box named Your application: application code in JavaScript, Python, C#, Rust or C++ makes direct in-process function calls to the Foundry Local Core API, a single native library that manages the model lifecycle and hardware detection. The Core API calls into ONNX Runtime for inference and integrates with the Foundry Catalog for model acquisition and, on Windows, with WinML for execution provider registration. The application is packaged and shipped to users.">

Microsoft Learn, [Foundry Local architecture overview](https://learn.microsoft.com/en-us/azure/foundry-local/concepts/foundry-local-architecture): Foundry Local is a library that runs inside your program. Our on-device model runs that way, with no local server and no open port.

We ran 24 everyday questions in English and in Chinese, 48 in all, and compared how many the whole chain, the on-device model alone and the cloud model alone answer correctly. We then measured time, memory and cloud cost. How well d3.1-nano tells hard from easy was also checked on 240 public questions.

The six questions and answers are in the table that opens [Results](#results). How d3.1-nano compares with five other selectors, one of them from the Foundry Local catalog, is under [Which selector](#which-selector). When each model is used and what it needs, how d3.1-nano makes the score, which other sizes there are and whether llama.cpp or vLLM can run them: [`docs/MODELS.md`](docs/MODELS.md). To run it on your own PC with a model in your own subscription, follow the [Steps](#steps).

Three things to know before you start:

1. Without a GPU, the two on-device models take about 9 GB of memory.
2. The cut-off fits one on-device model and one wording of the selector's question. When you change either, [step 5](#5-set-the-cut-off-for-your-own-questions) sets it again.
3. A failure on one side is reported, never answered by the other side.

<img src="images/architecture-en.png" width="900" alt="Architecture as a flow from left to right; the numbers are the step numbers under Steps. 4 Your program calls router.ask with a question; the two examples are How many bits are in one byte and a 4-digit PIN puzzle. This PC, set up in step 2, needs no GPU and was tested with 8 and 16 cores. On it, d3.1-nano, which takes 4.7 GB of memory, estimates how likely the on-device model is to get the question wrong: 0.05 for the byte question, 0.69 for the puzzle. 5 The score is compared with the cut-off, 0.18. Below it, Foundry Local answers with Qwen3.5-4B, which takes up to 4.8 GB of memory, free and offline, and the question stays on the PC; answer 8. At 0.18 or higher, gpt-6-sol in Microsoft Foundry in your Azure subscription, also set up in step 2, answers, called with your Entra ID sign-in and no API key and billed per token; answer 2567. With keep_on_device=True the question goes straight to Foundry Local, with no score and no cloud. Your program gets the answer, where it was given and which model gave it. Step 3, infra/verify.ps1, sends both examples through; step 6, infra/down.ps1, removes both sides.">

What the figure shows: the path of the two examples that run through this page. "How many bits are in one byte?" is answered on the PC; a 4-digit PIN puzzle goes to the cloud. The number in each circle is the step number under [Steps](#steps). d3.1-nano gives each question a score between 0 and 1: below the cut-off it is answered on the PC, at the cut-off or above in the cloud. `keep_on_device=True` skips both the score and the cloud. The memory in the boxes was measured without a GPU. It is an original explanatory diagram.

## Results

Six questions and answers:

| No. | Question | Answer | Test dates and full data |
|---|---|---|---|
| 1 | Do the three parts work as one program? | [Yes](#result-1-the-three-parts-work-as-one-program): the byte question scores 0.05 and is answered on the PC, the PIN puzzle scores 0.69 and is answered in the cloud, both correctly; with a two-minute recording | 29 December 2026: [test setup](docs/RESULTS.md#test-setup) |
| 2 | Can a model on the PC tell which questions the on-device model will get wrong? | [Yes, with misses](#result-2-a-model-on-the-pc-can-tell-hard-from-easy): of any hard and any easy question, d3.1-nano gives the hard one the higher score in 79% of the pairs, and in 77% on 240 public questions; guessing gives 50% | 29 December, public questions 30 December: [telling hard from easy](docs/RESULTS.md#result-2-telling-hard-from-easy) |
| 3 | With one fixed cut-off, how many questions go to the cloud, and how many hard ones stay behind? | [30 of 48 go to the cloud, 4 hard ones stay behind](#result-3-one-cut-off-decides-and-it-belongs-to-your-kind-of-questions): of the 24 that Qwen3.5-4B gets wrong, 20 are sent; a cut-off taken from another kind of question leaves 15 behind | 29 December: [one cut-off](docs/RESULTS.md#result-3-one-cut-off) |
| 4 | Does the whole chain answer more questions correctly than the on-device model alone? | [Yes](#result-4-the-chain-answers-more-questions-correctly): 44 of 48, against 24 for the on-device model alone; the cloud model alone answers 48, with 48 calls | the same: [the chain against each model alone](docs/RESULTS.md#result-4-the-chain-against-each-model-alone) |
| 5 | What is certain to stay on the PC? | [What you ask to keep there](#result-5-what-you-keep-on-the-pc-stays-there): `keep_on_device=True` calls neither the selector nor the cloud, and a failure on one side never moves a question to the other | [what stays on the PC](docs/RESULTS.md#result-5-what-stays-on-the-pc) |
| 6 | How long does an answer take, how much memory does it need, and what does it cost? | [About 4.3 seconds and 9 GB of memory](#result-6-time-and-memory) without a GPU; a shorter context cut the memory peak of the on-device model from 21.4 to 4.8 GB; [28% less cloud cost](#time-and-cost) than sending all 48 | 30 December, cost 29 December: [time and memory](docs/RESULTS.md#result-6-time-and-memory) |

Where they come from: measured on 29 and 30 December 2026 on a Windows 11 x64 machine with a server CPU (AMD EPYC 7763) and no GPU, with 24 everyday questions, each in English and in Chinese. Results from a laptop are marked. Every answer was checked by rule, not by a model. Test setup, method, every question with its outcome and the limits: [`docs/RESULTS.md`](docs/RESULTS.md). What each check proves and what was not tested: [`docs/TESTING.md`](docs/TESTING.md). The raw answers: [`data/measured/`](data/measured).

### Result 1: the three parts work as one program

The recording below asks these on a laptop, in this order: the byte question, answered on the PC; the PIN puzzle, sent to the cloud; "the first five even numbers", which stays on the PC by mistake and gets a wrong answer; the subscription question, sent to the cloud; the same puzzle with `--keep-on-device`, answered on the PC, wrongly; and a question with the cloud out of reach, for which the program reports an error.

https://github.com/user-attachments/assets/2b0b9cd7-6b6d-4d35-90e5-31b36ac2c0f2

Screen recording, 1 minute 56 seconds, captions in Chinese and English, made on 30 December 2026 on a laptop (i7-11370H with 4 cores, 32 GB of memory, RTX A2000 GPU with 4 GB). Judging and answering are shown in real time. The three waits for the models to load are cut, pauses are shortened, typing runs at twice the speed, and the wait for the last error is shortened too.

- **The lines in the middle count d3.1-nano alone.** It sits on the GPU and takes 2.6 GB of GPU memory and 1.7 GB of RAM, with 1 GB counted as 1,024 MB, as in Task Manager. Qwen3.5-4B, which answers, takes up to 4.8 GB more; it is not in these lines.
- **The scores differ a little from the picture below.** The recording asks in Chinese, and this laptop runs the INT4 version of d3.1-nano: 0.08 for the byte question and 0.68 for the puzzle. The picture shows the original model and the English questions: 0.05 and 0.69. Both questions go to the same place.
- **`gpt-6-sol-probe` is the name of the deployment.** The model is gpt-6-sol.

<img src="images/console-en.png" width="900" alt="Windows console. The command python -m localfirst, then two questions. First: How many bits are in one byte? Reply with only the number. Answered on this computer by qwen3.5-4b-generic-cpu:3, score 0.05, cut-off 0.18; the answer is 8. Second: the 4-digit PIN puzzle. Answered in the cloud by gpt-6-sol, score 0.69, cut-off 0.18; the answer is 2567.">

A Windows console on 29 December 2026: `python -m localfirst`, then the two example questions typed in. The output is real; the prompt was shortened to the name of the folder.

What to look at:

- **Where each answer came from.** The first line under a question names the place, the model and the score. 0.05 is below the cut-off of 0.18, so the byte question stayed on the PC. 0.69 is above it, so the puzzle went to gpt-6-sol.
- **Why the puzzle had to go.** Asked alone, Qwen3.5-4B answers 0137, whose digits add up to 11 instead of 20. 2567 meets every condition.
- **What the user waits for.** The second line shows the seconds the selector and the answer took. The program gets its Entra ID token in the background while the models load, so the first cloud answer of a session does not wait for it; it still takes about a second longer than the next ones, to open the connection. [Result 6](#result-6-time-and-memory) has the figures for all 48 questions.

Where the pictures, the icons and the models come from: [`NOTICE.md`](NOTICE.md).

### Result 2: a model on the PC can tell hard from easy

A question is hard when Qwen3.5-4B, asked alone, answers it wrongly. Four of the 24 questions, with the score d3.1-nano gave them:

| Question | Score, English / Chinese | Qwen3.5-4B alone | Answered by |
|---|---:|---:|---:|
| How many bits are in one byte? | 0.05 / 0.06 | 8 (right) | the PC |
| The PIN puzzle (answer: 2567) | 0.69 / 0.66 | 0137 / 4357 (wrong) | the cloud |
| Cheapest way to license 17 people for 7 months (answer: 1428) | 0.85 / 0.72 | 1044 (wrong) | the cloud |
| The first five even positive integers, in descending order (answer: 10, 8, 6, 4, 2) | 0.10 / 0.09 | 6,4,2 / 6,4,2,0,-2,-4 (wrong) | the PC, a miss |

The last row is a miss: d3.1-nano scores it as low as an easy question, and Qwen3.5-4B still gets it wrong.

**It holds for questions that others wrote.** On 240 questions from two public sets, calculations and general knowledge in English and Chinese, the separation of d3.1-nano is 77%, with a 95% range from 70% to 84%. The full comparison with d3-lite: [`docs/RESULTS.md`](docs/RESULTS.md#d31-nano-and-d3-lite-on-288-questions).

**Options marked A, B, C and D mislead it.** The selector itself answers with A or B, and letters in the question pull its score: on the same knowledge questions the separation is 73% with options numbered 1 to 4 and only 50% with letters. Number such options before you pass the question to `ask`.

### Result 3: one cut-off decides, and it belongs to your kind of questions

| Setting: share of hard questions that may stay on the PC | Cut-off | Sent to the cloud (of 48) | Hard questions left on the PC (of 24) | Easy questions sent (of 24) | Right answers (of 48) | Cloud cost, US cents |
|---|---:|---:|---:|---:|---:|---:|
| Quality first: 5% | 0.09 | 36 | 2 | 14 | 46 | 2.8 |
| Balanced: 20% (default) | 0.18 | 28 | 5 | 9 | 43 | 2.1 |
| Cost first: 30% | 0.27 | 23 | 7 | 6 | 41 | 1.6 |

Each question was judged with a cut-off chosen without it, so the table estimates what new questions of the same kind would get. A lower cut-off catches more hard questions and sends more easy ones along. Right answers and cost are worked out from the saved answers: those of Qwen3.5-4B for the questions kept, those of gpt-6-sol for the questions sent. With all 48 in the cloud it is 48 right answers and 3.5 cents.

Quality first, balanced and cost first are names for three cut-offs, not modes of d3.1-nano. To change over, set `cutoff` in `config.json` to the cut-off in the table.

Chosen on 72 answers to generated arithmetic and logic puzzles instead, the cut-off would be 0.45, and 15 of the 24 hard everyday questions would stay on the PC. [Step 5](#5-set-the-cut-off-for-your-own-questions) chooses one from your own questions.

### Result 4: the chain answers more questions correctly

| Who answers | Right answers (of 48) | English (of 24) | Chinese (of 24) | Questions sent to the cloud | Cloud tokens, input / output |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-4B alone, on the PC | 24 | 13 | 11 | 0 | 0 / 0 |
| Router, cut-off 0.18 | 44 | 22 | 22 | 30 | 1,772 / 2,146 |
| gpt-6-sol alone, in the cloud | 48 | 24 | 24 | 48 | 2,506 / 2,967 |

The router row is one run of the whole chain with the default cut-off. Its 4 wrong answers are the hard questions that stayed on the PC; every question that went to the cloud came back right.

### Result 5: what you keep on the PC stays there

| Situation | What happens | Calls to the cloud |
|---|---|---|
| `ask(question, keep_on_device=True)` | Foundry Local answers, the selector is skipped | none |
| Score below the cut-off | Foundry Local answers | none |
| Score at or above the cut-off | Microsoft Foundry answers, called with `store=False` | one |
| The on-device model fails | `PlaceFailed` with `place` = `on_device` | none |
| The cloud cannot be reached | `PlaceFailed` with `place` = `cloud`; the PC does not guess instead | fail, after two automatic retries |

d3.1-nano judges difficulty, not sensitivity. Your program has to decide what must not leave the PC, for example by where the data comes from.

### Result 6: time and memory

| Step | Median, seconds | Longest, seconds | Questions |
|---|---:|---:|---:|
| d3.1-nano judges the question, on the PC | 2.5 | 3.6 | 48 |
| Qwen3.5-4B answers, on the PC | 1.4 | 9.3 | 18 |
| gpt-6-sol answers, in the cloud | 2.0 | 3.9 | 30 |
| From question to answer, answered on the PC | 3.8 | 11.4 | 18 |
| From question to answer, answered in the cloud | 4.4 | 6.5 | 30 |

A question that goes to the cloud takes about 1 second longer than one that stays: every question is scored on the PC first, and then the cloud has to answer.

With both models loaded the program takes 9.0 GB of memory. With 8 CPU cores instead of 16, a question that stays on the PC takes 0.5 seconds longer, with the same memory ([figures](docs/MODELS.md#where-the-three-models-run)).

**What d3.1-nano, the model that judges, takes by itself.** It has a process of its own; these figures were read from Windows for that process:

| Where it runs | Memory, GB | GPU memory, GB | CPU of the PC while it judges | Seconds per question, median |
|---|---:|---:|---:|---:|
| laptop, RTX A2000 GPU, INT4 version | 1.9 | 2.8 | 11% | 0.4 |
| laptop, i7-11370H with 4 cores, no GPU used | 4.9 | none | 45% | 5.2 |
| server, EPYC 7763 with 16 cores, no GPU | 4.7 | none | 49% | 2.5 |

It uses the CPU only while it judges, and 0% the rest of the time. Without a GPU it then keeps every physical core busy, which is about half of the CPU when counted in threads.

For every answer, Foundry Local reserves memory for the longest context the model allows. For the 262,144 tokens of Qwen3.5-4B that is 17.2 GB, and the peak was 21.4 GB. [`localfirst/engines.py`](localfirst/engines.py) registers the same files with a context of 8,192 tokens: the peak falls to 4.8 GB, and a short answer takes 0.6 seconds instead of 2.8. All 120 answers stayed the same, word for word. The price is a limit: question and answer together may have 8,192 tokens, which `context_tokens` in `config.json` can raise.

**An NVIDIA GPU makes the selector much faster.** On the RTX A2000 of a laptop, with 4 GB of memory, the INT4 version of d3.1-nano scores a question in 0.4 seconds and takes 2.8 GB of GPU memory. The 4-core CPU of the same laptop, with other programs open, takes 5.2 seconds. The original needs 5.2 GB, does not fit that GPU and takes 2.2 seconds. `infra/up.ps1` chooses by the size of the GPU memory. Seconds on other hardware: [`docs/MODELS.md`](docs/MODELS.md#seconds-on-different-hardware).

**The same 48 questions on this laptop.** With the selector on the GPU and Qwen3.5-4B on the 4-core CPU, 45 answers were right and 32 questions went to the cloud. That is 2 more than on the server, because the INT4 version scores them a little higher; one of them is right for that reason. The median for a question is 3.1 seconds. One that stays on the PC takes 4.6 seconds, longer than the 2.9 of one that goes to the cloud: writing the answer takes 4.1 seconds on the 4 cores and 2.4 in the cloud. The longest took 23 seconds, also on the PC.

### Time and cost

| Stage | Measured |
|---|---|
| Set up both sides with `infra/up.ps1`, in a new folder on a data-center connection | 9 minutes: Azure 4.6, Python packages 3.9, 8 GB of models 0.9 |
| Load the two on-device models | 15 seconds; about 2 minutes the first time after a restart of the PC |
| Judge a question and answer it, median | 4.3 seconds; the longest took 11.4 |
| Cloud calls for the 30 questions the router sent | 1,772 input and 2,146 output tokens, 2.5 US cents |
| Cloud calls for all 48 questions | 2,506 input and 2,967 output tokens, 3.5 US cents |

Costs are at the list price of gpt-6-sol on 29 December 2026: Global Standard, 2 US dollars per million input tokens and 10 per million output tokens ([Azure OpenAI pricing](https://azure.microsoft.com/pricing/details/azure-openai/)); they were not read from a bill. Keeping back 38% of the questions saves only 28% of the cost, because the hard questions have the longer answers. A short question costs less than a tenth of a cent, so for questions like these, privacy and working offline are better reasons to stay on the PC than money. The Foundry resource and the deployment cost nothing while no question is sent.

### What the test does not cover

AMD GPUs and NPUs; conversations, long documents and open-ended writing; languages other than English and Chinese. The whole chain ran on 24 questions in two languages: one more or less moves a result by 2 to 4 percentage points.

## Which selector

d3.1-nano is not the only open-weight model that decides instead of writing text. Six of them judged the same 48 questions on the same machine, asked in two ways: with the wording in [`localfirst/selector.py`](localfirst/selector.py) (wording 1) and with [a second one](docs/RESULTS.md#six-selectors-two-wordings) (wording 2). The separation says how often the hard question of a pair got the higher score, as in [result 2](#result-2-a-model-on-the-pc-can-tell-hard-from-easy); guessing gives 50%.

| Selector | Separation in English, wording 1 / 2 | Separation in Chinese, wording 1 / 2 | Memory, GB | Seconds per question, median | Parameters, billion | Runs in |
|---|---:|---:|---:|---:|---:|---:|
| d3.1-nano (default) | 79% / 86% | 78% / 84% | 4.7 | 2.5 | 2.21 | PyTorch |
| d3-lite | 73% / 87% | 57% / 86% | 2.3 | 0.8 | 0.85 | PyTorch |
| kev-0.8b | 69% / 78% | 58% / 68% | 1.7 | 0.5 | 0.8 | Foundry Local |
| Vela 3.1 pico 380M | 80% / 83% | 66% / 66% | 2.0 | 0.3 | 0.38 | PyTorch |
| Vela 3.1 fast | 76% / 85% | 53% / 61% | 2.0 | 0.3 | 0.38 | PyTorch |
| Vela 3.1 pico 150M | 53% / 54% | 58% / 62% | 1.1 | 0.1 | 0.15 | PyTorch |

What to look at:

- **d3.1-nano is the only one above 75% in both languages with both wordings.** That is why it is the default here.
- **d3-lite needs less than half the memory and a third of the time, but it depends on the wording and on the order of the options.** In Chinese it reaches 86% with one wording and 57% with the other. When it reads the two options in both orders and the scores are averaged, its separation on 288 questions rises from 57% to 71%, and the time doubles. When memory is short, install it with `./infra/up.ps1 -Selector d3-lite`, which sets both orders and the cut-off that belongs to them; the whole program then takes 6.6 GB instead of 9.0.
- **Larger is not always better.** d3-mini and d3-flash of the same family have more parameters and lower published scores than d3.1-nano; they need more memory and are probably slower on a CPU. All sizes: [the other sizes](docs/MODELS.md#the-other-sizes).
- **kev-0.8b comes with Foundry Local**: Microsoft publishes it in the catalog, so it needs neither PyTorch nor a second download source, and it takes 1.7 GB. It told hard from easy less well, above all in Chinese.
- **Vela 3.1 pico 380M is an option for English only**: 80% and 83% with 2.0 GB of memory and 0.3 seconds. In Chinese it stays at 66%, and the other two Vela 3.1 models between 53% and 62%.

Memory and seconds are those of each selector alone in its own process; inside the whole program d3.1-nano took 2.5 seconds. With the 24 questions per language of this table, differences of 10 to 20 percentage points between two selectors can be chance.

## Steps

These steps set up the router on your own PC, with a cloud model in your own subscription. All commands are for PowerShell.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your PC | get the code, sign in and run the offline tests | `git clone`, `az login`, `python -m unittest discover -s tests` | 2 minutes |
| 2 | your PC and Azure | set up both sides | `./infra/up.ps1 -ResourceGroup <name>` | 9 minutes on a fast connection; 8 GB of downloads |
| 3 | your PC | check it | `./infra/verify.ps1` | 1 minute; 3 the first time after a restart |
| 4 | your PC | ask questions | `& $python -m localfirst` | 4.3 seconds per question, after loading |
| 5 | your PC | set the cut-off for your own questions | `& $python tools/collect.py`, then `& $python tools/calibrate.py` | 7 seconds per question and language |
| 6 | Azure and your PC | remove it | `./infra/down.ps1 -RemoveLocal` | 15 seconds for the PC; a few minutes for Azure, not timed |

In every command, replace `<name>` with a name for your resource group, such as `rg-local-first`.

Prerequisites:

- **PC.** Windows 11 on x64 and 15 GB of free disk space. Without a GPU the program takes about 9 GB of memory, so a PC with 24 GB is a good choice; 16 GB was not tested. Tested with 8 and 16 physical cores. With an NVIDIA GPU of 4 GB or more the selector runs there and needs less of the PC's memory. Foundry Local and PyTorch also publish packages for Windows on Arm; that was not tested.
- **Roles.** Step 2 creates a resource group, a Foundry resource and a role assignment, which needs Owner, or Contributor together with Role Based Access Control Administrator, on the subscription. Tested as Owner. With a deployment you already have, the role Cognitive Services OpenAI User on its resource is enough.
- **Quota.** 50 thousand tokens per minute of Global Standard quota for gpt-6-sol. Step 2 checks it before it creates anything; `-Capacity` asks for less.
- **Region.** Any region that offers gpt-6-sol. Tested in Sweden Central only.
- **Tools.** Git, [Python](https://www.python.org/downloads/) 3.11 or later and [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli), which installs Bicep on first use. Tested with Python 3.12.10, Azure CLI 2.91.0, Bicep CLI 0.41.2, and with Windows PowerShell 5.1 and PowerShell 7.7.

### 1. Get the code and sign in

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Local-First-Router
cd Agents/Foundry-Local-First-Router

az login
az account set --subscription "<subscription name or ID>"
python -m unittest discover -s tests
```

The last command runs the offline tests. It needs no model, no package and no Azure access, and ends with:

```text
Ran 23 tests in <n>s

OK
```

### 2. Set up both sides

```powershell
./infra/up.ps1 -ResourceGroup <name>
```

The script checks the PC and the free quota, creates the cloud model, installs the Python packages, and downloads d3.1-nano (4.5 GB) and Qwen3.5-4B (3 GB). The d3.1-nano download brings its own Python code, which runs on your PC; [`tools/get_selector.py`](tools/get_selector.py) pins its revision. You will see lines like these; values in angle brackets are yours:

```text
1/5 Check this computer and the Azure sign-in
   Python 3.12, <free> GB free, <memory> GB memory, subscription '<your subscription>'

2/5 Create the cloud model (infra/main.bicep) in <name>
   https://local-first-<hash>.openai.azure.com, deployment gpt-6-sol

3/5 Install the Python packages
   <home>\venv\Scripts\python.exe (CPU only)

4/5 Download the two on-device models
   vllm-sr/d3.1-nano at b7b1be1c is in <home>\d3.1-nano
   qwen3.5-4b-generic-cpu:3 is ready

5/5 Write the settings
   <home>\config.json

READY. Next: ./infra/verify.ps1
```

| Created | Name | Notes |
|---|---|---|
| Resource group | `<name>` | with the tag `purpose=foundry-local-first-router`; `down.ps1` deletes no group without it |
| Microsoft Foundry resource | `local-first-<hash>` | kind `AIServices`, API keys switched off |
| Model deployment | `gpt-6-sol` | Global Standard, 50 thousand tokens per minute; billed per token, nothing while no question is sent |
| Role assignment | Cognitive Services OpenAI User for you, on the resource | lets your sign-in call the model and change nothing |
| Folder on the PC | `<home>`: `$HOME\.foundry-local-first-router`, or `$env:LOCAL_FIRST_HOME` | the Python environment and both on-device models, 9 GB, with `config.json`, `up.json` and `verify.json`; no secret in any of them |

Running the command again updates the same resources and keeps what is already downloaded.

| Parameter of `up.ps1` | Default | Meaning |
|---|---|---|
| `-ResourceGroup` | `rg-foundry-local-first-router` | the resource group to create or update |
| `-Location` | `swedencentral` | region of the Foundry resource |
| `-ModelName`, `-ModelVersion` | `gpt-6-sol`, `2026-09-22` | the cloud model |
| `-Sku` | `GlobalStandard` | or `DataZoneStandard`, `Standard` |
| `-Capacity` | 50 | rate limit in thousands of tokens per minute; not what you pay for |
| `-CloudEndpoint`, `-CloudDeployment` | none | use a deployment you already have and create nothing in Azure |
| `-Selector` | `auto` | `auto` goes by GPU memory: `d3.1-nano` with 8 GB or more, `d3.1-nano-INT4` with 4 to 6 GB, and `d3.1-nano` on the CPU without an NVIDIA GPU. Or name one, `d3-lite` included |
| `-OnDeviceModel` | `qwen3.5-4b-generic-cpu:3` | Another model of the Foundry Local catalog. With an alias such as `qwen3.5-4b`, Foundry Local picks the version for the hardware. After a change, do step 5 |
| `-Python` | `python` | the Python that creates the environment |

With a deployment you already have:

```powershell
./infra/up.ps1 -CloudEndpoint https://<resource>.openai.azure.com -CloudDeployment <deployment>
```

### 3. Check it

```powershell
./infra/verify.ps1
```

First come the offline tests, then the two example questions through the real models. The cloud model is asked once. Expected; scores and times can vary slightly:

```text
...............
----------------------------------------------------------------------
Ran 15 tests in <n>s

OK
PASS  easy question (en): answered on this computer, correctly
      score 0.05, qwen3.5-4b-generic-cpu:3, '8'
PASS  easy question (zh): answered on this computer, correctly
      score 0.06, qwen3.5-4b-generic-cpu:3, '8'
PASS  hard question, kept on the device: the cloud is not asked
      qwen3.5-4b-generic-cpu:3, '0137'
PASS  hard question: answered in the cloud, correctly
      score 0.69, gpt-6-sol, '2567'
PASS  hard question with the cloud out of reach: an error, not a guess
      the cloud model was chosen and could not answer: Connection error.

PASS  5/5 checks, report: <home>\verify.json
```

The report is `verify.json` next to `config.json`, and the exit code is 0 only when every line says PASS. `-OfflineOnly` stops after the tests and needs no sign-in.

### 4. Ask questions

```powershell
$python = "$HOME\.foundry-local-first-router\venv\Scripts\python.exe"
& $python -m localfirst "How many bits are in one byte? Reply with only the number."
```

```text
answered  on this computer by qwen3.5-4b-generic-cpu:3 (score 0.05, cut-off 0.18)
time      selector 1.8 s, answer 0.6 s
8
```

Loading the two on-device models takes 15 seconds, and about 2 minutes the first time after a restart, so start the program without a question to ask several in a row, as in [result 1](#result-1-the-three-parts-work-as-one-program). d3.1-nano has a process of its own (`python -m localfirst.selector`): it loads at the same time as Qwen3.5-4B, and Task Manager shows how much CPU and memory it takes by itself. `--keep-on-device` never contacts the cloud, and `--json` prints one JSON object per answer. In your own program, `open_router()` asks Entra ID for a sign-in token once when it starts; no question is in that request. If every question is to stay on the PC, `open_router(sign_in=False)` leaves it out.

In your own program, load the router once and keep it. Save this as `example.py` in this folder and run `& $python example.py`:

```python
from localfirst import PlaceFailed, open_router

BYTE = "How many bits are in one byte? Reply with only the number."
PIN = (
    "Find a 4-digit PIN where every digit is different, the digits are strictly increasing from left to right, the digits "
    "sum to 20, the first digit is even, and the last digit is prime. Exactly one PIN satisfies all of these. "
    "Reply with only the PIN."
)

router = open_router()
for question, keep in ((BYTE, False), (PIN, False), (PIN, True)):
    try:
        answer = router.ask(question, keep_on_device=keep)
        print(answer.place, answer.model, answer.text)
    except PlaceFailed as error:
        print(error.place, "could not answer:", error)
router.close()
```

It prints:

```text
on_device qwen3.5-4b-generic-cpu:3 8
cloud gpt-6-sol 2567
on_device qwen3.5-4b-generic-cpu:3 0137
```

### 5. Set the cut-off for your own questions

The default cut-off, 0.18, belongs to Qwen3.5-4B and to the question d3.1-nano is asked in [`localfirst/selector.py`](localfirst/selector.py). Change the selector, the on-device model, that wording or the kind of questions, and measure again. Write your questions with their expected answers in the format of [`data/questions.jsonl`](data/questions.jsonl): one line per question, with `en` and `answer_en`, with `zh` and `answer_zh`, or with both. The five kinds of expected answer are listed under [How answers are checked](docs/TESTING.md#how-answers-are-checked). Then:

```powershell
& $python tools/collect.py selector  --questions my_questions.jsonl --out runs/selector.jsonl
& $python tools/collect.py on-device --questions my_questions.jsonl --out runs/on_device.jsonl
& $python tools/calibrate.py --questions my_questions.jsonl --selector runs/selector.jsonl --on-device runs/on_device.jsonl
```

All three run on the PC only. With `data/questions.jsonl` as the question file, the last one ends with:

```text
 "cutoff": 0.18,
 ...
 "on_new_questions": {
  "questions": 48,
  "sent_to_cloud": 28,
  "hard": 24,
  "hard_kept_on_device": 5,
  "easy": 24,
  "easy_sent_to_cloud": 9
 }
}
```

`on_new_questions` is the part to rely on: how many questions go to the cloud and how many hard ones stay behind when each is judged with a cut-off chosen without it. Put the value of `cutoff` into `config.json` as `"cutoff"`. `--allowed-misses 0.05` lets fewer hard questions stay on the PC and sends more questions to the cloud; the default is 0.2.

### 6. Remove it

```powershell
./infra/down.ps1 -WhatIf
./infra/down.ps1 -RemoveLocal
```

The first line shows what would go. The second asks before each deletion, deletes the resource group that `up.ps1` created, purges the Foundry resource, and removes the folder with the Python environment and both on-device models. A resource group that `up.ps1` did not create is refused.

### If a step stops

| You see | Do |
|---|---|
| `running scripts is disabled on this system` | the default of Windows PowerShell on a new PC; run `Set-ExecutionPolicy -Scope Process RemoteSigned -Force` in this window, then the script again |
| `Azure CLI is missing or not signed in` | install Azure CLI, run `az login`, start `up.ps1` again |
| `Python 3.11 or later is needed` | pass another one with `-Python`, such as `-Python "C:\Program Files\Python312\python.exe"` |
| `... thousand tokens per minute are free for ...` | pass a smaller `-Capacity`, another `-Location`, or `-Sku DataZoneStandard` |
| `... offers no ... quota for ...` | the model is not offered there; pass another `-Location` or `-ModelName` |
| `... GB free on the drive of ...` | set `$env:LOCAL_FIRST_HOME` to a folder on another drive and start again |
| An SSL or connection error for `files.pythonhosted.org` in part 3 | The company network blocks Python's download site: point pip to your company's mirror with `python -m pip config set global.index-url <mirror address>` and run it again |
| `No matching distribution found for <package>==<version>` | The mirror does not have that version yet: put the newest one it has into `requirements.txt` and run it again |
| `the cloud model was chosen and could not answer: ... 401 ...` | the role takes a few minutes to become active; run `verify.ps1` again |
| `the cloud model was chosen and could not answer: Connection error` | the PC is offline or a proxy blocks the address; easy questions still work |
| `the on-device model was chosen ... exceeds the model's maximum context length` | the question is too long for 8,192 tokens; add `"context_tokens": 16384` to `config.json`, about 0.5 GB more memory per 8,192 |
| `Run infra/up.ps1 first` | there is no `config.json` yet, or `LOCAL_FIRST_HOME` points somewhere else |
| `... was not created by infra/up.ps1. Nothing was deleted.` | `down.ps1` was given another resource group; check `-ResourceGroup` |
