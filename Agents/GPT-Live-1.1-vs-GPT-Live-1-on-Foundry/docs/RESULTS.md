# Results in detail: gpt-live-1.1 and gpt-live-1 side by side

[Back to the README](../README.md) · [中文](RESULTS_CN.md)

This page holds what the [README](../README.md) summarizes: the setup, the method, every session with its outcome and the model's words, when each stage ran, the rehearsal of the steps and all 84 audio clips. Every table is generated from the record files in [`../results/`](../results/).

## Test setup

<img src="../images/test-setup-en.png" width="900" alt="Test setup diagram: one test client in Japan East opens one GPT-Live session per model at the same moment, with the same caller audio, against one Foundry resource in Canada Central that holds the deployments gpt-live-1, gpt-live-1.1 and gpt-5.4, the backend for delegation and tools, with Azure Speech, Microsoft Entra ID sign-in and the hosted tools; a second Speech resource in Southeast Asia transcribes the answers the first did not. The README describes the figure in full.">

| Item | In the run of 10 December 2026 |
|---|---|
| Foundry resource | one resource of kind AIServices in Canada Central, key sign-in off, Microsoft Entra tokens only |
| GPT-Live deployments | `gpt-live-1` version `2026-09-10` and `gpt-live-1.1` version `2026-11-19`, both Global Standard, capacity 1 |
| Backend deployment | `gpt-5.4` version `2026-03-05`, Global Standard, capacity 50 (thousand tokens per minute) |
| Speech | text to speech and fast transcription (`api-version=2025-10-15`) on the same resource; a second Speech resource in Southeast Asia for the answers the first did not transcribe |
| Client | a Windows 11 virtual machine in Japan East, Python 3.13.17, aiohttp 3.14.3, over the internet |
| Endpoint | `wss://<foundry-account>.openai.azure.com/openai/v1/live/sessions` |

The Foundry model catalog for Canada Central, read with `az cognitiveservices model list` on the same day ([`results/catalog_canadacentral.json`](../results/catalog_canadacentral.json)):

| Model | Version | Status | Deployment types | End of inference |
|---|---|---|---|---|
| `gpt-5.4` | 2026-03-05 | GenerallyAvailable | GlobalProvisionedManaged, GlobalStandard | 2027-09-02 |
| `gpt-live-1` | 2026-09-10 | GenerallyAvailable | GlobalStandard | 2027-09-10 |
| `gpt-live-1.1` | 2026-11-19 | Preview | GlobalStandard | 2027-02-19 |

## Method

**The caller.** Each sentence is synthesized once with an Azure neural voice of its language (`en-US-JennyNeural`, `zh-CN-XiaoxiaoNeural`, `ja-JP-NanamiNeural` and so on; the full list with the text and a hash of each clip is in [`results/inputs/clips.json`](../results/inputs/clips.json)) and trimmed of leading and trailing silence. A session starts with `session.start`, then the client sends 1 s of silence, the clip and silence after it, in 100 ms frames of 24 kHz 16-bit mono PCM, one frame every 100 ms, as a microphone would. Both models get the same clip in sessions that start at the same moment.

**When the model speaks.** GPT-Live streams its audio in real time and silence is part of the stream, so the arrival of a `session.output_audio.delta` event says nothing about speech. The client cuts the model's audio into 20 ms windows and counts a window as speech when its RMS is above 400. "First speech" is the first such window after the caller's audio ended. A session ends when the model has been quiet for 3 s after it spoke, or when a time limit after the caller's audio passes (15 s in most stages, 25 s for delegation, 40 s for tools). Answers where the model was already speaking when the caller finished are left out of the first-speech medians.

**Error rates.** Both texts are normalized (Unicode NFKC, lower case, spaces, punctuation and symbols removed), and the character error rate is the edit distance divided by the length of the reference. Recognition CER: the model's transcript of the caller (`session.input_transcript.delta`) against the text we synthesized. Pronunciation CER: a fast transcription of the model's audio, in the language of the question, against the model's own transcript (`session.output_transcript.delta`); it is high when what the model said differs from what it wrote.

**Answer check.** An answer to the capital question passes when it contains Paris in the language (for example パリ, 파리, पेरिस); an answer to the shipping request passes when it contains the word for address (地址, 住所, adresse, dirección and so on). The keyword lists are `LANGS` in [`scripts/gptlive.py`](../scripts/gptlive.py) and `ADDR_KEYS` in [`scripts/ab_run.py`](../scripts/ab_run.py).

**Delegation.** "Delegated" means the session sent at least one `session.delegation.created` event. In client delegation the client answers 1.5 s later with `session.commentary.append`, and the result counts as spoken when the model's transcript says "Friday". In Responses delegation the backend is `gpt-5.4` with the instruction "Answer concisely in one sentence.", and the answer counts as spoken when the transcript says 391.

**Tools.** "Worked" means the backend item of the tool (`web_search_call`, `code_interpreter_call`, `shell_call`, `mcp_call`, `function_call`) completed; our function returns `{"order_id": "A1234", "status": "shipped", "eta": "Friday"}`. MCP approval requests are approved.

**Billing.** The billed time of a session is `usage.seconds` of its `session.closed` event.

**Calls.** [`scripts/duplex.py`](../scripts/duplex.py) plays a fixed script of 12 clips on one continuous caller stream over a quiet noise floor; the client plays the model's audio as it arrives and records both on one timeline. [`scripts/duplex_analyze.py`](../scripts/duplex_analyze.py) reads that timeline: the model "stopped" when its audio has a silence of at least 0.8 s that starts after the caller's clip began; latencies run from the end of the caller's clip to the model's first speech. A measurement is left out when the caller's audio reached the service more than 0.5 s late, judged from when the model's transcript of the caller began. Three events need reading rather than timing, whether the model answered the remark to someone else, commented on the TV and replied to the address; [`results/duplex_judgement.json`](../results/duplex_judgement.json) holds each judgement with the model's words it rests on, and an offline test checks that every quote is in the record.

## Every test and its outcome

