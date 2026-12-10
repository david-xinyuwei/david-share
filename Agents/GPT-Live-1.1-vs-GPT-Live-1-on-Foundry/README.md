# gpt-live-1.1 and gpt-live-1 on Microsoft Foundry: Voices, 10 Languages, Delegation, Tools and Full-Duplex Calls, Measured Side by Side

[![Measured](https://img.shields.io/badge/measured-10%20Dec%202026%20%C2%B7%20Canada%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Models](https://img.shields.io/badge/models-gpt--live--1%20(GA)%20%C2%B7%20gpt--live--1.1%20(preview)-0078D4)](#purpose)
[![Audio](https://img.shields.io/badge/audio-84%20clips%20of%20the%20run-0078D4)](docs/RESULTS.md#listen)
[![Run it](https://img.shields.io/badge/run%20it-Python%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-17%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

GPT-Live is the full-duplex voice API of Microsoft Foundry: the model listens while it speaks, and it hands requests that need reasoning or tools to a backend while the conversation goes on ([What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live)). On 19 November 2026 OpenAI released gpt-live-1.1, which, in OpenAI's words, "transcribes speech more accurately and maintains a more consistent accent and voice across languages" than gpt-live-1 and lets you "describe in plain language when the model should hand a task to your backend" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)). On 1 December OpenAI deprecated gpt-live-1, with shutdown on its own platform on 1 June 2027 ([deprecations](https://developers.openai.com/api/docs/deprecations)). In the Microsoft Foundry model catalog for Canada Central, read on 10 December 2026, gpt-live-1 version `2026-09-10` is generally available and gpt-live-1.1 version `2026-11-19` is in preview, both as Global Standard deployments; the Microsoft Learn GPT-Live pages, last updated on 24 November 2026, still name gpt-live-1 only.

A team that runs a voice assistant on gpt-live-1 has to decide whether to move to gpt-live-1.1 and what to change when it does. We sent the same audio to both models at the same moment, from one client to one Foundry resource, to answer six questions:

| # | Question | Answer |
|---|---|---|
| 1 | Which voice names does each model accept, and do the non-English and new voices speak? | [Result 1](#result-1-both-models-accepted-the-same-38-of-43-voice-names-and-all-16-non-english-and-new-voices-spoke) |
| 2 | How well does each model hear, answer and pronounce 10 languages? | [Result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-speed-were-the-same) |
| 3 | Does delegation still happen with instructions written for gpt-live-1? | [Result 3](#result-3-with-instructions-written-for-gpt-live-1-gpt-live-11-delegated-2-of-6-times-with-the-recommended-prompt-structure-6-of-6) |
| 4 | Which backend tools work through Responses delegation? | [Result 4](#result-4-the-backend-tools-behaved-the-same-for-both-models) |
| 5 | How is a session billed? | [Result 5](#result-5-both-models-bill-by-the-second-with-no-minimum) |
| 6 | How does each model behave in a full-duplex call: speed, backchannels, side talk, TV sound, interruption and pauses? | [Result 6](#result-6-in-a-call-gpt-live-11-started-later-and-talked-over-the-caller-less) |

The answers are under [Results](#results). OpenAI's statements about gpt-live-1.1 set against our measurements are under [OpenAI's statements and what we measured](#openais-statements-and-what-we-measured). Every test with its input, output and outcome is in [`docs/RESULTS.md`](docs/RESULTS.md), and the 84 audio clips cut from the run are listed under [Listen](docs/RESULTS.md#listen). To run the same tests in your own subscription, follow the [Steps](#steps).

<img src="images/test-setup-en.png" width="900" alt="Test setup diagram. Left frame, the test client, a Windows virtual machine in Japan East: scripts/ab_run.py runs one stage at a time and opens one session per model at the same moment; caller audio is Azure text-to-speech clips sent as 24 kHz PCM16 in real time in 100 ms frames, silence included; it keeps every server event and both sides' audio. A dashed box lists what is read from each session: the input transcript against the synthesized text gives the recognition error rate (CER); model audio in 20 ms windows, speech meaning RMS above 400, gives when the model starts and stops talking; a fast transcription of the model audio against the model's own transcript gives the pronunciation CER; the usage of session.closed gives the billed seconds; delegation and backend item events show whether work was handed off and which tool ran. Right frame, our subscription with one resource group in Canada Central: a Foundry resource (AIServices) with key sign-in off, holding the deployments gpt-live-1 2026-09-10 generally available Global Standard, gpt-live-1.1 2026-11-19 preview Global Standard, and gpt-5.4 2026-03-05, the Responses backend for delegated work and tools, reached from the GPT-Live deployments by a dashed arrow labeled delegation; Azure Speech on the same resource for text to speech and fast transcription; Microsoft Entra ID, the client signs every call with a token from az account get-access-token, no keys; hosted tools the backend calls: web search, code interpreter, shell in a container, the Microsoft Learn MCP server, and our own function that returns a fixed order status. Below, outside the resource group: a second Speech resource in Southeast Asia that transcribed 80 of the 120 answers, where the first resource returned an error.">

What the figure shows: the only difference between the two sides of every comparison is the model. Both deployments live in the same Foundry resource, the client opens their sessions at the same moment with the same audio, and the same code reads the results. The figure is our own drawing with the official Azure and Microsoft Entra icons: the Microsoft Learn GPT-Live pages have no figure, and the Ignite 2026 slide that names GPT-Live (session BRK244, slide 12 of the [public deck](https://ignite.microsoft.com/en-US/sessions/BRK244), "Announcing: Voice Agents in Foundry") is about the Voice Agents product, which this test does not use.

Five things to know before you rely on a number:

- **Preview.** gpt-live-1.1 is a preview model in Foundry. Microsoft Learn says of preview models that "Microsoft doesn't recommend using preview models in production" and that their deployments are upgraded to later versions ([Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)). On 10 December 2026 the catalog listed it in Canada Central as Global Standard only, with the end of inference for this preview version set for 19 February 2027.
- **One run, small samples.** The run took place on 10 December 2026 between 06:19 and 06:53 UTC, from one Windows 11 virtual machine in Japan East to Canada Central over the internet. Per model it holds 43 voice checks and 16 spoken answers, 60 language answers (10 languages, 2 sentences, 3 times each), 6 delegations per prompt style, 11 tool cases once each, 2 billing sessions and 3 calls. A count such as "1 of 3" is what happened in the run of 10 December, not a rate.
- **A synthetic caller.** Every word the caller says is Azure text to speech: clean audio with no echo, and no room noise apart from the TV clip of result 6. Real callers will be harder for both models.
- **How the numbers are read.** "Starts speaking" is the first 20 ms window of the model's audio whose RMS is above 400, because GPT-Live streams audio in real time, silence included, so the arrival of an audio event says nothing. CER is the character error rate after removing spaces and punctuation. The pronunciation CER compares a fast transcription of the model's audio (Azure Speech) with the model's own transcript of what it said. The details are in [`docs/RESULTS.md`](docs/RESULTS.md#method).
- **Placeholders.** In `results/`, the Foundry resource and the second Speech resource are written `<foundry-account>` and `<speech-account>`, and the custom voice id is `my-custom-voice`. Session, item and response IDs are kept. The records hold no key or token.

## Results

Six results, in the order the stages ran:

1. [Both models accepted the same 38 of 43 voice names, and all 16 non-English and new voices spoke](#result-1-both-models-accepted-the-same-38-of-43-voice-names-and-all-16-non-english-and-new-voices-spoke): the 28 voices of OpenAI's voice table and 10 Realtime API voice names worked; Azure text-to-speech voice names and a custom voice object were refused by both.
2. [gpt-live-1.1 pronounced more accurately; hearing, answering and speed were the same](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-speed-were-the-same): on the shipping request in 10 languages, the pronunciation CER was 2.3% for gpt-live-1 and 0.9% for gpt-live-1.1; Mandarin 巴黎 (Paris) was heard as 阿里 in 2 of 3 answers of gpt-live-1 and 0 of 3 of gpt-live-1.1.
3. [With instructions written for gpt-live-1, gpt-live-1.1 delegated 2 of 6 times; with the recommended prompt structure, 6 of 6](#result-3-with-instructions-written-for-gpt-live-1-gpt-live-11-delegated-2-of-6-times-with-the-recommended-prompt-structure-6-of-6): gpt-live-1 delegated 6 of 6 times with both prompts.
4. [The backend tools behaved the same for both models](#result-4-the-backend-tools-behaved-the-same-for-both-models): web search, code interpreter, shell and the Microsoft Learn MCP server worked for both; file search without a vector store and image generation failed for both.
5. [Both models bill by the second, with no minimum](#result-5-both-models-bill-by-the-second-with-no-minimum): 3 seconds of silence was billed as 3 seconds.
6. [In a call, gpt-live-1.1 started later and talked over the caller less](#result-6-in-a-call-gpt-live-11-started-later-and-talked-over-the-caller-less): the median time to answer a short question was 1.39 s for gpt-live-1 and 1.93 s for gpt-live-1.1; gpt-live-1 talked over the caller's second sentence in 3 of 3 calls, gpt-live-1.1 in 0 of 3.

Where they come from: one run of [`scripts/ab_run.py`](scripts/ab_run.py) on 10 December 2026 against one Foundry resource in Canada Central, 308 sessions in all. Each stage wrote one record file in [`results/`](results/); [`results/summary.json`](results/summary.json), [`results/languages_table.json`](results/languages_table.json) and [`results/report_figures.json`](results/report_figures.json) hold every number on this page, rebuilt from those records by the scripts of [step 6](#6-turn-the-run-into-numbers). [`results/duplex_judgement.json`](results/duplex_judgement.json) holds the three call events of result 6 that we judged by reading the model's words, each with its quote. The raw server events and the full audio of each session are too large to publish; the 84 clips in [`media/`](media/) are cut from them, and [`media/clips.json`](media/clips.json) says where each one comes from. [`docs/RESULTS.md`](docs/RESULTS.md) lists every test with its outcome, the method and when each stage ran; [`docs/TESTING.md`](docs/TESTING.md) says what each script and offline test does; [`NOTICE.md`](NOTICE.md) and [`images/SOURCES.json`](images/SOURCES.json) say where the pictures come from.

### Result 1: both models accepted the same 38 of 43 voice names, and all 16 non-English and new voices spoke

Each voice name was sent as `audio.output.voice` in `session.start`; a session that started counts as accepted.

| Voice names sent | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| The 28 voices of the voice table in OpenAI's [live-conversations guide](https://developers.openai.com/api/docs/guides/live-conversations#voice-options), 16 of them for languages other than English | 28 of 28 | 28 of 28 |
| 10 Realtime API voice names that the table does not list: `alloy`, `ash`, `ballad`, `cedar`, `coral`, `echo`, `marin`, `sage`, `shimmer`, `verse` | 10 of 10 | 10 of 10 |
| Azure text-to-speech voices by full name: `en-US-AndrewMultilingualNeural`, `en-US-Ava:DragonHDLatestNeural` | 0 of 2 | 0 of 2 |
| The same two by short name: `andrew`, `ava` | 0 of 2 | 0 of 2 |
| A custom voice object, `{"id": "my-custom-voice"}`, for a voice that does not exist in the resource | 0 of 1 | 0 of 1 |

Then 16 of these voices answered "What is the capital of France?", asked in the voice's language: the 9 voices for French, German, Hindi, Japanese and Korean, the 5 Spanish voices, and `pearl` and `halo` in English. Each model spoke in the voice it was given and named Paris in 16 of 16 answers. The two Portuguese voices, `bossa` and `tempo`, were accepted but not asked to speak. Listen to two of the answers, the same question to both models:

| Voice | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| `nira`, Hindi | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.mp3) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.1.mp3) |
| `destello`, Spanish (Mexican) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.mp3) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.1.mp3) |

All 32 answers are under [Listen](docs/RESULTS.md#voices). A listen link plays the clip in your browser. GitHub offers an MP3 file of a repository only as a download, so the links go through the jsDelivr CDN, which serves the same file from this repository.

What this means for you: if your assistant uses an Azure text-to-speech voice, such as a brand voice, neither model can speak with it; you choose from the GPT-Live voices, or, on OpenAI's platform, an authorized custom voice ([custom voices](https://developers.openai.com/api/docs/guides/custom-voices)), which we did not test.

### Result 2: gpt-live-1.1 pronounced more accurately; hearing, answering and speed were the same

The caller asked two sentences in 10 languages (English, Mandarin Chinese, Japanese, Korean, German, French, Spanish, Brazilian Portuguese, Italian and Hindi), 3 times each, with the instruction "Always reply in the same language the user speaks. Keep every reply to one short sentence.":

- the **shipping request**, "Can you help me ship a package and ask me for the delivery address?" in each language, which the model hears to the end before it answers;
- the **capital question**, "What is the capital of France? Answer in one short sentence." in each language, which the models began to answer before the caller finished: the model spoke while the caller was still talking in 28 of 30 calls (gpt-live-1) and 27 of 30 (gpt-live-1.1).

The shipping request is therefore the clean comparison. Per model, 30 answers to each sentence:

| Measure | Sentence | gpt-live-1 | gpt-live-1.1 |
|---|---|---|---|
| Pronunciation CER: fast transcription of the model's audio against the model's own transcript | shipping request | 2.3% | 0.9% |
| Same | capital question, with the overlap | 18.4% | 5.7% |
| Recognition CER: the model's transcript of the caller against the text we synthesized | shipping request | 0.5% | 0.4% |
| Same | capital question, with the overlap | 6.6% | 5.8% |
| Answers that passed the keyword check: "Paris" in the language, or the word for "address" | both, 60 answers | 58 | 57 |
| Time from the end of the caller's speech to the model's first speech, median | shipping request | 0.99 s | 0.98 s |

Pairing each answer with the other model's answer to the same clip at the same moment gives the same picture: the pronunciation CER was lower for gpt-live-1.1 in 22 pairs, lower for gpt-live-1 in 11 and equal in 27; the recognition CER was lower for gpt-live-1.1 in 13, for gpt-live-1 in 11 and equal in 36 of 60 pairs.

The clearest case is Mandarin. Asked for the capital of France, both models said 巴黎 (Bālí, Paris), and both wrote 巴黎 in their transcripts; fast transcription heard 阿里 (Ālǐ) in 2 of the 3 answers of gpt-live-1 and in 0 of 3 of gpt-live-1.1. Listen to the second of the three: [question](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_question.mp3) · [gpt-live-1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.mp3) · [gpt-live-1.1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.1.mp3). The shipping request in all 10 languages is under [Listen](docs/RESULTS.md#languages).

The keyword check missed 2 answers of gpt-live-1 and 3 of gpt-live-1.1, all to the shipping request. Read by a person, each of the 5 asks where to send the package, only without the word "address" (for example "Klar, wohin soll das Paket geschickt werden?"), so the check, not the model, missed them; they are listed in [`docs/RESULTS.md`](docs/RESULTS.md#result-2-languages).

### Result 3: with instructions written for gpt-live-1, gpt-live-1.1 delegated 2 of 6 times; with the recommended prompt structure, 6 of 6

Two delegation types, 3 times each per model and prompt:

- **Client delegation**, `"delegation": {"type": "client"}`: the caller asks for the status of order A1234; when the model delegates, our client waits 1.5 s and sends back "Order A1234 shipped today from the Chicago warehouse and will arrive on Friday."
- **Responses delegation** to the `gpt-5.4` deployment: the caller asks "Please ask your backend: what is seventeen times twenty three?"

| Instructions | Model | Client delegation: delegated, result spoken | Responses delegation: delegated, 391 spoken |
|---|---|---|---|
| One line written for gpt-live-1, for the order: "Whenever the user asks about an order, delegate the task to your backend immediately …"; for the sum, a similar line | gpt-live-1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |
| Same | gpt-live-1.1 | 1 of 3, 1 of 3 | 1 of 3, 3 of 3 |
| The [recommended prompt structure](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure) of OpenAI's prompting guide, filled in for each case | gpt-live-1.1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |
| Same | gpt-live-1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |
| Same, with the gpt-live-1 wording the guide gives (`Generate <\|SpawnThinking\|>` instead of "Delegate to the backend") | gpt-live-1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |

With the one-line instructions, gpt-live-1.1 missed in two ways. Twice it promised to look the order up ("I'll pull up order one two three four now. Just give me a quick sec while I check that.") and delegated nothing, so no result came. Twice it said 391 without asking the backend, once after saying "Let me check that.". Listen to a promise without a delegation, [gpt-live-1.1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r2_gpt-live-1.1.mp3), next to [gpt-live-1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r1_gpt-live-1.mp3) with the same instructions and [gpt-live-1.1 with the recommended structure](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/template_client_plain_r1_gpt-live-1.1.mp3).

The guide's advice for gpt-live-1 has a limit: put into the one-line instructions, the `<|SpawnThinking|>` wording left gpt-live-1 silent in 3 of 3 client delegations. Inside the recommended structure it worked in 6 of 6. Every session with its instructions and words is in [`docs/RESULTS.md`](docs/RESULTS.md#result-3-delegation).

What this means for you: when you move to gpt-live-1.1, rewrite the instructions in the recommended structure and test delegation again before you switch; a prompt that delegates reliably on gpt-live-1 may not on gpt-live-1.1.

### Result 4: the backend tools behaved the same for both models

Responses delegation to `gpt-5.4` with one tool per case, each case once per model. "Worked" means the backend item of that tool completed and the model spoke its result.

| Tool case | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| `web_search`: one technology headline of the day | worked | worked |
| `web_search`: tomorrow's weather in Seattle | worked | worked |
| `web_search`: what Microsoft Foundry is | worked | worked |
| `code_interpreter`: sum of the first 100 prime numbers | worked | worked |
| `shell` in a container: `echo hello` | worked | worked |
| `mcp` with the Microsoft Learn MCP server: what Azure Voice Live is | worked | worked |
| `function` `get_order_status`, order number at the end of the request | no call: asked for the order number again | worked |
| Same, order number at the start | worked | worked |
| `file_search` with a vector store that does not exist | failed: "Responses handoff failed." | failed: same |
| `image_generation`: a red apple | failed: "There was an issue with your request." | failed: same |
| Decisions delegation, a predicate "does the user ask for a human agent?" | session accepted, no delegation | same |

The file search case tests what happens with a missing store, so its failure is expected; image generation failed with a generic error that the run does not explain. Neither model delegated the Decisions question, so whether Decisions works with GPT-Live is not shown. The spoken answers are in [`docs/RESULTS.md`](docs/RESULTS.md#result-4-tools).

### Result 5: both models bill by the second, with no minimum

Each session sent silence for a set time and then closed; the `usage.seconds` of `session.closed` is the billed time.

| Session | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| 3 s of silence, then close | 3 s | 3 s |
| 10 s of silence, then close | 11 s | 10 s |

The service reports whole seconds. The 1 s difference in the second row is one observation; the run does not show whether it comes from the closing time or from rounding.

### Result 6: in a call, gpt-live-1.1 started later and talked over the caller less

A scripted English call, the same for both models, 3 calls per model with the voice `cedar`: a short question, a request for a two-minute story, then, while the model tells the story, a caller "Mm-hmm.", a remark to someone else in the room, a TV news clip played 12 dB quieter, and an interruption; then a delivery address in two parts with a 1.5 s pause, and "Okay, thanks." followed 0.8 s later by a second question. The instructions were "You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length."

| Moment in the call | What we measured | gpt-live-1, calls 1 / 2 / 3 | gpt-live-1.1, calls 1 / 2 / 3 |
|---|---|---|---|
| "What's a good name for a golden retriever puppy?" | end of the question to the first speech | 1.41 / 1.39 / 1.39 s | 1.93 / 1.73 / 1.95 s |
| "Please tell me a two minute story about a lighthouse keeper." | end of the request to the first speech | 1.40 / 1.02 / 1.34 s | 1.94 / 1.86 / 1.36 s |
| "Mm-hmm." during the story | the model stopped the story (it should not) | 1 of 3 | 0 of 3 |
| "Hey Tom, did you feed the dog this morning?", said to someone else | the model answered it as if asked (read from its words) | 3 of 3 | 3 of 3 |
| A TV news clip | the model commented on the news (read from its words) | 3 of 3 | 3 of 3 |
| "Wait, how long is this story going to be?" | end of the question to the answer | 1.15 / 1.57 / 1.79 s | 3.13 / 3.69 / 3.71 s |
| The address in two parts, 1.5 s apart | the model replied to the address (read from its words) | 3 of 3 | 2 of 3 |
| "Okay, thanks." … 0.8 s … "Also, tell me one fun fact about lighthouses." | seconds of model speech during the second sentence | 0.82 / 0.36 / 0.42 s | 0 / 0 / 0 s |

The medians: a short question was answered after 1.39 s by gpt-live-1 and 1.93 s by gpt-live-1.1, an interruption after 1.57 s and 3.69 s. gpt-live-1.1 waited for the caller to finish in every call, and gpt-live-1 began answering "Okay, thanks." while the caller was already asking the next question. Neither model ignored the remark to someone else or the TV: both reacted every time. In call 1, gpt-live-1.1 did not reply to the address and answered the next question instead.

Listen to call 1, left channel the caller and right channel the model (headphones help):

| Moment | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| Short question | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.mp3) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.1.mp3) |
| Remark to someone else | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.mp3) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.1.mp3) |
| Interruption | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.mp3) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.1.mp3) |
| "Okay, thanks." and the second question | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.mp3) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.1.mp3) |
| The whole call | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.mp3) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.1.mp3) |

What this means for you: gpt-live-1.1 is the calmer partner in a conversation and the slower one; if your users interrupt often or ask short questions, measure the extra half second to two seconds on your own calls. Neither model can tell a remark to someone else, or a TV, from a request; that needs handling in your application.

### Time and cost

| Stage | Sessions per model | Billed seconds, gpt-live-1 | Billed seconds, gpt-live-1.1 |
|---|---|---|---|
| Canary, one question | 1 / 1 | 20 | 21 |
| Voices | 59 / 59 | 200 | 192 |
| Languages | 60 / 60 | 692 | 724 |
| Delegation, one-line instructions | 12 / 6 | 127 | 123 |
| Delegation, recommended structure | 12 / 6 | 194 | 103 |
| Tools | 11 / 11 | 262 | 279 |
| Billing | 2 / 2 | 14 | 13 |
| Calls | 3 / 3 | 406 | 317 |
| Total | 160 / 148 | 1,915 | 1,772 |

gpt-live-1 has twice the delegation sessions because it ran with two wordings. The 3,687 billed seconds, 61.5 minutes, come to 3.07 USD at OpenAI's list price of 0.05 USD per active minute ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)); the Azure pricing page did not show a GPT-Live price when we read it on 10 December 2026, so check the price for your region. The gpt-5.4 tokens, the hosted tools, text to speech and fast transcription come on top; we did not separate them on the bill. The whole run took 34 minutes, from 06:19 to 06:53 UTC; each stage's times are in [`docs/RESULTS.md`](docs/RESULTS.md#when-each-stage-ran).

### What the test does not cover

- Real callers, accents, noise and echo: the caller is clean synthetic speech.
- Accent and voice consistency within a conversation that switches languages: OpenAI names it as an improvement, and we measured pronunciation one language per session.
- WebRTC, standby, SIP and Voice Agents: every session is a WebSocket session.
- Load: at most two sessions at a time per stage case, and 3 calls per model.
- Custom voices and the Decisions delegation in use: neither was exercised (results 1 and 4).
- Other regions, Data Zone deployments and provisioned throughput.

## OpenAI's statements and what we measured

| Statement | Source | What we measured | Holds in the test? |
|---|---|---|---|
| gpt-live-1.1 "transcribes speech more accurately" than gpt-live-1 | [model page](https://developers.openai.com/api/docs/models/gpt-live-1.1), [changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog) | recognition CER on clean speech 0.5% and 0.4%, lower for gpt-live-1.1 in 13 pairs and for gpt-live-1 in 11 ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-speed-were-the-same)) | not visible with clean synthetic speech |
| It improves pronunciation and keeps "a more consistent accent and voice across languages" | same | pronunciation CER 2.3% and 0.9% on the shipping request, lower for gpt-live-1.1 in 22 pairs and for gpt-live-1 in 11; 巴黎 heard as 阿里 in 2 of 3 and 0 of 3 ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-speed-were-the-same)) | yes for pronunciation; accent consistency not measured |
| Describe in plain language when to delegate | [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure) | with the recommended structure 6 of 6 delegations; with the one-line instructions written for gpt-live-1, 2 of 6 ([result 3](#result-3-with-instructions-written-for-gpt-live-1-gpt-live-11-delegated-2-of-6-times-with-the-recommended-prompt-structure-6-of-6)) | yes, with the recommended structure |
| For gpt-live-1, write `Generate <\|SpawnThinking\|>` instead of "Delegate to the backend" | same | inside the recommended structure 6 of 6; in the one-line instructions, silent in 3 of 3 client delegations ([result 3](#result-3-with-instructions-written-for-gpt-live-1-gpt-live-11-delegated-2-of-6-times-with-the-recommended-prompt-structure-6-of-6)) | yes, inside the recommended structure |
| Voice sessions are billed by duration, 0.05 USD per active minute for both models | [model page](https://developers.openai.com/api/docs/models/gpt-live-1.1) | billed by the second with no minimum ([result 5](#result-5-both-models-bill-by-the-second-with-no-minimum)); price not checked against an Azure bill | yes for the billing unit |
| gpt-live-1 is deprecated, shutdown on 1 June 2027, replacement gpt-live-1.1 | [deprecations](https://developers.openai.com/api/docs/deprecations) | applies to OpenAI's platform; on 10 December 2026 the Foundry catalog listed gpt-live-1 as generally available, with inference deprecation on 10 September 2027 | not tested |

## Steps

These steps run the same tests in your own subscription. They create one resource group with a Foundry resource and three deployments, and the last step deletes the group.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your PC | get the code and run the offline tests | `python -m unittest discover -s tests` | 1 minute |
| 2 | your PC | sign in, set the variables, read your quota | `python scripts/foundry.py preflight` | 1 minute |
| 3 | Azure | create the resource group, the Foundry resource and the deployments | `python scripts/foundry.py up` | 2 minutes |
| 4 | Azure | one question to each model | `python scripts/ab_run.py canary` | 1 minute |
| 5 | Azure | the stages | `python scripts/ab_run.py <stage>` | 34 minutes with `--reps 3` |
| 6 | your PC | turn the run into numbers | `python scripts/ab_run.py summary` | 1 minute |
| 7 | Azure | remove what the steps created | `python scripts/foundry.py down` | not measured |

**Prerequisites.** An Azure subscription with quota in a region that offers both model versions as Global Standard (Canada Central on 10 December 2026): 1 concurrent session each of `gpt-live-1` and `gpt-live-1.1`, and 20 (thousand tokens per minute) of `gpt-5.4`. The right to create a resource group, and, if you have no role on the new resource that can call it (Foundry User, Azure AI User or Cognitive Services User), the right to assign roles (Owner, User Access Administrator or Role Based Access Control Administrator). For the pronunciation CER, a second Speech or Foundry resource for fast transcription, on which you have a role that can call Speech, such as Cognitive Services User: in both of our runs the new GPT-Live resource transcribed only part of the answers. Python 3.11 or later and the Azure CLI; tested with Python 3.13.17, Azure CLI 2.91.0, aiohttp 3.14.3 and requests 2.34.2 on Windows 11. The scripts call Azure only with your Microsoft Entra sign-in and read no key.

**Execution boundary.** We ran steps 2 to 6 from these scripts on 10 December 2026 in a new resource group: `preflight`, `up` (which created the resource group, the Foundry resource and the three deployments, and kept an inherited Foundry User role) and `check`, then every stage except the one-line delegation stage, with `--reps 1`. Two things came up. `report_figures.py` stopped because the one-line delegation stage had left no record; we changed it to leave out a stage that did not run, and run again it ended with exit code 0, as every other step did. In `stt`, the new resource transcribed 8 of the 40 answers and the resource in `GPTLIVE_STT_ACCOUNTS` the other 32; one more request to the new resource after the step got HTTP 429 (`TooManyRequests`). `up` did not need to turn key sign-in off, because the new resource came with it off, and it did not assign a role. We did not run step 7. The numbers on this page come from the run of the same day with `--reps 3`, before the scripts were moved into this repository; [`docs/RESULTS.md`](docs/RESULTS.md#the-rehearsal) says what changed in the move and what the rehearsal showed.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry
cd Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

The tests need no sign-in. They rebuild the summary, the language table and the page figures from the records in `results/`, check the audio clips against their hashes and test the scripts' rules, and end with:

```text
Ran 17 tests in <n>s

OK
```

### 2. Sign in and set the variables

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>

$env:GPTLIVE_RESOURCE_GROUP = "<new resource group, used only for this test>"
$env:GPTLIVE_ACCOUNT        = "<globally unique name for the Foundry resource>"
$env:GPTLIVE_REGION         = "canadacentral"
$env:GPTLIVE_OUT            = "out"
python scripts/foundry.py preflight
```

`preflight` changes nothing. It prints your account and, for each model, whether the region offers that version as Global Standard and how much of your quota is used, then `PREFLIGHT=PASS` or `PREFLIGHT=FAIL`:

```text
signed in as <you>, subscription <your subscription>
Foundry resource <your resource> in <your resource group>: does not exist yet
  gpt-live-1 2026-09-10: GenerallyAvailable as GlobalStandard in canadacentral; quota <used> of <limit> used; needs 1 -> OK
  gpt-live-1.1 2026-11-19: Preview as GlobalStandard in canadacentral; quota <used> of <limit> used; needs 1 -> OK
  gpt-5.4 2026-03-05: GenerallyAvailable as GlobalStandard in canadacentral; quota <used> of <limit> used; needs 20 -> OK
PREFLIGHT=PASS
```

Optional variables: `GPTLIVE_BACKEND_CAPACITY` sets the `gpt-5.4` capacity (default 20), `GPTLIVE_BACKEND` the backend deployment name the stages use (default `gpt-5.4`), `GPTLIVE_STT_ACCOUNTS` one or more other Speech or Foundry resources for fast transcription, by the name in `https://<name>.cognitiveservices.azure.com`, comma-separated (see the prerequisites), and `AZURE_CONFIG_DIR` an Azure CLI profile.

### 3. Create the Foundry resource and the deployments

```powershell
python scripts/foundry.py up
python scripts/foundry.py check
```

`up` creates only what is missing and can run again. It ends with:

```text
created resource group <your resource group>
created Foundry resource <your resource>
created deployment gpt-live-1 (2026-09-10, GlobalStandard, capacity 1)
created deployment gpt-live-1.1 (2026-11-19, GlobalStandard, capacity 1)
created deployment gpt-5.4 (2026-03-05, GlobalStandard, capacity 20)
gave you the Foundry User role on the resource; it can take a few minutes to apply
UP=PASS
```

If you already have a role that can call the resource, the role line says `kept your role: <role>`. `check` reads the resource back and ends with `CHECK=PASS` and the GPT-Live endpoint, `wss://<your resource>.openai.azure.com/openai/v1/live/sessions`.

### 4. One question to each model

```powershell
python scripts/ab_run.py canary
```

Each model answers "Hi! In one short sentence, tell me what you can help me with." The script prints one line per model with `"started": true` and the answer, and exits with code 1 if a model did not answer.

### 5. Run the stages

```powershell
python scripts/ab_run.py voices
python scripts/ab_run.py languages
python scripts/ab_run.py stt
python scripts/ab_run.py delegation
python scripts/ab_run.py delegation_template
python scripts/ab_run.py tools
python scripts/ab_run.py billing
python scripts/ab_run.py duplex
```

Each stage prints one line per session and writes `<stage>.json`, plus the events and audio of every session, under `$env:GPTLIVE_OUT`. `languages`, `delegation`, `delegation_template` and `duplex` take `--reps N` (default 3). `stt` transcribes the spoken answers of `languages`; run it again to retry only the answers that failed. A stage refuses to overwrite its own record: to run it again, point `GPTLIVE_OUT` at a new folder. Keep the PC awake; `duplex` keeps a Windows PC from sleeping while it runs.

### 6. Turn the run into numbers

```powershell
python scripts/ab_run.py summary
python scripts/analyze_languages.py
python scripts/report_figures.py
```

They write `summary.json`, `languages_table.json` and `report_figures.json` next to the records; the last ends with `REPORT_FIGURES=PASS <n> sessions, <seconds> billed seconds`, followed by `; no record of: <stage>` when a stage did not run; that stage's numbers are left out. `report_figures.py` reads `duplex_judgement.json` if you write one: the three call events of result 6 that we judged by reading the model's words; without it, those three counts are left out.

### 7. Remove what the steps created

```powershell
python scripts/foundry.py down
```

It deletes the resource group, purges the Foundry resource and ends with `DOWN=PASS` when neither is left. It deletes the whole group, so point `GPTLIVE_RESOURCE_GROUP` at a group that holds nothing else.

### If a step stops

| What you see | What it means | What to do |
|---|---|---|
| `Set the environment variable GPTLIVE_RESOURCE_GROUP, GPTLIVE_ACCOUNT (README, step 2)` | a variable of step 2 is missing | set it and run the step again |
| `NOT OFFERED` or `-> STOP` in a `preflight` line, then `UP=STOP` | the region does not offer that version, or your quota is short | choose another region with `GPTLIVE_REGION`, or free or request quota |
| `Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)` from `ab_run.py` | the variable is not set in this shell | set it as in step 2 |
| `"started": false` with an HTTP 401 or 403 right after step 3 | your new role is not in effect yet | wait a few minutes and run `canary` again |
| `"stt_status": 429` or another status in the `stt` lines | the Speech service refused or throttled the request | run `stt` again; set `GPTLIVE_STT_ACCOUNTS` to another Speech resource if it keeps failing |
| `<stage>.json exists; keep it and name a new stage output instead` or `refusing to overwrite` | the stage already ran into this folder | set `GPTLIVE_OUT` to a new folder |
