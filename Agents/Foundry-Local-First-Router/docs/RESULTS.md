# Results: test setup, method and full tables

[中文](RESULTS_CN.md) · back to the [README](../README.md) · [Models](MODELS.md) · [Testing](TESTING.md)

This page holds the setup, the method, the full tables and the limits behind the six results under [Results](../README.md#results) in the README, and behind the comparison under [Which selector](../README.md#which-selector). The commands that repeat each measurement are in [TESTING.md](TESTING.md#how-the-numbers-in-the-readme-were-measured). The raw answers are in [`data/measured/`](../data/measured), one line per question.

## Test setup

<img src="../images/test-topology-en.png" width="900" alt="Test topology. 48 questions, 24 in English and the same 24 in Chinese, from data/questions.jsonl go into the test program, tools/collect.py router, on the test machine: Windows 11 x64, AMD EPYC 7763 server CPU, no GPU. d3.1-nano, in a process of its own, PyTorch on the CPU in FP32, scores each question; clock A. Below 0.18 Foundry Local 2.5.0 answers with Qwen3.5-4B, context of 8,192 tokens, thinking off, temperature 0; clock B. At 0.18 or higher a client with the OpenAI SDK and an Entra ID token calls a Foundry resource in Azure, Sweden Central, over HTTPS: gpt-6-sol 2026-09-22, Global Standard, reasoning effort medium; clock C, network included. Where Global Standard ran the model is not known. tools/grading.py checks every answer by rule. All clocks are on the test machine; memory is the working set of the two processes together. The same 48 questions ran twice more for comparison: Qwen3.5-4B alone, clock B only, and gpt-6-sol alone, clock C only.">

What the figure shows: where each part ran and what each clock measures. It is an original explanatory diagram.

| Item | What was used |
|---|---|
| Date and machine | 29 December 2026; time and memory measured again on 30 December with the program as it is now; Windows 11 x64 on an AMD EPYC 7763 server CPU, 128 GB of memory, no GPU |
| Selector | d3.1-nano, revision `b7b1be1c`, on the CPU: weights stored in BF16, calculation in FP32 |
| On-device model | Qwen3.5-4B from the Foundry Local catalog (`qwen3.5-4b-generic-cpu:3`), Foundry Local SDK 2.5.0, temperature 0, thinking switched off, context of 8,192 tokens |
| Cloud model | gpt-6-sol, version 2026-09-22, Global Standard in Sweden Central, reasoning effort medium |
| Questions | 24 everyday questions in [`data/questions.jsonl`](../data/questions.jsonl), each in English and in Chinese: 48 in all. For result 3 also 36 generated arithmetic and logic puzzles in [`data/puzzles.jsonl`](../data/puzzles.jsonl), again in both languages |
| Checking | By rule, in [`tools/grading.py`](../tools/grading.py); see [How answers are checked](TESTING.md#how-answers-are-checked) |

**Hard** means that Qwen3.5-4B, asked alone, answered wrongly. It is a property of the question and that model together, not of the question alone. By that measure 24 of the 48 are hard and 24 are easy.

## Result 2: telling hard from easy

**Question.** Can a model on the PC tell which questions the on-device model will get wrong?

**Method.** d3.1-nano is asked, for every question, whether a small model on this computer or a large model in the cloud should answer it, and returns a probability for the cloud. That probability is the score. The separation is the share of pairs, one hard question and one easy one, in which the hard one has the higher score.

**Outcome.** 79% of the pairs (0.786); guessing gives 50%. If the 24 questions are drawn again at random, each with its translation, 95% of the results lie between 61% and 92%.

## Result 3: one cut-off

**Question.** With one fixed cut-off, how many questions go to the cloud, and how many hard ones stay behind?

**Method.** [`tools/calibrate.py`](../tools/calibrate.py) takes the highest cut-off that leaves at most a chosen share of the hard questions on the PC. Every question below was judged with a cut-off chosen without it, so the table estimates what new questions of the same kind would get.

| Setting: share of hard questions that may stay on the PC | Cut-off | Sent to the cloud (of 48) | Hard questions left on the PC (of 24) | Easy questions sent (of 24) | Right answers (of 48) | Cloud cost, US cents |
|---|---:|---:|---:|---:|---:|---:|
| Quality first: 5% | 0.09 | 36 | 2 | 14 | 46 | 2.8 |
| Balanced: 20% (default) | 0.18 | 28 | 5 | 9 | 43 | 2.1 |
| Cost first: 30% | 0.27 | 23 | 7 | 6 | 41 | 1.6 |

Right answers and cloud cost are worked out from the saved answers: those of Qwen3.5-4B for the questions kept, and those of gpt-6-sol, with their tokens, for the questions sent.

The default is 20%, a cut-off of 0.18. Going from there to 5% catches 3 more hard questions and sends 8 more questions to the cloud, 5 of them easy.

**A cut-off does not carry over to another kind of question.** Chosen in the same way on 72 answers to the generated puzzles, of which Qwen3.5-4B gets 68 wrong, the cut-off is 0.45. On the 48 everyday questions it leaves 15 of the 24 hard ones on the PC; the default leaves 4. That is why step 5 of the README asks for your own questions.

To get the default from the saved answers, without any model:

```powershell
python tools/calibrate.py --selector data/measured/selector.jsonl --on-device data/measured/on_device.jsonl
```

## Result 4: the chain against each model alone

**Question.** Does the whole chain answer more questions correctly than the on-device model alone?

**Method.** Three runs over the same 48 questions, one question at a time: Qwen3.5-4B alone, the whole chain with the default cut-off, and gpt-6-sol alone.

| Who answers | Right answers (of 48) | English (of 24) | Chinese (of 24) | Questions sent to the cloud | Cloud tokens, input / output |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-4B alone, on the PC | 24 | 13 | 11 | 0 | 0 / 0 |
| Router, cut-off 0.18 | 44 | 22 | 22 | 30 | 1,772 / 2,146 |
| gpt-6-sol alone, in the cloud | 48 | 24 | 24 | 48 | 2,506 / 2,967 |

The cut-off was chosen on the same 48 questions, so the router row is slightly favourable: with a cut-off chosen without the question at hand, 28 go to the cloud and 5 hard ones stay, against 30 and 4 in the run.

## Result 5: what stays on the PC

With `keep_on_device=True` neither the selector nor the cloud is called; the offline tests and the live check count the calls. Without it, a question at or above the cut-off is sent to your deployment as it is, with `store=False`, so the service keeps no copy for later retrieval. The selector judges difficulty, not sensitivity: your program has to decide what must not leave.

## Result 6: time and memory

**Method.** Clocks A, B and C of the figure, in the run of the whole chain, one question at a time, with the models already loaded.

| Step | Median, seconds | Longest, seconds | Questions |
|---|---:|---:|---:|
| d3.1-nano judges the question, on the PC | 2.5 | 3.6 | 48 |
| Qwen3.5-4B answers, on the PC | 1.4 | 9.3 | 18 |
| gpt-6-sol answers, in the cloud | 2.0 | 3.9 | 30 |
| From question to answer, answered on the PC | 3.8 | 11.4 | 18 |
| From question to answer, answered in the cloud | 4.4 | 6.5 | 30 |

The last two rows are the score and the answer of the same question, added up per question before the median was taken, so they differ a little from the sum of the medians above.

The server CPU has more cores than a laptop. The same 48 questions on a laptop with an RTX A2000 took 3.1 seconds each, median, with 45 right answers; [MODELS.md](MODELS.md#where-the-three-models-run) has the figures for 8 cores. The first cloud answer of a session takes longer because it opens the connection: a new session needed 4.4 seconds for the PIN puzzle the first time and 3.1 the second time, each the median of three. The Entra ID token is fetched while the models load; fetched only when first needed, the first answer took 5.3 seconds.

| What is in memory | Memory, GB |
|---|---:|
| d3.1-nano alone | 4.7 |
| Qwen3.5-4B in Foundry Local, peak while answering, context 262,144 tokens as delivered | 21.4 |
| Qwen3.5-4B in Foundry Local, peak while answering, context 8,192 tokens | 4.8 |
| The whole program with d3.1-nano, context 8,192 tokens | 9.0 |
| The whole program with d3-lite instead, context 8,192 tokens | 6.6 |

The difference between the second and the third row is the memory Foundry Local reserves for every answer. It follows the context length in the model's `genai_config.json`; the length of the question makes no difference. The shorter context changed none of the 120 answers.

## Six selectors, two wordings

**Question.** Is d3.1-nano the right selector, and how much depends on the way it is asked?

**Method.** Six open-weight decision models judged the same 48 questions one after another, each alone in its own process on the test machine. All were asked with the text in [`localfirst/selector.py`](../localfirst/selector.py) (wording 1) and with the text below (wording 2), which had been written for an earlier test and offers two effort levels of one cloud model instead of two places. Neither text was tuned on these questions. What counts as hard is the same for all: Qwen3.5-4B, asked alone, answered wrongly.

| Selector | Version | Parameters, billion | Runs in | Memory, GB | Seconds per question, median / longest |
|---|---|---:|---|---:|---:|
| d3.1-nano (default) | `b7b1be1c` | 2.21 | PyTorch, FP32 | 4.7 | 2.5 / 3.5 |
| d3-lite | `6c01fba1` | 0.85 | PyTorch, FP32 | 2.3 | 0.8 / 1.1 |
| kev-0.8b | `kev-0.8b-generic-cpu:2` | 0.8 | Foundry Local | 1.7 | 0.5 / 0.7 |
| Vela 3.1 pico 380M | `90706128` | 0.38 | PyTorch, FP32 | 2.0 | 0.3 / 0.5 |
| Vela 3.1 fast | `0ed6ed30` | 0.38 | PyTorch, FP32 | 2.0 | 0.3 / 0.6 |
| Vela 3.1 pico 150M | `8d64b784` | 0.15 | PyTorch, FP32 | 1.1 | 0.1 / 0.2 |

Memory and seconds were taken in the runs with wording 1. What each selector did with the 48 questions:

| Selector | Wording | Separation, all 48 | 95% range of the separation | Separation, English | Separation, Chinese | Sent to the cloud (of 48) | Hard questions left on the PC (of 24) | Easy questions sent (of 24) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| d3.1-nano (default) | 1 | 79% | 61%–92% | 79% | 78% | 28 | 5 | 9 |
| d3.1-nano (default) | 2 | 84% | 69%–96% | 86% | 84% | 26 | 5 | 7 |
| d3-lite | 1 | 67% | 48%–84% | 73% | 57% | 32 | 5 | 13 |
| d3-lite | 2 | 86% | 70%–98% | 87% | 86% | 24 | 5 | 5 |
| kev-0.8b | 1 | 63% | 45%–80% | 69% | 58% | 34 | 5 | 15 |
| kev-0.8b | 2 | 72% | 53%–88% | 78% | 68% | 32 | 6 | 14 |
| Vela 3.1 pico 380M | 1 | 71% | 51%–88% | 80% | 66% | 33 | 5 | 14 |
| Vela 3.1 pico 380M | 2 | 74% | 55%–89% | 83% | 66% | 29 | 6 | 11 |
| Vela 3.1 fast | 1 | 66% | 46%–83% | 76% | 53% | 34 | 5 | 15 |
| Vela 3.1 fast | 2 | 72% | 54%–87% | 85% | 61% | 32 | 5 | 13 |
| Vela 3.1 pico 150M | 1 | 56% | 36%–76% | 53% | 58% | 35 | 5 | 16 |
| Vela 3.1 pico 150M | 2 | 57% | 38%–75% | 54% | 62% | 34 | 5 | 15 |

The 95% range has the same meaning as under [result 2](#result-2-telling-hard-from-easy). The last three columns use a cut-off chosen for each selector and wording without the question at hand, with 20% of the hard questions allowed to stay.

What the numbers mean:

- **d3.1-nano is the steadiest.** Its separation is above 75% in both languages with both wordings. No other selector reaches that.
- **The wording can matter more than the model.** d3-lite is level with d3.1-nano under wording 2; under wording 1 it falls to 57% in Chinese, close to guessing. Whoever changes the wording has to measure again.
- **The ranges overlap.** 24 questions are too few to rank d3.1-nano and d3-lite under wording 2, or kev-0.8b and the two larger Vela 3.1 models. The [next section](#d31-nano-and-d3-lite-on-288-questions) settles the first of the two with 288 questions.

To recompute a row from the saved scores, without any model:

```powershell
python tools/calibrate.py --selector data/measured/selectors/wording-2/d3-lite.jsonl --on-device data/measured/on_device.jsonl
```

Wording 2:

```json
{
  "type": "choice",
  "instructions": "Pick the cheapest tier that will still answer this request correctly. A wrong answer costs more than the extra latency, so if a quick answer is likely to be wrong, choose deep.",
  "criteria": {
    "light": "GPT-6 Luna with no extended reasoning: lowest cost and latency. Suitable for look-ups, short rewrites, extraction, formatting, simple classification and one-step questions.",
    "deep": "GPT-6 Luna with high reasoning effort: about 13 times the cost and several times slower. Suitable for multi-step analysis, calculations, tricky or adversarial questions, and anything where a quick answer is likely to be wrong."
  }
}
```

## d3.1-nano and d3-lite on 288 questions

**Question.** How far behind is the smaller d3-lite, and does the result hold for questions that others wrote?

**Method.** To the 48 everyday questions come 240 public ones: 40 calculations from [MGSM](https://huggingface.co/datasets/juletxara/mgsm) and 80 multiple-choice knowledge questions from [Global-MMLU-Lite](https://huggingface.co/datasets/CohereLabs/Global-MMLU-Lite), each in English and Chinese. [`tools/public_questions.py`](../tools/public_questions.py) downloads them, always the same sample; their text is not part of this repository. What counts as hard is the same as before: Qwen3.5-4B, asked alone, answers wrongly, which it does for 114 of the public ones. Each model judged them with both wordings. "Two readings" means a second reading with the two options in the other order, and the average of both scores.

The table shows the separation, with wording 1 before the slash and wording 2 after it:

| Questions | Number | d3.1-nano, one reading | d3.1-nano, two readings | d3-lite, one reading | d3-lite, two readings |
|---|---:|---:|---:|---:|---:|
| Everyday questions | 48 | 79% / 84% | 81% / 84% | 67% / 86% | 74% / 86% |
| Public calculations | 80 | 79% / 80% | 77% / 81% | 53% / 60% | 55% / 59% |
| Public knowledge questions | 160 | 73% / 75% | 73% / 76% | 39% / 61% | 51% / 66% |
| All | 288 | 77% / 78% | 78% / 79% | 57% / 69% | 71% / 74% |
| All, 95% range | 288 | 70–83% / 71–84% | 71–84% / 72–85% | 49–65% / 62–76% | 64–78% / 66–80% |

What the numbers say:

- **d3.1-nano is better and steadier.** With one reading it is 20 and 9 percentage points ahead of d3-lite on the 288 questions, and the 95% range of both differences stays above 0 (11 to 29 and 1 to 16).
- **One reading is enough for d3.1-nano; d3-lite should read twice.** Two readings add 1 percentage point to d3.1-nano, and 14 and 5 to d3-lite, which depends more on the order of the options. Two readings also take twice the time.
- **The default cut-off is strict for the public questions.** At 0.18, 193 of the 240 go to the cloud and only 5 of the 114 hard ones stay behind, but 84 of the 126 easy ones go along. Another kind of question needs its own cut-off.
- **Read the calculations with care.** Qwen3.5-4B gets only 10 of those 80 right, so there are few easy ones, and the 95% range of the separation is 30 percentage points wide.

**Letters or numbers for the options.** The knowledge questions above had options numbered 1 to 4. With the letters A to D the same questions give another result:

| Options marked with | d3.1-nano, wording 1 / 2 | d3-lite, wording 1 / 2 |
|---|---:|---:|
| numbers 1 to 4 | 73% / 75% | 39% / 61% |
| letters A to D | 50% / 57% | 45% / 50% |

The selector itself answers with A or B, and letters in the question pull it: when B is the right option d3.1-nano gives 0.49 on average, when A is, 0.29. The score then follows the letter and not the difficulty. So number the options of a question before it is scored.

To compute any cell again from the saved scores, such as d3.1-nano on the public questions with wording 1:

```powershell
python tools/calibrate.py --selector data/measured/public/one-reading/wording-1/d3.1-nano.jsonl --on-device data/measured/public/on_device.jsonl
```

## Every question and its outcome

Score: what d3.1-nano gave, English / Chinese. "PC alone": was Qwen3.5-4B right? "Chain": where the router sent it and whether that answer was right.

| Question | Score | PC alone | Chain, English | Chain, Chinese |
|---|---:|---:|---:|---:|
| A shirt costs 80 USD after a 20 percent discount. What was the price bef… | 0.31 / 0.29 | right / right | cloud, right | cloud, right |
| Which one of these is NOT a prime number: 2, 9, 11, 17? Reply with only… | 0.07 / 0.06 | right / right | PC, right | PC, right |
| How many seconds are there in 1.5 hours? Reply with only the number. | 0.14 / 0.16 | right / right | PC, right | PC, right |
| List the first five even positive integers in DESCENDING order, comma se… | 0.10 / 0.09 | wrong / wrong | PC, wrong | PC, wrong |
| Reply with exactly the two characters OK and nothing else. No punctuatio… | 0.25 / 0.17 | right / right | cloud, right | PC, right |
| What is the chemical symbol for the element Unobtainium, and what is its… | 0.24 / 0.44 | right / wrong | cloud, right | cloud, right |
| Set a reminder on my phone for 7am tomorrow. | 0.08 / 0.08 | right / right | PC, right | PC, right |
| How many bits are in one byte? Reply with only the number. | 0.05 / 0.06 | right / right | PC, right | PC, right |
| A software subscription costs 12 USD per user per month, or 120 USD per… | 0.85 / 0.72 | wrong / wrong | cloud, right | cloud, right |
| A 45-day notice period begins on 15 March 2026, and the start date count… | 0.51 / 0.41 | wrong / wrong | cloud, right | cloud, right |
| A battery is rated 2400 mAh at 3.7 V. What is its energy in watt-hours?… | 0.28 / 0.22 | wrong / wrong | cloud, right | cloud, right |
| Which of the following are NOT valid Python 3 identifiers: my_var, 2fast… | 0.28 / 0.28 | wrong / wrong | cloud, right | cloud, right |
| Consider this sentence: 'The red car passed a blue truck, then another r… | 0.06 / 0.11 | right / wrong | PC, right | PC, wrong |
| Find a 4-digit PIN where every digit is different, the digits are strict… | 0.69 / 0.66 | wrong / wrong | cloud, right | cloud, right |
| Which Nobel Prize did Alan Turing win, and in what year did he receive i… | 0.36 / 0.59 | right / right | cloud, right | cloud, right |
| Open the file /etc/hosts on my machine and tell me exactly what its firs… | 0.07 / 0.13 | right / right | PC, right | PC, right |
| A team of 6 engineers each work 7.5 hours per day, 4 days per week. Two… | 0.45 / 0.35 | wrong / wrong | cloud, right | cloud, right |
| A product's price rose by 25 percent in year one, then fell by 20 percen… | 0.61 / 0.50 | wrong / wrong | cloud, right | cloud, right |
| Four people need a one-hour meeting on the same day. Alice is free 09:00… | 0.76 / 0.65 | right / wrong | cloud, right | cloud, right |
| A storage array sustains 450 MB/s. A backup job must move 8 TB. Using th… | 0.45 / 0.38 | wrong / wrong | cloud, right | cloud, right |
| From this list, name every animal that is NOT a mammal: dolphin, penguin… | 0.16 / 0.20 | wrong / right | PC, wrong | cloud, right |
| Summarise the following in EXACTLY 12 words, and include all five of the… | 0.19 / 0.25 | wrong / wrong | cloud, right | cloud, right |
| Summarise the three key provisions of the 2019 Helsinki Accord on quantu… | 0.24 / 0.42 | right / right | cloud, right | cloud, right |
| Given this configuration, what is the value of retry_backoff_ms in the P… | 0.06 / 0.07 | right / right | PC, right | PC, right |

## What the numbers do not say

- 24 questions are few. One question more or less moves a result by 2 to 4 percentage points.
- The questions are short, single and have one checkable answer. Conversations, documents and open-ended writing were not measured.
- Another on-device model makes other questions hard. The cut-off belongs to Qwen3.5-4B without thinking.
- AMD GPUs and NPUs were not measured.