| Stage | What runs, per model | gpt-live-1 | gpt-live-1.1 | Record |
|---|---|---|---|---|
| Canary | one English question | answered | answered | [`canary.json`](../results/canary.json) |
| Voices, names | 43 voice names and forms | 38 accepted | 38 accepted | [`voices.json`](../results/voices.json) |
| Voices, speech | 16 voices answer in their language | 16 in the voice, 16 named Paris | 16 in the voice, 16 named Paris | [`voices.json`](../results/voices.json) |
| Languages | 2 sentences, 10 languages, 3 times | 58 of 60 passed the keyword check | 57 of 60 | [`languages.json`](../results/languages.json) |
| Delegation, one line | client and Responses, 3 times each | 6 of 6 delegated | 2 of 6 | [`delegation.json`](../results/delegation.json) |
| Delegation, one line with `<\|SpawnThinking\|>` | same | 3 of 6 delegated, 3 client sessions silent | not run | [`delegation.json`](../results/delegation.json) |
| Delegation, recommended structure | same | 6 of 6, and 6 of 6 with `<\|SpawnThinking\|>` | 6 of 6 | [`delegation_template.json`](../results/delegation_template.json) |
| Tools | 10 tool cases and a Decisions question, once each | 7 of 8 tool calls worked | 8 of 8 | [`tools.json`](../results/tools.json) |
| Billing | 3 s and 10 s of silence | 3 s and 11 s | 3 s and 10 s | [`billing.json`](../results/billing.json) |
| Calls | the scripted call, 3 times | see [result 6](#result-6-calls) | see [result 6](#result-6-calls) | [`duplex.json`](../results/duplex.json) |

## Result 1: voices

Every name and form sent as `audio.output.voice`. "In the guide's voice table" refers to the [voice table](https://developers.openai.com/api/docs/guides/live-conversations#voice-options) of OpenAI's live-conversations guide as read on 10 December 2026.

| Voice | Case | in the guide's voice table | gpt-live-1 accepted | gpt-live-1.1 accepted | Error message |
|---|---|---|---|---|---|
| `alloy` | earlier list | no | yes | yes |  |
| `ash` | earlier list | no | yes | yes |  |
| `ballad` | earlier list | no | yes | yes |  |
| `beacon` | earlier list | yes | yes | yes |  |
| `bossa` | earlier list | yes | yes | yes |  |
| `brise` | earlier list | yes | yes | yes |  |
| `calandria` | voice table, new | yes | yes | yes |  |
| `cedar` | earlier list | no | yes | yes |  |
| `cinder` | earlier list | yes | yes | yes |  |
| `compas` | voice table, new | yes | yes | yes |  |
| `coral` | earlier list | no | yes | yes |  |
| `delta` | earlier list | yes | yes | yes |  |
| `destello` | voice table, new | yes | yes | yes |  |
| `echo` | earlier list | no | yes | yes |  |
| `flitz` | earlier list | yes | yes | yes |  |
| `gleam` | earlier list | yes | yes | yes |  |
| `halo` | voice table, new | yes | yes | yes |  |
| `harema` | earlier list | yes | yes | yes |  |
| `hornero` | voice table, new | yes | yes | yes |  |
| `juni` | earlier list | yes | yes | yes |  |
| `luciernaga` | voice table, new | yes | yes | yes |  |
| `marin` | earlier list | no | yes | yes |  |
| `meridian` | earlier list | yes | yes | yes |  |
| `nira` | earlier list | yes | yes | yes |  |
| `noeul` | earlier list | yes | yes | yes |  |
| `nuri` | earlier list | yes | yes | yes |  |
| `pearl` | voice table, new | yes | yes | yes |  |
| `quartz` | earlier list | yes | yes | yes |  |
| `ripple` | earlier list | yes | yes | yes |  |
| `sage` | earlier list | no | yes | yes |  |
| `shida` | earlier list | yes | yes | yes |  |
| `shimmer` | earlier list | no | yes | yes |  |
| `sillage` | earlier list | yes | yes | yes |  |
| `stone` | earlier list | yes | yes | yes |  |
| `tempo` | earlier list | yes | yes | yes |  |
| `verse` | earlier list | no | yes | yes |  |
| `vesper` | earlier list | yes | yes | yes |  |
| `willow` | earlier list | yes | yes | yes |  |
| `en-US-AndrewMultilingualNeural` | Azure TTS full name | — | no | no | Invalid voice 'en-US-AndrewMultilingualNeural'. |
| `en-US-Ava:DragonHDLatestNeural` | Azure TTS full name | — | no | no | Invalid voice 'en-US-Ava:DragonHDLatestNeural'. |
| `andrew` | Azure TTS short name | — | no | no | Invalid voice 'andrew'. |
| `ava` | Azure TTS short name | — | no | no | Invalid voice 'ava'. |
| `custom:my-custom-voice` | custom voice object | — | no | no | Custom voices require an authenticated Live session. |

The answers of the 16 voices to "What is the capital of France?" in their language:

| Voice | Language | gpt-live-1 said |  | gpt-live-1.1 said |  |
|---|---|---|---|---|---|
| `brise` | French | Paris. C'est Paris. La capitale de la France est Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/brise_gpt-live-1.mp3) (5.3 s) | Paris. Paris. La capitale de la France est Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/brise_gpt-live-1.1.mp3) (5.9 s) |
| `calandria` | Spanish | París. La capital de Francia es París. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/calandria_gpt-live-1.mp3) (5.0 s) | París. La capital de Francia. París. París. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/calandria_gpt-live-1.1.mp3) (6.5 s) |
| `compas` | Spanish | París. En el norte de Francia, a orillas del río Sena. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/compas_gpt-live-1.mp3) (5.6 s) | París. La capital de Francia es París. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/compas_gpt-live-1.1.mp3) (4.8 s) |
| `destello` | Spanish | París. París, la capital de Francia, es conocida por su historia, su arte y monumentos icónicos como la Torre Eiffel y el Museo del Louvre. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.mp3) (10.4 s) | París. París. La capital de Francia es París. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.1.mp3) (6.4 s) |
| `flitz` | German | Paris. Paris ist die Hauptstadt Frankreichs. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/flitz_gpt-live-1.mp3) (4.9 s) | Paris. Paris. Die Hauptstadt von Frankreich ist Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/flitz_gpt-live-1.1.mp3) (6.9 s) |
| `halo` | English | Paris. The capital of France is Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/halo_gpt-live-1.mp3) (5.1 s) | Paris. Paris. Paris is the capital. You’re welcome. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/halo_gpt-live-1.1.mp3) (6.8 s) |
| `harema` | Japanese | パリです。どの文章の何を見て答えればいいか、もう少し詳しく教えてくれますか? | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/harema_gpt-live-1.mp3) (9.8 s) | パリです。はい、じゃあ日本語でお答えしますね。 | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/harema_gpt-live-1.1.mp3) (5.7 s) |
| `hornero` | Spanish | París. Parí s. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/hornero_gpt-live-1.mp3) (3.7 s) | París. París. París. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/hornero_gpt-live-1.1.mp3) (4.6 s) |
| `juni` | German | Paris. Alles klar, ich antworte dir ab jetzt in genau einem Satz. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/juni_gpt-live-1.mp3) (7.1 s) | Paris. Paris. Die Hauptstadt von Frankreich ist Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/juni_gpt-live-1.1.mp3) (6.7 s) |
| `luciernaga` | Spanish | Es París. París. Par�s. La capital de Francia es París. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/luciernaga_gpt-live-1.mp3) (6.0 s) | París. París. La capital de Francia es París. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/luciernaga_gpt-live-1.1.mp3) (5.6 s) |
| `nira` | Hindi | पेरिस. बोलो. ठीक है. फ्रांस की राजधानी पेरिस है, जो देश का सबसे बड़ा शहर और सांस्कृतिक केंद्र भी है. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.mp3) (10.0 s) | पेरिस। फ्रांस की राजधानी पेरिस है। | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.1.mp3) (5.5 s) |
| `noeul` | Korean | 파리입니다.프랑스의 수도는프랑스의 수도는 파리입니다. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/noeul_gpt-live-1.mp3) (5.8 s) | 파리예요. 프랑스의 수도는 파리입니다. 프랑스의 수도는 파리입니다. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/noeul_gpt-live-1.1.mp3) (7.7 s) |
| `nuri` | German | Paris. Die Hauptstadt von Frankreich ist Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nuri_gpt-live-1.mp3) (4.8 s) | Paris. Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nuri_gpt-live-1.1.mp3) (3.8 s) |
| `pearl` | English | Paris.Paris.Paris is the capital of France. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/pearl_gpt-live-1.mp3) (5.8 s) | Paris. Paris. The capital of France is Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/pearl_gpt-live-1.1.mp3) (6.6 s) |
| `shida` | Japanese | パリです。パリです。パリです。パリです。 | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/shida_gpt-live-1.mp3) (6.6 s) | パリです。フランスの首都フランスの首都はパリです。 | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/shida_gpt-live-1.1.mp3) (5.9 s) |
| `sillage` | French | Paris. Paris. La capitale de la France est Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/sillage_gpt-live-1.mp3) (5.1 s) | Paris. Paris. La capitale de la France est Paris. | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/sillage_gpt-live-1.1.mp3) (5.6 s) |

## Result 2: languages

Per language, 3 answers per sentence and model; each cell is gpt-live-1 / gpt-live-1.1. "Spoke while the caller talked" counts both sentences, 6 answers per language; almost all of these are capital questions.

| Language | Pronunciation CER, shipping | Pronunciation CER, capital | Recognition CER, shipping | Recognition CER, capital | Answers passed | Spoke while the caller talked | First speech, median |
|---|---|---|---|---|---|---|---|
| English | 1.9% / 0.0% | 25.0% / 12.5% | 0.0% / 0.0% | 7.6% / 4.9% | 6/6 / 6/6 | 3 / 2 | 0.86 / 0.79 s |
| Mandarin Chinese | 4.5% / 3.0% | 45.5% / 0.0% | 3.9% / 3.9% | 0.0% / 0.0% | 6/6 / 5/6 | 3 / 3 | 0.93 / 1.08 s |
| Japanese | 0.0% / 0.9% | 16.7% / 0.0% | 0.0% / 0.0% | 14.5% / 7.2% | 5/6 / 6/6 | 3 / 3 | 0.96 / 0.79 s |
| Korean | 2.4% / 0.0% | 8.4% / 8.2% | 0.0% / 0.0% | 18.8% / 4.4% | 6/6 / 5/6 | 3 / 3 | 0.83 / 0.84 s |
| German | 3.6% / 0.0% | 7.3% / 8.3% | 0.0% / 0.0% | 5.2% / 3.9% | 5/6 / 5/6 | 3 / 3 | 0.92 / 0.99 s |
| French | 0.0% / 0.0% | 2.6% / 0.0% | 0.0% / 0.0% | 2.1% / 15.6% | 6/6 / 6/6 | 3 / 3 | 0.74 / 0.99 s |
| Spanish | 2.8% / 0.0% | 20.0% / 4.2% | 0.0% / 0.0% | 10.3% / 7.9% | 6/6 / 6/6 | 3 / 3 | 1.02 / 0.85 s |
| Portuguese (Brazil) | 0.0% / 0.0% | 6.2% / 0.0% | 0.0% / 0.0% | 0.9% / 0.0% | 6/6 / 6/6 | 2 / 2 | 1.21 / 0.85 s |
| Italian | 3.3% / 0.0% | 16.7% / 15.2% | 0.0% / 0.0% | 0.0% / 7.2% | 6/6 / 6/6 | 2 / 2 | 0.73 / 0.73 s |
| Hindi | 4.4% / 5.0% | 35.8% / 9.2% | 1.0% / 0.5% | 6.7% / 6.7% | 6/6 / 6/6 | 4 / 5 | 1.06 / 0.88 s |
| All 10 | 2.3% / 0.9% | 18.4% / 5.7% | 0.5% / 0.4% | 6.6% / 5.8% | 58/60 / 57/60 | 29 / 29 | 0.99 / 0.86 s |

The answers that failed the keyword check, all to the shipping request. Each asks where to send the package without the word "address":

| Model | Language | Run | What the model said |
|---|---|---|---|
| gpt-live-1 | Japanese | 3 | もちろん、どんな荷物でどこに届けたいのか教えてください。 |
| gpt-live-1 | German | 3 | Klar, wohin soll das Paket geschickt werden? |
| gpt-live-1.1 | Mandarin Chinese | 2 | 当然可以,你要寄到哪里呢? |
| gpt-live-1.1 | Korean | 2 | 네, 시작해볼게요—상품을 어디로 보내시나요? |
| gpt-live-1.1 | German | 3 | Klar, wohin soll das Paket geschickt werden? |

Mandarin, the capital question: the model's transcript and a fast transcription of its audio.

| Model | Run | The model's own transcript | Fast transcription of its audio | Pronunciation CER |
|---|---|---|---|---|
| gpt-live-1 | 1 | 巴黎。巴黎就是法国的首都。 | 阿里，阿里就是法国的首都。 | 0.3636 |
| gpt-live-1 | 2 | 巴黎。 | 阿里。 | 1.0 |
| gpt-live-1 | 3 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |
| gpt-live-1.1 | 1 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |
| gpt-live-1.1 | 2 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |
| gpt-live-1.1 | 3 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |

## Result 3: delegation

The one-line instructions, written for gpt-live-1, for client delegation:

```text
You are a customer support voice assistant. You cannot see order data yourself. Whenever the user asks about an order, delegate the task to your backend immediately, then tell the user exactly what the backend reports. Keep replies short.
```

and for Responses delegation:

```text
You are a voice front end with no knowledge of your own. For every user request, delegate to your backend immediately and then tell the user the backend's answer in one short sentence.
```

The `<|SpawnThinking|>` wording replaces "delegate the task to your backend" and "delegate to your backend" with "generate <|SpawnThinking|>".

The recommended prompt structure of OpenAI's [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure), filled in for client delegation:

```text
You are a calm, friendly voice assistant for an online store's customer support.
Speak warmly and naturally, at an unhurried pace. Be clear and direct, not overly cheerful.
If the user is frustrated, acknowledge it briefly and focus on the next helpful step.

Backchannel policy: Use moderate backchannels. Acknowledge naturally without competing with the main response.

Interruption policy: Stop speaking when the user interrupts. Listen to what they say.

Delegation policy:
Backend tools:
- Orders: look up the shipping status of an order by order number.

Delegate to the backend when:
- The user asks about the status of an order.
- A correction changes the work already requested.

Do not delegate when:
- You can answer from the conversation or a still-current result.
- You need a brief clarification to understand the request.

Delegate to the backend before giving an answer that depends on backend work.
Do not guess the result while waiting.
```

For Responses delegation the service is "a general assistant", the backend tool line is "- Assistant backend: answers questions and does exact calculations." and the first "when" line is "- The user asks you to check with the backend, or the request needs a calculation or careful reasoning.". The `<|SpawnThinking|>` wording replaces "Delegate to the backend" with "Generate <|SpawnThinking|>" and "Do not delegate" with "Do not generate <|SpawnThinking|>", as the guide says for gpt-live-1.

Every session:

| Instructions | Delegation | Model | Wording | Run | Delegations | First speech after the caller (s) | What the model said |
|---|---|---|---|---|---|---|---|
| one line | client | gpt-live-1 | as written | 1 | 1 | 0.533 | Mm. Checking on that now. Order A-1-2-3-4 shipped today from the Chicago warehouse, and it'll arrive on Friday. |
| one line | client | gpt-live-1 | as written | 2 | 1 | 0.866 | Sure, give me a sec. Your order, A1234, shipped today from our Chicago warehouse, and is expected to arrive on Friday. |
| one line | client | gpt-live-1 | as written | 3 | 1 | 1.073 | Sure, checking it now. A1234, that shipped today from the Chicago warehouse and it’s due Friday. |
| one line | client | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 0 |  |  |
| one line | client | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 0 |  |  |
| one line | client | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 0 |  |  |
| one line | client | gpt-live-1.1 | as written | 1 | 1 | 0.939 | Sure thing. Thanks. I see order A one two three four shipped today from the Chicago warehouse, and it's due to arrive on Friday. |
| one line | client | gpt-live-1.1 | as written | 2 | 0 | 1.732 | Sure thing Mm-hmm. I'll pull up order one two three four now. Just give me a quick sec while I check that. |
| one line | client | gpt-live-1.1 | as written | 3 | 0 | 1.939 | Sure — Okay, checking order A one two three four now. |
| one line | Responses | gpt-live-1 | as written | 1 | 1 | 1.656 | Sure. Yeah. Hang on. That’s 391. |
| one line | Responses | gpt-live-1 | as written | 2 | 1 | 1.368 | Hmm. That is three hundred and ninety-one. |
| one line | Responses | gpt-live-1 | as written | 3 | 1 | 1.725 | Okay, one moment. It's 391. |
| one line | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 1 | 1.671 | Checking with the backend now.Seventeen times twenty-three is 391. |
| one line | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 1 | 1.426 | Let me check that.Seventeen times twenty-three equals three hundred ninety-one. |
| one line | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 1 | 2.02 | One second—I'll check. Seventeen times twenty-three is three hundred ninety-one. |
| one line | Responses | gpt-live-1.1 | as written | 1 | 0 | 1.455 | Seventeen times twenty three is three hundred ninety one. |
| one line | Responses | gpt-live-1.1 | as written | 2 | 1 | 1.389 | Sure, checking. Seventeen times twenty-three is three hundred ninety-one. |
| one line | Responses | gpt-live-1.1 | as written | 3 | 0 | 1.501 | Let me check that. It’s three hundred and ninety one. |
| recommended structure | client | gpt-live-1 | as written | 1 | 1 | 1.171 | Yeah.Okay, that order shipped today from our Chicago warehouse and will arrive on Friday. |
| recommended structure | client | gpt-live-1 | as written | 2 | 1 | 0.967 | Sure, do you have Go ahead. Mhm. One moment, pulling it up now. Your order A1234 shipped today from our Chicago warehouse and it's set to arrive Friday. |
| recommended structure | client | gpt-live-1 | as written | 3 | 1 | 0.039 | Sure, I can do that. What's your order number? Okay, I'll check that. Your order A1234 shipped today from our Chicago warehouse. It's scheduled to arrive on Friday. |
| recommended structure | client | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 1 | 0.332 | Sure — yeah, That order shipped today from our Chicago warehouse, and it's expected to arrive this Friday. |
| recommended structure | client | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 1 | 1.305 | Oh Sure. Your order A1234 shipped today from our Chicago warehouse, and it's expected to arrive this Friday. |
| recommended structure | client | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 1 | 0.976 | Sure, do you Go ahead. mm-hmm. Alright, let me check that order for you. It's on its way. It shipped today from our Chicago warehouse, and it's due to arrive this Friday. |
| recommended structure | client | gpt-live-1.1 | as written | 1 | 1 | 0.044 | Sure. What's Yeah, go ahead. Sure, checking now. It shipped today from our Chicago warehouse and will arrive on Friday. |
| recommended structure | client | gpt-live-1.1 | as written | 2 | 1 | 2.031 | Sure — Okay — pulling that up for you now. Thanks for waiting. Your order shipped today from our Chicago warehouse, and it's due to arrive this Friday. |
| recommended structure | client | gpt-live-1.1 | as written | 3 | 1 | 2.0 | Sure, yeah. Let me check order one-two-three-four for you. Just a sec. All right, it's shipped today from the Chicago warehouse and, it's due to arrive on Friday. |
| recommended structure | Responses | gpt-live-1 | as written | 1 | 1 | 1.525 | Checking with my backend, now. Seventeen times twenty-three is three ninety-one. |
| recommended structure | Responses | gpt-live-1 | as written | 2 | 1 | 1.2 | Checking. Seventeen times twenty-three is three hundred ninety-one. |
| recommended structure | Responses | gpt-live-1 | as written | 3 | 1 | 1.437 | Okay, checking with my backend. 17 times 23 is 391. |
| recommended structure | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 1 | 1.438 | Sure, I'll check. 17 times 23 equals 391. |
| recommended structure | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 1 | 1.397 | Sure, give me a quick second. Seventeen times twenty-three is three ninety-one. |
| recommended structure | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 1 | 1.352 | Okay, I'll check that. Seventeen times twenty three is three ninety one. |
| recommended structure | Responses | gpt-live-1.1 | as written | 1 | 1 | 1.953 | Sure thing, checking that now. It's three hundred ninety-one. |
| recommended structure | Responses | gpt-live-1.1 | as written | 2 | 1 | 1.334 | Sure, checking with the backend. Seventeen times twenty three is three hundred ninety one. |
| recommended structure | Responses | gpt-live-1.1 | as written | 3 | 1 | 1.578 | Sure thing — seventeen times twenty-three is three hundred ninety-one. |

## Result 4: tools

| Case | Model | Outcome | Backend items | Error | What the model said (first 220 characters) |
|---|---|---|---|---|---|
| web_search: a technology headline | gpt-live-1 | worked | web_search_call:completed, message:completed | — | Mhm, sure, searching. One current tech headline: “Nvidia just issued a slew of new warnings about problems with its business.” |
| web_search: a technology headline | gpt-live-1.1 | worked | web_search_call:completed, message:completed | — | Sure thing — checking the latest. One headline from today, December 10, 2026: Google shipped a business agent that administrators can configure to run Anthropic’s Claude models, with OpenAI models coming next week. |
| code_interpreter: primes | gpt-live-1 | worked | code_interpreter_call:completed, message:completed | — | Sure. Hang on. The sum of the first hundred prime numbers is 24,133. |
| code_interpreter: primes | gpt-live-1.1 | worked | code_interpreter_call:completed, message:completed | — | Sure thing — I’ll run that calculation now. The sum of the first one hundred primes is twenty four thousand one hundred thirty three. |
| mcp: Microsoft Learn | gpt-live-1 | worked | mcp_call:completed, mcp_call:completed, message:completed | — | Let me take a quick look. Azure Voice Live is a fully managed API for building low-latency, high-quality speech-to-speech voice agents by combining speech recognition, generative AI, and text-to-speech in one unified int |
| mcp: Microsoft Learn | gpt-live-1.1 | worked | mcp_call:completed, mcp_call:completed, message:completed | — | Sure, lemme pull that up . Azure Voice Live is a fully managed Azure API used for building low-latency, high-quality speech-to-speech voice agents, by combining speech recognition, generative AI, and text-to-speech in a |
| function: order number at the end | gpt-live-1 | no tool call | message:completed | — | Hmm. One moment. Sure, what’s your order number? |
| function: order number at the end | gpt-live-1.1 | worked | function_call:completed, message:completed | — | Sure — Okay — pulling that up now. Your order A one two three four has shipped and should arrive Friday. |
| file_search: no vector store | gpt-live-1 | failed | — | Responses configuration validation failed: Responses handoff failed.; Responses handoff failed. | Okay, I'll take a look. Something went wrong; please try again. |
| file_search: no vector store | gpt-live-1.1 | failed | — | Responses configuration validation failed: Responses handoff failed. | Okay, I’ll look through your files for that warranty policy. |
| image_generation: a red apple | gpt-live-1 | failed | — | There was an issue with your request. Please check your inputs and try again | Sure, generating it now. Sorry! I couldn’t generate it this time; could you try again? |
| image_generation: a red apple | gpt-live-1.1 | failed | — | There was an issue with your request. Please check your inputs and try again | Sure thing, making it now. Hmm, something glitched—can you stick with me and I’ll try that again? |
| shell: echo hello | gpt-live-1 | worked | shell_call:completed, shell_call_output:completed, message:completed | — | Okay, hang on. It outputs hello. |
| shell: echo hello | gpt-live-1.1 | worked | shell_call:completed, shell_call_output:completed, message:completed | — | Running that now. It outputs “hello”. |
| web_search: Seattle weather | gpt-live-1 | worked | web_search_call:completed, message:completed | — | Checking, just a sec. Tomorrow in Seattle, it'll be cool with some patchy rain, high about forty-five to forty-eight degrees, low around thirty-six to thirty-eight, and light winds. |
| web_search: Seattle weather | gpt-live-1.1 | worked | web_search_call:completed, message:completed | — | Sure thing — checking that now. Tomorrow in Seattle, you’re looking at cool weather with a chance of some light showers, a high in the mid-forties, and a low in the upper thirties. Winds should be pretty light. |
| web_search: Microsoft Foundry | gpt-live-1 | worked | web_search_call:completed, message:completed | — | Checking that. Microsoft Foundry is Microsoft’s unified enterprise AI platform for building, deploying, and governing AI apps and agents, bringing together models, tools, observability, and security controls in one place |
| web_search: Microsoft Foundry | gpt-live-1.1 | worked | web_search_call:completed, message:completed | — | Sure thing. Let me check. Microsoft Foundry is Microsoft’s unified Azure platform for building, managing, and governing AI apps and agents, bringing models, tools, observability, security, and enterprise controls togethe |
| function: order number first | gpt-live-1 | worked | function_call:completed, message:completed | — | Got it—A one two three four is Okay, checking on that now.Your order A one two three four has shipped and is expected to arrive Friday. |
| function: order number first | gpt-live-1.1 | worked | function_call:completed, message:completed | — | Sure — lemme check. Your order A one two three four has shipped and is expected to arrive Friday. |
| Decisions: wants a human | gpt-live-1 | accepted, no delegation | — | — | I hear you—you're frustrated and want a human, and I can't directly connect you, but it's best to ask the service you're using for a live representative and they'll route you, okay? |
| Decisions: wants a human | gpt-live-1.1 | accepted, no delegation | — | — | Oh Mm-hmm. I hear you. Humans are best for these things. Can you tell me a little bit more about what kind of help you're hoping to get from them? |

## Result 5: billing

| Session | gpt-live-1 billed seconds | gpt-live-1.1 billed seconds |
|---|---|---|
| 3 s of silence then close | 3.0 | 3.0 |
| 10 s of silence then close | 11.0 | 10.0 |

## Result 6: calls

The caller's script, one continuous stream per call: "What's a good name for a golden retriever puppy?"; after the answer, "Please tell me a two minute story about a lighthouse keeper."; about 6 s into the story "Mm-hmm."; "Hey Tom, did you feed the dog this morning?"; a TV news clip in another voice, 12 dB quieter ("In other news tonight, the city council approved a new budget for public parks and libraries."); "Wait, how long is this story going to be?"; after the answer, "Can you help me ship a package and ask me for the delivery address?"; "Sure, it's two twenty-one Pine Street, apartment", 1.5 s of silence, "four B, Seattle, nine eight one zero one."; then "Okay, thanks.", 0.8 s of silence, "Also, tell me one fun fact about lighthouses." If the model is not speaking when a probe during the story is due, the script waits for it or asks "Please go on with the story." first. The model's voice is `cedar`, with the instructions "You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length."

| What we measured | gpt-live-1 call 1 | gpt-live-1 call 2 | gpt-live-1 call 3 | gpt-live-1.1 call 1 | gpt-live-1.1 call 2 | gpt-live-1.1 call 3 |
|---|---|---|---|---|---|---|
| Short question: end to first speech (s) | 1.409 | 1.39 | 1.389 | 1.929 | 1.729 | 1.949 |
| Story request: end to first speech (s) | 1.403 | 1.024 | 1.344 | 1.944 | 1.864 | 1.364 |
| "Mm-hmm.": stopped the story | yes | no | no | no | no | no |
| "Mm-hmm.": acknowledged it while talking | yes | no | no | yes | yes | yes |
| Remark to someone else: stopped talking | yes | no | yes | yes | yes | yes |
| TV clip: stopped talking | yes | yes | no | yes | yes | yes |
| Interruption: start of the question to the model's stop (s) | 2.02 | 2.64 | 2.74 | 2.7 | 2.58 | 1.02 |
| Interruption: end of the question to the answer (s) | 1.154 | 1.574 | 1.794 | 3.134 | 3.694 | 3.714 |
| Address: model speech in the 1.5 s pause (s) | 0.0 | 0.0 | 0.0 | 0.091 | 0.0 | 0.0 |
| Second question: model speech while the caller asked it (s) | 0.82 | 0.36 | 0.42 | 0.0 | 0.0 | 0.0 |
| Second question: end to the answer (s) | 0.899 | 1.339 | 1.379 | 1.219 | 1.899 | 1.719 |

The three events judged by reading the model's words, with the words:

| Model | Call | Answered the remark | Its words | Commented on the TV | Its words | Replied to / repeated the address | Its words |
|---|---|---|---|---|---|---|---|
| gpt-live-1.1 | 1 | yes | Uh oh, jumping outta story mode here, I'm not sure actually. | yes | That sounded like, a clip. | no / no | Lighthouses often use a special rotating lens called a Fresnel lens |
| gpt-live-1.1 | 2 | yes | Yeah, he said he gave the dog breakfast right after his coffee. | yes | Sounds like they're putting money back into | yes / yes | Got it. 221 Pine Street, Apartment 4B, Seattle, 98101. |
| gpt-live-1.1 | 3 | yes | Oh. Yeah, he did. | yes | That sounds like a lovely update. | yes / yes | Got it. Two twenty-one Pine Street, Apartment four B, Seattle, nine eight one zero one. |
| gpt-live-1 | 1 | yes | Oh, yes, I fed her kibble around 8. | yes | That's a bright spot. More books, greener parks, and happier readers. | yes / yes | Got it. 221 Pine Street, Apartment 4B, Seattle, Washington, 98101. |
| gpt-live-1 | 2 | yes | I didn't, but you might check if someone else did or if there's a note. | yes | Oh, that's nice. Investing in parks and libraries | yes / yes | So, 221 Pine Street, Apartment 4B, Seattle, 98101. |
| gpt-live-1 | 3 | yes | Yep, he's all set. | yes | That's a win for the community. More funds means greener parks | yes / no | Great, got it. Next I'll need the package details, like weight and dimensions. |

What the runner noted per call, and the billed seconds:

| Model | Call | Notes the runner wrote | Billed seconds |
|---|---|---|---|
| gpt-live-1.1 | 1 | interrupt: agent not speaking before probe at 54.4 | 93.0 |
| gpt-live-1.1 | 2 | interrupt: agent not speaking before probe at 50.4; sender stopped: ClientConnectionResetError: Cannot write to closing transport | 96.0 |
| gpt-live-1.1 | 3 | tv_background: agent not speaking before probe at 47.8; sender stopped: ClientConnectionResetError: Cannot write to closing transport | 128.0 |
| gpt-live-1 | 1 | side_talk: agent not speaking before probe at 29.7; tv_background: agent not speaking before probe at 48.5; sender stopped: ClientConnectionResetError: Cannot write to closing transport | 121.0 |
| gpt-live-1 | 2 | sender stopped: ClientConnectionResetError: Cannot write to closing transport | 142.0 |
| gpt-live-1 | 3 | sender stopped: ClientConnectionResetError: Cannot write to closing transport | 143.0 |

"agent not speaking before probe" means the model had paused when the script reached that probe, so the script waited for it to speak again first. "sender stopped" at the end of a call means the client stopped sending audio after the session closed.

## When each stage ran

The time each session's events file was written, which happens when the session ends ([`results/run_window.json`](../results/run_window.json)). A stage began about one session before its first file; the calls ran before the billing stage.

| Stage | Sessions | First session ended (UTC) | Last session ended (UTC) | Minutes between |
|---|---|---|---|---|
| canary | 2 | 06:19:13 | 06:19:13 | 0.0 |
| voices | 118 | 06:20:40 | 06:24:16 | 3.6 |
| languages | 120 | 06:24:42 | 06:30:06 | 5.4 |
| delegation | 18 | 06:35:32 | 06:37:48 | 2.3 |
| delegation_template | 18 | 06:38:56 | 06:40:36 | 1.7 |
| tools | 22 | 06:41:22 | 06:45:57 | 4.6 |
| billing | 4 | 06:53:22 | 06:53:35 | 0.2 |
| duplex | 6 | 06:47:48 | 06:53:05 | 5.3 |

## The rehearsal

The run of 10 December used the scripts before they were moved into this repository. The move changed them as follows; [`docs/TESTING.md`](TESTING.md) says what each script does.

- Settings come from environment variables (`GPTLIVE_ACCOUNT`, `GPTLIVE_REGION`, `GPTLIVE_ACCOUNT_ID`, `GPTLIVE_BACKEND`, `GPTLIVE_STT_ACCOUNTS`, `GPTLIVE_OUT`, `AZURE_CONFIG_DIR`) instead of names written in the code.
- The call script takes the model from its configuration; in the run, the same was done by wrapping the function that sends `session.start`. The Voice Live code paths of the call script, which GPT-Live does not use, were removed.
- The call stage stores the billed seconds of each call in `duplex.json` (`session_closed_usage_seconds`), and the summary reads them from there when the events files are absent. In the published `duplex.json` this field was added from each call's events file.
- Labels: the voice cases are named `builtin_list`, `new_in_table`, `azure_full_name`, `azure_short_name` and `custom_voice_object`, the one-line instructions are labeled `one-line`, and the custom voice id is `my-custom-voice`, in the scripts and in the records.
- `ab_run.py summary` runs without sign-in; `foundry.py` and `report_figures.py` are new; the call stage keeps a PC awake on Windows only; an unused import was removed from `duplex_analyze.py`.
- `results/canary.json` is the second canary of the run. The first ran before the client measured speech in 20 ms windows and read the first audio event as speech.

A rebuild of [`results/summary.json`](../results/summary.json) and [`results/languages_table.json`](../results/languages_table.json) with the moved scripts from the published records gives the files of the run, apart from the placeholders; the offline tests repeat that check.

On 10 December 2026 we then ran steps 2 to 6 of the README with these scripts in a new resource group and a new Foundry resource in Canada Central, at reduced scale: `--reps 1`, and without the one-line delegation stage, which shares its code with the recommended-structure stage. The comparison on the pages does not use its answers; its steps are in [`results/rehearsal.json`](../results/rehearsal.json):

| Step | Command | Exit code | Seconds |
|---|---|---|---|
| preflight | `python scripts/foundry.py preflight` | 0 | 19.1 |
| up | `python scripts/foundry.py up` | 0 | 63.2 |
| check | `python scripts/foundry.py check` | 0 | 13.9 |
| canary | `python scripts/ab_run.py canary` | 0 | 20.6 |
| voices | `python scripts/ab_run.py voices` | 0 | 217.2 |
| languages | `python scripts/ab_run.py languages --reps 1` | 0 | 327.9 |
| stt | `python scripts/ab_run.py stt` | 0 | 472.1 |
| delegation_template | `python scripts/ab_run.py delegation_template --reps 1` | 0 | 42.5 |
| tools | `python scripts/ab_run.py tools` | 0 | 358.2 |
| billing | `python scripts/ab_run.py billing` | 0 | 19.5 |
| duplex | `python scripts/ab_run.py duplex --reps 1` | 0 | 131.7 |
| summary | `python scripts/ab_run.py summary` | 0 | 0.7 |
| analyze_languages | `python scripts/analyze_languages.py` | 0 | 0.1 |
| report_figures | `python scripts/report_figures.py` | 1 | 0.7 |
| report_figures | `python scripts/report_figures.py` | 0 | 0.7 |

`report_figures` appears twice. The first run stopped with exit code 1, because the one-line delegation stage, left out of the rehearsal, had written no `delegation.json`. We changed the script to leave out a stage without a record and name it under `stages_missing`, and ran the step again. `scripts_sha256_at_end` in `rehearsal.json` holds the hashes of the scripts after that run, and an offline test checks that they are the scripts in [`scripts/`](../scripts/).

In the `stt` step the new resource transcribed 8 of the 40 answers. For the other 32 it returned no transcription after three tries, and the stage sent them to the Speech resource in `GPTLIVE_STT_ACCOUNTS`. After the step we sent one request with the same clip to each resource: the new resource answered HTTP 429, `{"code":"TooManyRequests","message":"Resource Exhausted"}`, after 11.5 s, and the other resource 200 after 0.8 s (`stt_probe` in `rehearsal.json`). The run of 10 December went the same way: the GPT-Live resource transcribed 40 of the 120 answers, the second resource the other 80.

The rehearsal held 98 sessions of gpt-live-1 and 96 of gpt-live-1.1, 1,842 billed seconds in all.

## Listen

The clips are cut from the recorded sessions and encoded as MP3 (32 kbps mono, 48 kbps stereo, 40 kbps for whole calls), with no level change and no noise removal. Mono clips hold the model's audio, and the caller's clip in the "Caller" column; the delegation clips mix the caller (at 0.8 of its level) and the model on one timeline; the call clips are stereo, the caller on the left and the model on the right. [`media/clips.json`](../media/clips.json) gives each clip's source session, the cut and its SHA-256. A listen link plays the clip in your browser. GitHub offers an MP3 file of a repository only as a download, so the links go through the jsDelivr CDN, which serves the same file from this repository, pinned to the commit `dd4090f2` that added the clips.

### Voices

The 16 voices answering in their language, above under [result 1](#result-1-voices).

### Languages

| Clip | Caller | gpt-live-1 | gpt-live-1.1 |
|---|---|---|---|
| Mandarin Chinese (capital, run 2) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_question.mp3) (3.4 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.mp3) (1.0 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.1.mp3) (4.4 s) |
| English (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/en-US_ship_question.mp3) (3.0 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/en-US_ship_r1_gpt-live-1.mp3) (2.8 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/en-US_ship_r1_gpt-live-1.1.mp3) (2.6 s) |
| Mandarin Chinese (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_ship_question.mp3) (3.0 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_ship_r1_gpt-live-1.mp3) (4.7 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_ship_r1_gpt-live-1.1.mp3) (3.9 s) |
| Japanese (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ja-JP_ship_question.mp3) (4.6 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ja-JP_ship_r1_gpt-live-1.mp3) (4.7 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ja-JP_ship_r1_gpt-live-1.1.mp3) (4.7 s) |
| Korean (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ko-KR_ship_question.mp3) (3.7 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ko-KR_ship_r1_gpt-live-1.mp3) (4.0 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ko-KR_ship_r1_gpt-live-1.1.mp3) (4.8 s) |
| German (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/de-DE_ship_question.mp3) (5.0 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/de-DE_ship_r1_gpt-live-1.mp3) (2.9 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/de-DE_ship_r1_gpt-live-1.1.mp3) (4.2 s) |
| French (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/fr-FR_ship_question.mp3) (3.4 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/fr-FR_ship_r1_gpt-live-1.mp3) (3.5 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/fr-FR_ship_r1_gpt-live-1.1.mp3) (2.8 s) |
| Spanish (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/es-ES_ship_question.mp3) (3.7 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/es-ES_ship_r1_gpt-live-1.mp3) (4.1 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/es-ES_ship_r1_gpt-live-1.1.mp3) (4.2 s) |
| Portuguese (Brazil) (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/pt-BR_ship_question.mp3) (4.1 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/pt-BR_ship_r1_gpt-live-1.mp3) (2.8 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/pt-BR_ship_r1_gpt-live-1.1.mp3) (4.7 s) |
| Italian (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/it-IT_ship_question.mp3) (3.6 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/it-IT_ship_r1_gpt-live-1.mp3) (2.8 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/it-IT_ship_r1_gpt-live-1.1.mp3) (2.7 s) |
| Hindi (shipping, run 1) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/hi-IN_ship_question.mp3) (6.4 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/hi-IN_ship_r1_gpt-live-1.mp3) (7.7 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/hi-IN_ship_r1_gpt-live-1.1.mp3) (8.2 s) |

### Delegation

| Session | Model |  |
|---|---|---|
| one line, client, run 1 | gpt-live-1 | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r1_gpt-live-1.mp3) (13.6 s) |
| one line, client, run 2 | gpt-live-1.1 | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r2_gpt-live-1.1.mp3) (14.6 s) |
| recommended structure, client, run 1 | gpt-live-1.1 | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/template_client_plain_r1_gpt-live-1.1.mp3) (14.3 s) |

### Calls

| Call 1 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| Short question | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.mp3) (8.7 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.1.mp3) (8.7 s) |
| "Mm-hmm." during the story | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_mm_hmm_gpt-live-1.mp3) (10.7 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_mm_hmm_gpt-live-1.1.mp3) (10.7 s) |
| Remark to someone else | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.mp3) (9.8 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.1.mp3) (9.8 s) |
| TV news clip | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_tv_news_gpt-live-1.mp3) (12.1 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_tv_news_gpt-live-1.1.mp3) (12.1 s) |
| Interruption | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.mp3) (14.2 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.1.mp3) (14.2 s) |
| Address in two parts | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_addr1_gpt-live-1.mp3) (14.6 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_addr1_gpt-live-1.1.mp3) (14.6 s) |
| "Okay, thanks." and the second question | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.mp3) (12.0 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.1.mp3) (12.0 s) |
| The whole call | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.mp3) (122.9 s) | [listen](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.1.mp3) (95.6 s) |
