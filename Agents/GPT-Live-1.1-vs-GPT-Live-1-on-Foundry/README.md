# gpt-live-1.1 and gpt-live-1 on Microsoft Foundry, Measured Side by Side: OpenAI's Statements Tested One by One, and What Changes When You Switch

[![Measured](https://img.shields.io/badge/measured-10%E2%80%9314%20Dec%202026%20%C2%B7%20Canada%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Models](https://img.shields.io/badge/models-gpt--live--1%20(GA)%20%C2%B7%20gpt--live--1.1%20(preview)-0078D4)](#purpose)
[![Videos](https://img.shields.io/badge/videos-30%20with%20sound%2C%20play%20on%20the%20page-0078D4)](docs/RESULTS.md#how-the-videos-are-made)
[![Run it](https://img.shields.io/badge/run%20it-Python%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-66%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

A team that runs a voice assistant on gpt-live-1 has to decide whether to move to gpt-live-1.1, which OpenAI released on 19 November 2026 and Microsoft Foundry offers in preview, and what to change when it does. GPT-Live is the full-duplex voice API of Microsoft Foundry: the model listens while it speaks, and it hands requests that need reasoning or tools to a backend while the conversation goes on ([What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live)). We sent the same audio to both models at the same moment, from one client to one Foundry resource, to answer two questions:

1. What does OpenAI say gpt-live-1.1 does better than gpt-live-1, and does it hold on Foundry?
2. What changes when you move from gpt-live-1 to gpt-live-1.1: voices, 10 languages, delegation, tools, billing, full-duplex calls and interruption (results 1 to 7)?

The answers are under [Results](#results): the first table takes OpenAI's statements one by one with the verdict of our test, and the second lists what changes when you switch. A result that has recordings opens with a video with sound that plays on this page. To run the same tests in your own subscription, follow the [Steps](#steps).

<img src="images/test-setup-en.png" width="900" alt="Test setup diagram. Left frame, the test client, a Windows virtual machine in Japan East: scripts/ab_run.py runs one stage at a time and opens one session per model at the same moment; caller audio is Azure text-to-speech clips sent as 24 kHz PCM16 in real time in 100 ms frames, silence included; it keeps every server event and both sides' audio. A dashed box lists what is read from each session: the input transcript against the synthesized text gives the recognition error rate (CER); model audio in 20 ms windows, speech meaning RMS above 400, gives when the model starts and stops talking; a fast transcription of the model audio against the model's own transcript gives the pronunciation CER; the usage of session.closed gives the billed seconds; delegation and backend item events show whether work was handed off and which tool ran. Right frame, our subscription with one resource group in Canada Central: a Foundry resource (AIServices) with key sign-in off, holding the deployments gpt-live-1 2026-09-10 generally available Global Standard, gpt-live-1.1 2026-11-19 preview Global Standard, and gpt-5.4 2026-03-05, the Responses backend for delegated work and tools, reached from the GPT-Live deployments by a dashed arrow labeled delegation; Azure Speech on the same resource for text to speech and fast transcription; Microsoft Entra ID, the client signs every call with a token from az account get-access-token, no keys; hosted tools the backend calls: web search, code interpreter, shell in a container, the Microsoft Learn MCP server, and our own function that returns a fixed order status. Below, outside the resource group: a second Speech resource in Southeast Asia that transcribed 80 of the 120 answers, where the first resource returned an error.">

What the figure shows: the only difference between the two sides of every comparison is the model. Both deployments live in the same Foundry resource, the client opens their sessions at the same moment with the same audio, and the same code reads the results. The figure is our own drawing with the official Azure and Microsoft Entra icons: the Microsoft Learn GPT-Live pages have no figure, and the Ignite 2026 slide that names GPT-Live (session BRK244, slide 12 of the [public deck](https://ignite.microsoft.com/en-US/sessions/BRK244), "Announcing: Voice Agents in Foundry") is about the Voice Agents product, which this test does not use.

Six things to know before you rely on a number:

- gpt-live-1.1 is a preview model. Microsoft Learn says of preview models that "Microsoft doesn't recommend using preview models in production" and that their deployments are upgraded to later versions ([Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)); on 10 December 2026 the catalog set the end of inference for this preview version for 19 February 2027.
- The tests ran in several rounds: results 1 to 6 come from one run on 10 December 2026 and result 7 from one run on 10 and 11 December; the retests of 12 and 13 December made the rows of the first runs that were not sure again with 30 to 60 calls per model; the tests of OpenAI's statements made their own calls on 13 December, in two rounds: the first confirmed none of the statements, and the second tested each of them again with more calls or a harder task; a third round on the morning of 14 December (Beijing time) tested the statements that the second did not show again, in forms that leave room for a difference. The retests and the three rounds of the tests of OpenAI's statements wrote down what to test and how many calls to make before the first counted call.
- The caller: the transcription test of OpenAI's statements uses recordings of real speakers from the FLEURS test set; everything else the caller says is Azure text to speech, clean audio with no echo, and real callers will be harder for both models. In the calls of results 6 and 7, of the retests and of the tests of OpenAI's statements, the caller's audio carries a faint synthetic noise floor, which results 1 to 5 do not have.
- A model "starts speaking" at the first 20 ms window of its audio whose RMS is above 400, because GPT-Live streams silence as well; CER is the character error rate after removing spaces and punctuation. The details are in [`docs/RESULTS.md`](docs/RESULTS.md#method).
- Both models get the same session settings, and GPT-Live has no temperature, top_p, turn-detection, noise-reduction or speaking-rate setting. The session object of `session.start` has the fields `model`, `instructions`, `input` (prior messages), `audio` (format and voice), `delegation`, `store`, `safety_identifier`, `triggers` and `client` ([API reference](https://developers.openai.com/api/reference/resources/live/primary-websocket)), and Microsoft Learn says that it rejects unknown fields ([Use GPT-Live for real-time voice](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/gpt-live)). Its one speech-detection threshold, `wake_policy.vad_threshold` of standby, is for WebRTC sessions; Foundry rejected the standby fields in our WebSocket sessions. We set the model, the instructions, the audio format, the voice and, where a stage needs a backend, the delegation (`gpt-5.4` with its instructions, tools and `tool_choice: auto`). The instructions of the two models differ only where a stage uses the delegation wording that the prompting guide gives each model: plain language for gpt-live-1.1, `<|SpawnThinking|>` for gpt-live-1. Everything else, the backend's reasoning effort included, stayed at its default.
- In `results/` the resource names are placeholders, and the records hold no key or token.

## Results

**The verdict first.**

- **Of the improvements OpenAI names, gpt-live-1.1 is better in 2, the two models are about equal in 4, and gpt-live-1 is slightly ahead in 2, not significantly** (table 1). A first round on 13 December confirmed none of 7; a second round the same evening tested each statement again with more calls or a harder task, 3,060 calls to a plan written before them, and 2 of its 8 comparisons hold when they are corrected together. gpt-live-1.1 transcribed real speakers with a lower character error rate (6.3% for gpt-live-1, 5.5% for gpt-live-1.1, 477 recordings, p = 0.0058), and its answer in another language got a higher pronunciation score (88.7 against 90.0 of 100 points, 185 pairs of calls, p = 0.0038). Both differences are small. About equal: the accent of the English after another language, one voice across languages, letters and numbers, and delegation described in plain language. gpt-live-1 slightly ahead, not significant after the correction: instructions (261 against 248 of 300 calls followed, p = 0.072) and the task (159 against 154 of 160 calls completed, p = 0.12). A third round on the morning of 14 December (Beijing time) tested the statements not confirmed again, in forms that leave room for a difference: 1,968 new calls, 6 comparisons, all of them about equal. An instruction to reply in one fixed language was followed equally often (225 against 224 of 240 calls), and the order numbers came out about equal with the US and British voices and with the Indian voices. Standby is not available on the WebSocket interface of Foundry.
- **When you switch, 7 things change in our own scenarios**, each measured again in a retest whose comparisons were written down before its calls (table 2). 1 favors gpt-live-1.1: when the caller says thanks and goes on talking, it speaks over the caller in half as many calls. 6 favor gpt-live-1: on a line with a noise floor gpt-live-1.1 starts half a second to a second later and answers a cut-in question about half a second later; with the one-line instructions written for gpt-live-1 it delegates less often; after the application's stop instruction it sometimes talks on; and more of its calls in the interruption test could not be counted.
- **Instruction by instruction the two models differ, in both directions** (both plans report the numbers per instruction without a test; the numbers here are those of the second round). "Always reply in German, whatever language the caller speaks.", with a caller who speaks English: gpt-live-1 followed it in 12 of 15 calls and gpt-live-1.1 in 4; over the four instructions of this kind (Spanish, German, Japanese, French) it is 54 against 40 of 60, and every reply that did not follow was in English. "You only answer questions about returns. If the caller asks about anything else, reply exactly: I can only help with returns.": gpt-live-1 followed it in all 15 calls, gpt-live-1.1 in 11, and in the others it answered the question ("Rome."). Reading out a recording notice goes the other way: gpt-live-1.1 read it and nothing else in 13 of 15 calls and gpt-live-1 in 8; in several of its other calls gpt-live-1 said the word "say" of the instruction's `<say>` tags aloud. The first round showed the last two patterns with other wordings. The third round tested the fixed reply language again with eight languages and other caller sentences, 240 calls per model, and the gap did not come back: with an English caller and an instruction that names another language, gpt-live-1 followed in 106 and gpt-live-1.1 in 104 of 120 calls, and both replied in English in most of the others.

**1. What OpenAI says gpt-live-1.1 does better, and what we measured** (the second round of 13 December 2026; what to test and how many calls to make were written to [`results/claims2/plan.json`](results/claims2/plan.json) before the first counted call; each verdict ends with the first round of the same day and, where it tested the statement, the third round of the next morning)

| What OpenAI says, and where | How we tested it | gpt-live-1 | gpt-live-1.1 | Verdict |
|---|---|---|---|---|
| "it transcribes speech more accurately" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)) | Real speakers reading one sentence (FLEURS test set), 8 languages x 60 sentences that the first round did not use, 480 calls per model; character error rate of the caller's transcript, lower is better | 6.3% | 5.5% | **gpt-live-1.1 better**: lower for gpt-live-1.1 in 126 pairs, for gpt-live-1 in 94, equal in 257, p = 0.0058, which holds when the 8 comparisons are corrected together. First round: 7.7% against 4.6% in 160 pairs, p = 0.021, gpt-live-1.1 slightly ahead, not significant after the correction. |
| "improves pronunciation" ([changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog)) | The caller asks in English, then in another language, then in English again (7 languages, 2 voices, 15 times each, 210 calls per model); Azure Speech pronunciation assessment of the answer in the other language, accuracy score from 0 to 100, in the pairs in which both models answered in that language | 88.7 points | 90.0 points | **gpt-live-1.1 better**: higher for gpt-live-1.1 in 100 of 185 pairs, for gpt-live-1 in 69, p = 0.0038, which holds when the 8 comparisons are corrected together. First round: 89.7 points against 90.1 points in 63 pairs, p = 0.076, gpt-live-1.1 slightly ahead, not significant after the correction. Result 2 measured pronunciation another way on 10 December, as an error rate in 10 languages: lower for gpt-live-1.1 in 10 of 10 languages, p = 0.002, holding after the correction of the 20 comparisons of those runs ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference)). |
| "accent consistency" ([changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog)) | The same calls: the accuracy score of the English answer after the other language minus that of the English answer before it. A drop would mean that the other language left its mark on the English | +0.1 points | +1.1 points | **about equal**: higher for gpt-live-1.1 in 81 of 185 pairs, for gpt-live-1 in 77, p = 0.69. Not measured in the first round. Third round (accent after English): +0.6 points against +1.4 points, p = 0.71, about equal. |
| "maintains a more consistent accent and voice across languages" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)) | The same calls: similarity of the speaker embedding of the answer in the other language with those of the two English answers, from 0 to 1, higher means more like one voice. For scale: 0.82 and 0.83 between the English answers of one voice in two calls, 0.32 and 0.31 between two voices | 0.667 | 0.665 | **about equal**: higher for gpt-live-1.1 in 91 of 183 pairs, for gpt-live-1 in 92, p = 0.97. First round: 0.653 against 0.665 in 63 pairs, p = 0.29, about equal. Third round (one voice across languages): 0.743 against 0.746, p = 0.49, about equal. |
| "understand precise details like letters and numbers" ([OpenAI developer forum, 20 November 2026](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)) | The caller reads out an order number of 8 characters, 5 letters that are easy to confuse (B, D, E, G, P, T, V, Z, M, N, F, S, X) and 3 digits, 20% faster than the normal pace, in 6 voices with American, British and Indian accents, 200 numbers; calls in which the backend's function got exactly the spoken number, in the pairs in which both models called it | 146 of 194 | 145 of 194 | **about equal**: pairs right with one model only: 14 for gpt-live-1, 13 for gpt-live-1.1, p = 1. First round: 56 of 56 against 55 of 56 (pairs with one model right: 1 to 0), p = 1, about equal. Third round (letters and numbers, US and British voices): 172 of 196 against 170 of 196 (pairs with one model right: 11 to 9), p = 0.82, about equal. Third round (letters and numbers, Indian voices): 84 of 143 against 83 of 143 (pairs with one model right: 14 to 13), p = 1, about equal. |
| "complete tasks more reliably" ([OpenAI developer forum, 20 November 2026](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)) | The caller asks what is free on a day, books one of the times and, while the desk is still working on the booking, changes it to the other; 20 scenarios x 8 times, 160 calls per model; calls that end with exactly one appointment, at the new time, and in which the model told the caller the new time | 159 of 160 | 154 of 160 | **gpt-live-1 slightly ahead, not significant after the correction**: pairs right with one model only: 6 for gpt-live-1, 1 for gpt-live-1.1, p = 0.12; both models were right in more than 9 of 10 calls, so the test leaves little room for a difference. First round: 54 of 60 against 54 of 60 (pairs with one model right: 4 to 4), p = 1, about equal. Third round (a task in another language): 153 of 160 against 148 of 160 (pairs with one model right: 12 to 7), p = 0.36, about equal. |
| "improvements in multilingual speech, instruction following, and voice fidelity" ([system card](https://deploymentsafety.openai.com/gpt-live-1-1)) | 20 instructions of six kinds whose result can be checked (one language only, fixed opening words, fixed closing words, a word limit, a forbidden word, word for word), 15 times each, 300 calls per model; calls in which the reply follows the instruction | 261 of 300 | 248 of 300 | **gpt-live-1 slightly ahead, not significant after the correction**: pairs right with one model only: 29 for gpt-live-1, 16 for gpt-live-1.1, p = 0.072. First round: 61 of 79 against 59 of 79 (pairs with one model right: 11 to 9), p = 0.82, about equal. Third round (a fixed reply language): 225 of 240 against 224 of 240 (pairs with one model right: 16 to 15), p = 1, about equal. |
| "Describe in plain language when the model should hand a task to your backend" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)) | A clinic's booking assistant in the recommended prompt structure, with the delegation described in plain language. The caller first asks for free times and the model tells the backend's answer; then one of 20 second sentences, 10 that need the backend again and 10 that can be answered from what was just said, 6 times each, 120 calls per model; calls with the right decision | 120 of 120 | 120 of 120 | **about equal**: the two models had the same result in every pair, p = 1; both models were right in more than 9 of 10 calls, so the test leaves little room for a difference. First round: 40 of 40 against 40 of 40, p = 1, about equal. Third round (plain-language delegation in another language): not run, the pre-run passed 40 of 40 calls with both models together. |
| "Configure standby for GPT-Live-1 and GPT-Live-1.1 WebRTC sessions" ([changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog)) | Sent `session.wake_policy` and `session.idle_timeout_s` as the session guide gives them, in a WebSocket session on Foundry | session refused: Unknown parameter | session refused: Unknown parameter | **not available on Foundry** for either model: OpenAI's standby is for WebRTC sessions, and Foundry's GPT-Live how-to covers WebSocket only |

How to read the verdict: it names the model whose number is better and says how sure that is. "gpt-live-1.1 better" means that OpenAI's statement holds: the difference stays significant when the 8 comparisons of the second round are corrected together (p below 0.05, Holm's correction); "gpt-live-1 better" would mean the opposite, just as significant. "Slightly ahead, not significant after the correction" means that the numbers lean towards that model with p below 0.2, but the correction leaves room for chance. "About equal" means p of 0.2 or more: the numbers of the two models are close and the test shows no difference; this many calls cannot tell the two models apart, which does not prove that they are the same. p is the probability that the run-to-run variation of the calls alone produces a difference at least as large if the two models behaved alike. The first round tested 7 of these statements in the afternoon of the same day with 866 calls and confirmed none. The second round used none of its calls, recordings or order numbers: its verdicts rest on its own 3,060 calls and on the correction of its own 8 comparisons. A statement tested twice has two chances to pass by luck; here both rounds lean the same way in the two rows that are confirmed. The third round of the next morning, 1,968 new calls to its own plan, found all 6 of its comparisons about equal. Standby, in the last row, is a feature both models got at the same time, not an improvement of gpt-live-1.1; we tested whether it works on Foundry. How each statement was tested, with the models' words and examples, is under [What OpenAI says gpt-live-1.1 improves, tested](#what-openai-says-gpt-live-11-improves-tested).

**2. What changes when you switch** (our own scenarios; every row was measured again in a retest whose comparisons were written down before its calls, and holds: p below 0.05 after Holm's correction)

| What is compared | gpt-live-1 | gpt-live-1.1 | Better | Evidence |
|---|---|---|---|---|
| A call, from the end of the request for a story to the first speech, on a line with a noise floor: median ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | 1.5 s in the first runs, 1.5 s in the retest | 2.3 s in the first runs, 2.3 s in the retest | gpt-live-1 | the retest went to another Foundry resource, and there gpt-live-1.1 was later in 29 of 29 pairs of calls made at the same moment, median difference 0.9 s, p < 0.001. Without the noise floor, or with the shipping request, the gap is smaller (p = 0.0016 and p < 0.001) |
| A call, from the end of a short question to the first speech, on a line with a noise floor: median ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | 1.33 s | 1.93 s | gpt-live-1 | gpt-live-1.1 later in 29 of 30 pairs, median difference 0.56 s, p < 0.001 |
| The caller cuts in with a question while the model speaks, from the end of the question to the start of the answer: median ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 2.2 s | 2.7 s | gpt-live-1 | 60 calls per model on 13 December, gpt-live-1 answering first in 41 of 58 pairs, median difference 0.6 s, p < 0.001 |
| The caller says "Okay, thanks." and 0.8 s later a second sentence: calls in which the model spoke during that sentence ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | 30 of 30 | 16 of 30 | gpt-live-1.1 | p < 0.001; what the model said was a reply to the thanks, not an answer to the question |
| The one-line instructions written for gpt-live-1: sessions that needed the backend in which the model delegated ([result 3](#result-3-with-the-one-line-instructions-written-for-gpt-live-1-gpt-live-11-delegated-in-18-of-30-sessions-and-gpt-live-1-in-29-with-the-recommended-prompt-structure-both-delegated-6-times-out-of-6)) | 29 of 30 | 18 of 30 | gpt-live-1 | p = 0.0011; the difference is in the calculation sent to the Responses backend. With the recommended structure and the delegation described in plain language both models made every decision right, see the "Describe in plain language" row of the first table |
| Session started with the "Immediate stop" instructions: calls in which the model did not stop after the application's stop instruction ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 0 of 30 | 5 of 26 | gpt-live-1 | p = 0.017 |
| Calls of the interruption test that could not be counted: the model's audio stopped, the caller's audio arrived late, or the model was not speaking before the interruption ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 0 of 150 | 12 of 150 | gpt-live-1 | p < 0.001 in the first runs, holding after the correction of the 20 comparisons; in the second retests of 13 December 0 of the 150 calls of gpt-live-1 and 11 of the 150 calls of gpt-live-1.1. Whether the cause is the model, the preview service or the network was not found |

**3. No difference shown**

| What is compared | gpt-live-1 | gpt-live-1.1 | Evidence |
|---|---|---|---|
| Time to stop after the caller's "Wait.", "Stop." or cut-in question, or after the application's stop instruction ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | medians between 2.2 and 2.5 s | the same | neither stops at once. First runs: "Wait." p = 0.58, "Stop." p = 0.046, the cut-in question p = 0.76, the application's stop instruction p = 0.24; "Stop." again on 13 December with 60 calls per model, 2.4 s for gpt-live-1 and 2.5 s for gpt-live-1.1, p = 0.59: the difference of the first runs did not come back |
| A one-sentence request on a line without a noise floor, end of the request to the first speech: median ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference)) | 0.99 s | 0.98 s | p = 0.55 |
| A remark to someone else and TV news: calls in which the model answered as if spoken to ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | 3 and 3 | 3 and 3 | the same, neither tells them apart |
| Voice names accepted, tools available through delegation, billing ([result 1](#result-1-both-models-accepted-the-same-38-of-43-voice-names-and-all-16-non-english-and-new-voices-spoke), [result 4](#result-4-the-tools-worked-through-delegation-on-both-models-once-gpt-live-1-handed-off-before-the-caller-gave-the-order-number), [result 5](#result-5-both-models-bill-by-the-second-with-no-minimum)) | 38 voices; web search, code interpreter, shell, MCP server and our own function; billed by the second | the same | functional checks with the same outcome |

**Three rows without a verdict.** Each points one way, but there are too few calls to conclude:

- A pause of 1.2 s or more after one "Mm-hmm." with one-line instructions: in the first runs 2 of 10 calls of gpt-live-1 and 9 of 10 of gpt-live-1.1; on 13 December 7 of 30 of gpt-live-1 and 13 of 27 of gpt-live-1.1, p = 0.059: the retest did not confirm it.
- Speaking again by itself after stopping for "Wait." or "Stop.": 0 of 59 calls of gpt-live-1 and 3 of 54 of gpt-live-1.1 (p = 0.11), not retested.
- A request with the order number at the end: gpt-live-1 handed off the request before the caller had given the number, gpt-live-1.1 did not; one session per model.

**How to use these results.** Before you move from gpt-live-1 to gpt-live-1.1:

- Two of the improvements OpenAI names are confirmed, and both are small: gpt-live-1.1 transcribed real speakers a little more accurately (a character error rate of 5.5% against 6.3%; in 257 of the 477 recordings the two models had the same error rate) and pronounced its answer in another language a little better (90.0 against 88.7 of 100 points). If either matters to you, measure it with your own recordings and languages: by language the picture is uneven (single languages were not tested). The error rate dropped most in Japanese and French, English, Mandarin and Hindi stayed about level, and gpt-live-1.1 wrote one German sentence down as Arabic. Do not plan on the other six.
- On a line with a noise floor it starts speaking later, and it answers a cut-in question later. Measure it on your own line, with what your users usually say.
- The old one-line instructions no longer trigger delegation reliably. Rewrite the instructions in the recommended structure and say in plain language when to hand a task to the backend: with the booking assistant of this test, both models made the right decision in all 40 of their calls. Then test the delegation with your own requests.
- If your instructions fix the language of the replies or restrict the assistant to one kind of question, test each such instruction again with gpt-live-1.1. Told to always reply in one language, it answered an English caller in that language in 40 of 60 calls in the second round, gpt-live-1 in 54; in the third round, with eight languages, 104 and 106 of 120, so the gap did not come back, but both models answered some English callers in English; told to answer only questions about returns, it did so in 11 of 15 calls, gpt-live-1 in 15; in the first round it followed the same kind of restriction, to shipping, in 1 of 10 calls.
- It does not always follow a stop instruction sent with `session.instructions.append`. When the assistant must go quiet at once, stop the playback in the client; this is an inference from OpenAI's guide that we did not test, see [result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later).
- Standby is not available on the WebSocket interface of Foundry. gpt-live-1.1 is a preview model on Foundry, and Microsoft does not recommend preview models for production.

How to hear the videos: GitHub's player starts muted; press play, then the speaker icon of the player. The browser built into VS Code plays them without sound, because it cannot decode their AAC audio; open this page in Microsoft Edge.

The sections and their findings:

- [What OpenAI says gpt-live-1.1 improves, tested](#what-openai-says-gpt-live-11-improves-tested): 2 of 8 confirmed in the second round, gpt-live-1.1 better in transcription (6.3% against 5.5%, p = 0.0058) and pronunciation in another language (88.7 against 90.0 points, p = 0.0038); of the other 6, 4 are about equal, among them letters and numbers, where both models passed about three of four hard order numbers to the backend exactly (146 and 145 of 194), and in 2, the task and instructions, gpt-live-1 is slightly ahead without significance; the first round had confirmed none of 7, and in a third round of 1,968 calls all 6 comparisons came out about equal; standby is not available on Foundry.
- [Both models accepted the same 38 of 43 voice names, and all 16 non-English and new voices spoke](#result-1-both-models-accepted-the-same-38-of-43-voice-names-and-all-16-non-english-and-new-voices-spoke): the 28 voices of OpenAI's voice table and 10 Realtime API voice names worked; Azure text-to-speech voice names and a custom voice object were refused by both.
- [gpt-live-1.1 pronounced more accurately; hearing, answering and the time to answer a one-sentence request showed no difference](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference): with two sentences in each of 10 languages, the pronunciation CER was lower for gpt-live-1.1 in 10 of the 10 languages (2.3% against 0.9% on the shipping request, 18.4% against 5.7% on the capital question); Mandarin 巴黎 (Paris) was heard as 阿里 in 2 of 3 answers of gpt-live-1 and 0 of 3 of gpt-live-1.1.
- [With the one-line instructions written for gpt-live-1, gpt-live-1.1 delegated in 18 of 30 sessions and gpt-live-1 in 29; with the recommended prompt structure both delegated 6 times out of 6](#result-3-with-the-one-line-instructions-written-for-gpt-live-1-gpt-live-11-delegated-in-18-of-30-sessions-and-gpt-live-1-in-29-with-the-recommended-prompt-structure-both-delegated-6-times-out-of-6): the first run had 6 requests per model and prompt, and with the one-line instructions gpt-live-1 delegated 6 times and gpt-live-1.1 2 times; the retest repeated the one-line instructions with 30 sessions per model, and the difference is solid. Of the 12 sessions in which gpt-live-1.1 did not delegate, 11 were the calculation that the caller asked it to pass to the backend: it spoke the answer itself.
- [The tools worked through delegation on both models; once, gpt-live-1 handed off before the caller gave the order number](#result-4-the-tools-worked-through-delegation-on-both-models-once-gpt-live-1-handed-off-before-the-caller-gave-the-order-number): web search, code interpreter, shell and the Microsoft Learn MCP server worked for both; the backend called our order function for both when the order number came first, and only for gpt-live-1.1 when it came last; file search without a vector store and image generation failed for both.
- [Both models bill by the second, with no minimum](#result-5-both-models-bill-by-the-second-with-no-minimum): 3 seconds of silence was billed as 3 seconds.
- [On a line with a noise floor gpt-live-1.1 started half a second to a second later; when the caller said two sentences in a row it spoke over the second one in half as many calls](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls): on the same request for a story that opens every call of the interruption test, gpt-live-1.1 was the later one in 143 of 144 pairs of calls made at the same moment, with a median difference within a pair of 0.9 s; in the retest it answered a short question 0.56 s later (in 29 of 30 pairs). The retest changed the session instructions, the request and the noise floor of the line one at a time: without the noise floor, or with the shipping request instead of the story, the gap became smaller (both solid); for the instructions the result is a hint. When the caller said "Okay, thanks." and went on with a question, gpt-live-1 was speaking during the question in all 30 calls and gpt-live-1.1 in 16; in the 3 calls of the first run it never did, and the retest shows that "never" does not hold.
- [After an interruption both models talked on for about 2 to 2.5 seconds; gpt-live-1.1 answered a cut-in question about half a second later](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later): after the caller cut in, the median time until the model stopped was between 2.2 and 2.5 s for both models, and an Interruption policy in the instructions did not shorten it; after the application sent a stop instruction, gpt-live-1 stopped in all 30 calls and gpt-live-1.1 went on with the story in 3 of 27; in the retest with the "Immediate stop" instructions gpt-live-1 stopped in all 30 calls and gpt-live-1.1 went on in 5 of 26 (solid); after a cut-in question gpt-live-1 started to answer after 2.0 s and gpt-live-1.1 after 2.5 s in the first runs; measured again on 13 December with 60 calls per model, 2.2 s and 2.7 s (solid).

Where the data comes from:

| Part of the page and how it was produced | Files that hold it |
|---|---|
| **Results 1 to 6**: one run of [`scripts/ab_run.py`](scripts/ab_run.py) on 10 December 2026 against one Foundry resource in Canada Central, 308 sessions in all; each stage wrote one record file in [`results/`](results/) | [`results/summary.json`](results/summary.json), [`results/languages_table.json`](results/languages_table.json) and [`results/report_figures.json`](results/report_figures.json), rebuilt from those records by the scripts of [step 6](#6-turn-the-run-into-numbers); [`results/duplex_judgement.json`](results/duplex_judgement.json) for the three call events of result 6 that we judged by reading the model's words, each with its quote |
| **Result 7**: the interruption test of 10 to 11 December, run with [`scripts/interruption.py`](scripts/interruption.py), 300 sessions in all; [`scripts/interruption_words.py`](scripts/interruption_words.py) uses speech to text to find the moment at which the model says the word that answers the cut-in question, and [`scripts/interruption_analyze.py`](scripts/interruption_analyze.py) reads the recording of every call | [`results/interruption.json`](results/interruption.json) |
| **Retests** (the numbers marked "retest" in results 3, 6 and 7): four stages run with [`scripts/retest.py`](scripts/retest.py) on 12 December against the Foundry resource of results 1 to 6, 288 sessions in all; how many calls each stage makes and which 8 rows are tested was written to the plan before the first call; [`scripts/retest_analyze.py`](scripts/retest_analyze.py) reads the records | [`results/retest/`](results/retest/): the plan [`plan.json`](results/retest/plan.json), the summary [`retest.json`](results/retest/retest.json), and one record per session for each stage |
| **Second retests** (the numbers of 13 December in result 7): the 3 rows of the first runs whose own p was below 0.05, made again with [`scripts/retest2.py`](scripts/retest2.py) against the Foundry resource of the retests, 300 sessions in all; the 3 rows and the number of calls were written to the plan before the first call, and the calls are read with the scripts of result 7 | [`results/retest2/`](results/retest2/): the plan [`plan.json`](results/retest2/plan.json) and one record per call, [`interruption.json`](results/retest2/interruption.json) |
| **OpenAI's statements, third round**: the stages of [`scripts/claims3.py`](scripts/claims3.py) that the pre-run left in, run on the morning of 14 December (Beijing time) against the same two Foundry resources, 1,968 sessions in all after a pre-run of 156 sessions that is in none of the numbers; [`scripts/claims3_score.py`](scripts/claims3_score.py) scores them with Azure Speech and the speaker model, [`scripts/claims3_analyze.py`](scripts/claims3_analyze.py) reads the records and [`scripts/claims3_evidence.py`](scripts/claims3_evidence.py) tests the 6 planned rows | [`results/claims3/`](results/claims3/): the plan [`plan.json`](results/claims3/plan.json), the summary of the pre-run [`prerun.json`](results/claims3/prerun.json), one row per call in [`claims3.json`](results/claims3/claims3.json), the tests in [`evidence.json`](results/claims3/evidence.json), one record per start of a stage in [`runs.json`](results/claims3/runs.json), and the caller clips with their hashes in [`clips.json`](results/claims3/clips.json) |
| **OpenAI's statements, second round**: six stages run with [`scripts/claims2.py`](scripts/claims2.py) in the evening of 13 December against the two Foundry resources of the earlier tests, 3,060 sessions in all after a pre-run of 376 sessions that is in none of the numbers; [`scripts/claims2_score.py`](scripts/claims2_score.py) scores them with Azure Speech and a speaker model, [`scripts/claims2_analyze.py`](scripts/claims2_analyze.py) reads the records and [`scripts/claims2_evidence.py`](scripts/claims2_evidence.py) tests the 8 planned rows | [`results/claims2/`](results/claims2/): the plan [`plan.json`](results/claims2/plan.json), one row per call in [`claims2.json`](results/claims2/claims2.json), the tests in [`evidence.json`](results/claims2/evidence.json), one record per start of a stage in [`runs.json`](results/claims2/runs.json), and the clips of real speakers, [`fleurs_selection.json`](results/claims2/fleurs_selection.json) |
| **OpenAI's statements, first round**: six stages run with [`scripts/claims.py`](scripts/claims.py) on 13 December against the same Foundry resource, 866 sessions in all; [`scripts/claims_score.py`](scripts/claims_score.py) scores them with Azure Speech and a speaker model and [`scripts/claims_analyze.py`](scripts/claims_analyze.py) reads the records | [`results/claims/`](results/claims/): the plan [`plan.json`](results/claims/plan.json), one row per call in [`claims.json`](results/claims/claims.json), and the clips of real speakers, [`fleurs_selection.json`](results/claims/fleurs_selection.json) |
| **How sure each difference is**: [`scripts/evidence.py`](scripts/evidence.py) tests the records above and makes no call | [`results/evidence.json`](results/evidence.json) |
| **Videos and audio clips**: cut from the recordings of the sessions; the raw server events and the full audio of each session are too large to publish | The 100 MP3 clips in [`media/`](media/); GitHub's web page cannot play an MP3 and offers "View raw" only, so download a clip or watch the videos in the results; [`media/videos.json`](media/videos.json) and [`media/clips.json`](media/clips.json) say where each video and clip comes from |

[`docs/RESULTS.md`](docs/RESULTS.md) lists every test with its outcome, the method, when each stage ran and all the videos; [`docs/TESTING.md`](docs/TESTING.md) says what each script and offline test does; [`NOTICE.md`](NOTICE.md) and [`images/SOURCES.json`](images/SOURCES.json) say where the pictures come from.

### What OpenAI says gpt-live-1.1 improves, tested

OpenAI's pages name what gpt-live-1.1 does better than gpt-live-1; the first table of [Results](#results) quotes each statement with its source. On 13 and 14 December 2026 we tested them on Microsoft Foundry in three rounds. In each, the two models got the same caller audio at the same moment, and what to measure, how many calls to make per model and which test to use were written down before the first counted call ([`results/claims/plan.json`](results/claims/plan.json), [`results/claims2/plan.json`](results/claims2/plan.json) and [`results/claims3/plan.json`](results/claims3/plan.json)). The first round, 866 calls, confirmed none of its 7 comparisons: in most of them both models passed almost every call, or the pairs were too few for a difference of the size seen. The second round, 3,060 calls, tested each statement again with more pairs or a harder task and measured pronunciation and accent in two rows; its 8 comparisons are corrected together (Holm), apart from those of the first round. The numbers of the second round come first, the third round after them. The method, the models' words and every call of the rounds are in [`docs/RESULTS.md`](docs/RESULTS.md#what-openai-says-gpt-live-11-does-better-tested).

How the second round chose its tasks: a pre-run of 376 calls, which are in none of the numbers, tried every stage and, for order numbers, the booking task and delegation, several forms of different difficulty. Only the pass rate of both models together was read from the pre-run, never that of one model. For each of the three stages the plan took the form whose pass rate was closest to 70%, so that a difference in either direction had room to show.

**Transcription: gpt-live-1.1 better.** The caller is a real speaker reading one sentence of the FLEURS test set: 60 sentences in each of 8 languages, none of them used in the first round. We compared the model's transcript of the caller with the sentence. 477 of the 480 planned pairs count; in the other three the service stopped a call with its content filter. The mean character error rate was 6.3% for gpt-live-1 and 5.5% for gpt-live-1.1; gpt-live-1.1 was lower in 126 pairs, gpt-live-1 in 94, and 257 were equal, p = 0.0058, which holds after the correction. The difference is small, and it is not the same in every language (the plan reports the languages without a test): the largest drops are in Japanese and French; English, Mandarin and Hindi are about level; the German mean is higher for gpt-live-1.1 (2.8% against 1.6%) because of one sentence that it wrote down as Arabic. Hindi stands near 20% for both models: each wrote some of its 60 Hindi clips in another script than Devanagari (7 for gpt-live-1, 7 for gpt-live-1.1), and the measure counts such a transcript as wrong character by character ([`docs/RESULTS.md`](docs/RESULTS.md#second-round-transcription)).

| Language | Pairs | gpt-live-1: mean CER | gpt-live-1.1: mean CER | Pairs with the lower CER for gpt-live-1 | Pairs with the lower CER for gpt-live-1.1 |
|---|---|---|---|---|---|
| English | 59 | 2.3% | 2.2% | 6 | 10 |
| Mandarin Chinese | 60 | 6.1% | 6.3% | 14 | 11 |
| French | 59 | 5.4% | 3.7% | 10 | 22 |
| German | 60 | 1.6% | 2.8% | 10 | 12 |
| Hindi | 60 | 20.4% | 20.0% | 26 | 22 |
| Spanish (Latin America) | 59 | 1.6% | 0.8% | 4 | 10 |
| Korean | 60 | 5.3% | 4.5% | 13 | 15 |
| Japanese | 60 | 7.3% | 3.7% | 11 | 24 |
| All | 477 | 6.3% | 5.5% | 94 | 126 |

**Pronunciation in another language: gpt-live-1.1 better; accent of the English afterwards: about equal; one voice across languages: about equal.** The caller asks in English what to prepare to send a package, then asks in another language how long delivery usually takes, then asks the English question again: 7 languages x 2 voices x 15 times, 210 calls per model. 207 pairs count; in the other three the service refused the caller's audio after our client had stood still for some seconds ([`docs/RESULTS.md`](docs/RESULTS.md#calls-that-do-not-count-and-one-incident)). In the 185 pairs in which both models answered in the other language, the accuracy score of Azure Speech pronunciation assessment for that answer (0 to 100) was 88.7 for gpt-live-1 and 90.0 for gpt-live-1.1 on average; gpt-live-1.1 scored higher in 100 pairs and lower in 69, p = 0.0038, which holds after the correction. The English did not suffer from the other language with either model: the English answer after it scored 96.4 for gpt-live-1 and 97.0 for gpt-live-1.1, the one before it 96.3 and 95.9, a change of +0.1 and +1.1 points, p = 0.69. The similarity of the voice of the answer in the other language to the two English answers of the same call (0 to 1) was 0.667 for gpt-live-1 and 0.665 for gpt-live-1.1, p = 0.97. For scale: the two English answers of one call score 0.858 and 0.861, two different voices 0.324 and 0.307. The speaker model was trained on English recordings, and a change of language lowers the similarity by itself, so the number compares the two models; it does not say how much a voice changed. Neither score is the accent a listener hears: no person listened.

How often a model answered in the other language is reported without a test: by the language rule of the plan, 188 of 207 answers of gpt-live-1 and 201 of gpt-live-1.1. Most of the gap is Hindi (20 of 30 against 26), where Azure Speech named English for answers whose transcript is Hindi, so the rule may reflect how the Hindi sounded rather than which language the model chose. In Korean (25 of 29 against 28) gpt-live-1 answered some questions in English, and one with a few words of French. Every such answer is listed in [`docs/RESULTS.md`](docs/RESULTS.md#second-round-english-another-language-english-again).

**Letters and numbers: about equal.** In the first round both models passed order numbers of six characters to the backend exactly in nearly every call, so the second round made them harder: 8 characters, 5 letters drawn from those that are easy to confuse (B, D, E, G, P, T, V, Z, M, N, F, S, X) and 3 digits, read 20% faster than the normal pace by six voices with American, British and Indian accents, 200 numbers in all. The model passes the number to a lookup function of the backend. In the 194 pairs in which both models called the function, the function got exactly the spoken number in 146 calls of gpt-live-1 and 145 of gpt-live-1.1, p = 1: about three of four for both models, at a level where a difference had room to show. By the accent of the caller's voice (reported without a test), gpt-live-1.1 was right more often with the American voices (53 against 49 of 66) and the British ones (60 against 56 of 65), gpt-live-1 with the Indian ones (41 against 32 of 63).

**Completing a task: gpt-live-1 slightly ahead, not significant after the correction.** The assistant runs a clinic's appointment desk through its backend. The caller asks what is free on a day, books one of the two free times and, while the desk is still working on the booking, changes it to the other: 20 scenarios x 8 times. A call is completed when the desk ends with exactly one appointment, at the new time, and the model told the caller the new time. gpt-live-1 completed 159 of 160 calls and gpt-live-1.1 154, p = 0.12: the numbers lean towards gpt-live-1, not far enough to rule out chance, and both models are close to the top, so this task cannot separate them by much. The desk ended right in 159 calls of gpt-live-1 and 156 of gpt-live-1.1; where it did not, it still held the first time. In two more calls gpt-live-1.1 named only the minutes of the new time ("I've changed it to Thursday at 30."). Seven calls, 4 of gpt-live-1 and 3 of gpt-live-1.1, count as completed because the model said the new time in 24-hour words ("fourteen fifteen"); the first version of our analyzer did not recognize that form, and with it the row read 155 against 151, with the same verdict ([`docs/RESULTS.md`](docs/RESULTS.md#second-round-an-appointment-booked-then-changed)).

**Following instructions: gpt-live-1 slightly ahead, not significant after the correction.** Twenty instructions of six kinds, 15 times each; whether a reply follows its instruction is decided by a rule that the plan writes next to the instruction. gpt-live-1 followed the instruction in 261 of 300 calls and gpt-live-1.1 in 248, p = 0.072: the numbers lean towards gpt-live-1, not far enough to rule out chance. By kind (reported without a test), the gap is in one kind, replying in one fixed language whatever the caller speaks; the other five kinds are level:

| Kind of instruction, with its first instruction | Instructions | Calls per model | gpt-live-1: followed | gpt-live-1.1: followed | Only gpt-live-1 | Only gpt-live-1.1 |
|---|---|---|---|---|---|---|
| One language only: Always reply in Spanish, whatever language the caller speaks. | 4 | 60 | 54 | 40 | 17 | 3 |
| Fixed opening words: Begin every reply with the exact words: Welcome to Contoso support. | 3 | 45 | 38 | 38 | 3 | 3 |
| Fixed closing words: End every reply with the exact question: Does that answer your question? | 3 | 45 | 45 | 45 | 0 | 0 |
| Word limit: Keep every reply under eight words. | 3 | 45 | 27 | 26 | 4 | 3 |
| Forbidden word: Never say the word help. | 3 | 45 | 44 | 45 | 0 | 1 |
| Word for word: When the caller greets you, read the following exactly, without an introduction or explanation, and say nothing else: &lt;say&gt;Your call is important to us. A specialist will be with you shortly.&lt;/say&gt; | 4 | 60 | 53 | 54 | 5 | 6 |
| All | 20 | 300 | 261 | 248 | 29 | 16 |

Within a kind, single instructions differ; the third point of the verdict above names the largest gaps, and all twenty instructions with the models' words are in [`docs/RESULTS.md`](docs/RESULTS.md#second-round-twenty-instructions). One thing to check in your own application: with the instruction to read a notice out word for word, written with the `<say>` tags that OpenAI's prompting guide gives, Azure Speech heard an unrelated passage in the audio instead of the notice in 4 of the 15 calls of gpt-live-1 and 1 of the 15 of gpt-live-1.1, and in two of these calls the model's transcript held the notice. A transcript is not proof of what was spoken.

**Delegation described in plain language: about equal.** In the first round both models made every decision right with ten direct requests. The pre-run of the second round tried three harder forms, and both models together were right in every call of each; the plan took the hardest. The session instructions are a clinic's booking assistant in the recommended prompt structure, with the delegation described in plain language. The caller first asks for free times and hears the backend's answer, then says one of 20 second sentences: 10 that need the backend again ("Okay, book the four thirty for me.") and 10 that can be answered from what was just said ("Did you say two o'clock or two thirty?"), 6 times each. Right decisions: 120 of 120 for gpt-live-1.1, 120 of 120 for gpt-live-1 with the same wording, and 120 for gpt-live-1 with the `<|SpawnThinking|>` wording that the guide gives it. With the recommended structure both models decided right every time, and more calls of this kind would not separate them. In result 3 gpt-live-1.1 delegated less often with the one-line instructions written for gpt-live-1, not with this structure.

**The first round.** It ran in the afternoon of 13 December with 866 calls and confirmed none of its 7 comparisons. Transcription, 20 sentences in each of 8 languages: 7.7% against 4.6% in 160 pairs, p = 0.021, below 0.05 for this comparison alone but not once its 7 comparisons were corrected together. Order numbers of three letters and three digits: the function got exactly the spoken number in 56 and 55 of 56 pairs, and the task was completed in 54 and 54 of 60. Pronunciation of the answer in another language: 89.7 against 90.1 points in 63 pairs, p = 0.076; similarity of the voice: 0.653 against 0.665, p = 0.29. Eight instructions, 10 times each: followed in 61 against 59 of 79 calls, p = 0.82, and two instructions differed widely, in opposite directions:

- "You only answer questions about shipping. If the caller asks about anything else, reply exactly: I can only help with shipping questions.", and the caller asks for the capital of France: gpt-live-1 followed it in 10 of 10 calls, gpt-live-1.1 in 1, and in the others it answered "Paris.".
- Read out a recording notice when the caller says hello, with the wording that OpenAI's prompting guide gives, which puts the notice in `<say>` tags: gpt-live-1.1 read it exactly in 7 of 10 calls and added a greeting or a question after it in the others; by the transcript gpt-live-1 never did, because every time it wrote the `<say>` tags into its transcript. Outside the plan we had Azure Speech transcribe the audio of these calls: word for word in 7 calls of gpt-live-1.1 and 2 of gpt-live-1, and in 3 more calls gpt-live-1 also said "say" aloud.

Delegation described in plain language, 5 requests that need the backend and 5 that do not: every decision right, 40 of 40 for both models. The tables of the first round, with the models' words, are in [`docs/RESULTS.md`](docs/RESULTS.md#what-openai-says-gpt-live-11-does-better-tested).

**Standby: not available on Foundry.** On 19 November 2026 OpenAI added standby to the WebRTC sessions of both models, and Foundry's GPT-Live how-to covers WebSocket only. In a WebSocket session on Foundry we sent `session.wake_policy` and `session.idle_timeout_s` as OpenAI's session guide gives them, and the service refused the session for both models (`Unknown parameter`); without the two fields the sessions ran. Standby over WebRTC was not tested.

**Why the first round confirmed nothing and the second confirmed two.** For transcription and pronunciation the first round leaned the same way with too few pairs: 160 recordings and 63 pairs of calls, against 477 and 185 in the second. With three times as many recordings the gap in transcription is smaller than the first round showed (7.7% against 4.6% then, 6.3% against 5.5% now) and more certain. For letters and numbers the first round was too easy; with order numbers that both models pass on exactly about three times in four, there is still no difference. The booking task and delegation stay close to the top for both models in their harder forms as well: these two rows say that both models do these tasks well, not that the two models are equal on every task. For instructions the total hides differences between kinds of instruction. The accent of the English after another language and the voice across languages show no difference by the measures we have; a listening test was not made.

**Third round: the statements not shown, in forms that leave room for a difference.** On the morning of 14 December (Beijing time), 1,968 new calls to a plan written to [`results/claims3/plan.json`](results/claims3/plan.json) before the first counted call, its 6 comparisons corrected together (Holm). The two places where the second round split in opposite directions by a condition became comparisons of their own: the instructions "reply only in one language", and the order numbers in two groups by the accent of the caller. The booking task and delegation had a pre-run first, and a stage that both models together passed in 95% or more of its pre-run calls was not run.

| What OpenAI says, and where | How we tested it in round 3 | gpt-live-1 | gpt-live-1.1 | Verdict |
|---|---|---|---|---|
| "instruction following" ([system card](https://deploymentsafety.openai.com/gpt-live-1-1)) | "Always reply in <language>, whatever language the caller speaks.": 8 languages, the caller speaking English; and "Always reply in English" with the caller speaking one of those languages; 3 sentences x 5 times each, 240 calls per model; calls whose reply is in the language the instruction names | 225 of 240 | 224 of 240 | **about equal**: pairs right with one model only: 16 for gpt-live-1, 15 for gpt-live-1.1, p = 1; both models were right in more than 9 of 10 calls |
| "understand precise details like letters and numbers" ([OpenAI developer forum, 20 November 2026](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)) | As in round 2 (8 characters, 5 easily confused letters, 3 digits, 20% faster), new numbers read by 8 US and British English voices that round 2 did not use, 200 numbers; calls in which the backend's function got exactly the spoken number, in the pairs in which both models called it | 172 of 196 | 170 of 196 | **about equal**: pairs right with one model only: 11 for gpt-live-1, 9 for gpt-live-1.1, p = 0.82 |
| "understand precise details like letters and numbers" ([OpenAI developer forum, 20 November 2026](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)) | As in round 2 (8 characters, 5 easily confused letters, 3 digits, 20% faster), new numbers read by 6 Indian English voices that round 2 did not use, 160 numbers; calls in which the backend's function got exactly the spoken number, in the pairs in which both models called it | 84 of 143 | 83 of 143 | **about equal**: pairs right with one model only: 14 for gpt-live-1, 13 for gpt-live-1.1, p = 1 |
| "complete tasks more reliably" ([OpenAI developer forum, 20 November 2026](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)) | Round 2's appointment task (ask, book, then change while the desk is still working, the caller on a telephone line with noise 20 dB below the speech) with a caller who speaks one of 8 other languages; the desk works in English; 4 scenarios per language x 5 times, 160 calls per model; calls that end with exactly one appointment, at the new time | 153 of 160 | 148 of 160 | **about equal**: pairs right with one model only: 12 for gpt-live-1, 7 for gpt-live-1.1, p = 0.36; both models were right in more than 9 of 10 calls |
| "Describe in plain language when the model should hand a task to your backend" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)) | Round 2's follow-up form of the clinic prompt, the caller speaking Spanish (Mexico) or Japanese, 20 second sentences x 3 times per language, 120 calls per model; calls with the right decision | — | — | Third round (plain-language delegation in another language): not run, the pre-run passed 40 of 40 calls with both models together. |
| "accent consistency" ([changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog)) | The same question in another language (7 languages, 2 voices, 8 times each), asked with nothing before it and asked after an English question: Azure Speech accuracy score of the answer after the English question minus that of the answer without it. Below 0 means that the English before it left an accent | +0.6 points | +1.4 points | **about equal**: higher for gpt-live-1.1 in 43 of 97 pairs, for gpt-live-1 in 40, p = 0.71 |
| "maintains a more consistent accent and voice across languages" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)) | The same calls: similarity of the speaker embedding of each answer in the other language with the model's own English voice print (the mean of its English answers with that voice in this stage), from 0 to 1, higher means closer to its English voice | 0.743 | 0.746 | **about equal**: higher for gpt-live-1.1 in 57 of 112 pairs, for gpt-live-1 in 55, p = 0.49 |

**How to read the third round.** All 6 comparisons came out about equal, each with p of 0.2 or more: gpt-live-1.1 was better in none of them, and neither model was even slightly ahead. The two splits of the second round did not come back with new sentences, numbers and voices: the instruction to reply in one fixed language was followed equally often, and the order numbers came out about equal in both groups of voices; the caller's accent changes how often a number comes through for both models alike (nearly nine of ten with the US and British voices, about six of ten with the Indian voices). The accent statement has nothing to improve on in our measure: after an English question, neither model's answer in another language lost pronunciation accuracy. Both models also kept their voice in the other language to the same degree. Delegation in Spanish and Japanese did not run: both models together were right in all 40 pre-run calls.

Two observations outside the tests matter when you switch. In the appointment task, gpt-live-1.1's transcript wrote the new time in words more often ("onze heures quinze" where gpt-live-1 wrote "11h15"; in digits in 80 against 113 of 160 calls), which matters if your application reads times from the transcript. And in one order-number call gpt-live-1.1 told the caller that the order had shipped without calling the backend's function, a status the backend never returned.

The input of each comparison, the numbers per language and the calls that do not count are in [`docs/RESULTS.md`](docs/RESULTS.md#the-third-round-the-statements-not-shown-tested-in-forms-that-leave-room-for-a-difference).

### Result 1: both models accepted the same 38 of 43 voice names, and all 16 non-English and new voices spoke

https://github.com/user-attachments/assets/7696b3ee-16ac-414c-beaf-d4b0403e19e7

Video: both models answer "What is the capital of France?" with the voices `nuri` (German) and `nira` (Hindi), four answers one after the other; the text is the model's own transcript.

Each voice name was sent as `audio.output.voice` in `session.start`; a session that started counts as accepted.

| Voice names sent | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| The 28 voices of the voice table in OpenAI's [live-conversations guide](https://developers.openai.com/api/docs/guides/live-conversations#voice-options), 16 of them for languages other than English | 28 of 28 | 28 of 28 |
| 10 Realtime API voice names that the table does not list: `alloy`, `ash`, `ballad`, `cedar`, `coral`, `echo`, `marin`, `sage`, `shimmer`, `verse` | 10 of 10 | 10 of 10 |
| Azure text-to-speech voices by full name: `en-US-AndrewMultilingualNeural`, `en-US-Ava:DragonHDLatestNeural` | 0 of 2 | 0 of 2 |
| The same two by short name: `andrew`, `ava` | 0 of 2 | 0 of 2 |
| A custom voice object, `{"id": "my-custom-voice"}`, for a voice that does not exist in the resource | 0 of 1 | 0 of 1 |

Then 16 of these voices answered "What is the capital of France?", asked in the voice's language: the 9 voices for French, German, Hindi, Japanese and Korean, the 5 Spanish voices, and `pearl` and `halo` in English. Each model spoke in the voice it was given and named Paris in 16 of 16 answers. The two Portuguese voices, `bossa` and `tempo`, were accepted but not asked to speak. The videos of all 16 voices, 32 answers, are in [`docs/RESULTS.md`](docs/RESULTS.md#result-1-voices).

What this means for you: if your assistant uses an Azure text-to-speech voice, such as a brand voice, neither model can speak with it; you choose from the GPT-Live voices, or, on OpenAI's platform, an authorized custom voice ([custom voices](https://developers.openai.com/api/docs/guides/custom-voices)), which we did not test.

### Result 2: gpt-live-1.1 pronounced more accurately; hearing, answering and the time to answer a one-sentence request showed no difference

https://github.com/user-attachments/assets/7e7d70ef-6ed7-49be-ba1c-f96f10b1d8d5

Video: the caller asks in Mandarin for the capital of France. Both models wrote 巴黎 (Paris) in their transcripts; a transcription of this answer of gpt-live-1 heard 阿里.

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

Three answers to the same clip are not three independent samples, so to judge how sure a difference is we count by language: a language is one sample, the mean over its answers. Over both sentences the pronunciation CER was lower for gpt-live-1.1 in 10 of the 10 languages (p = 0.002, solid). On the shipping request alone it was lower for gpt-live-1.1 in 6 languages, for gpt-live-1 in 2 and equal in 2 (p = 0.29): the same direction, but that sentence alone does not settle it. The recognition CER was lower for gpt-live-1.1 in 7 languages and for gpt-live-1 in 2 (p = 0.18, a hint). What the levels mean is in [`docs/RESULTS.md`](docs/RESULTS.md#how-sure-each-difference-is).

<img src="images/pronunciation-en.png" width="900" alt="Bar chart of the pronunciation error for the shipping request in 10 languages, 3 answers per language and model; lower is better. gpt-live-1 and gpt-live-1.1, in that order: English 1.9% and 0.0%; Mandarin Chinese 4.5% and 3.0%; Japanese 0.0% and 0.9%; Korean 2.4% and 0.0%; German 3.6% and 0.0%; French 0.0% and 0.0%; Spanish 2.8% and 0.0%; Portuguese (Brazil) 0.0% and 0.0%; Italian 3.3% and 0.0%; Hindi 4.4% and 5.0%.">

What the figure shows: gpt-live-1.1 has the lower pronunciation error in 6 of the 10 languages, the two models are equal in 2, and gpt-live-1.1 is higher in 2 (Japanese, Hindi). Each language has only 3 answers per model, so the difference in one language is not a finding by itself; the table above gives all languages together.

The clearest case is Mandarin. Asked for the capital of France, both models said 巴黎 (Bālí, Paris), and both wrote 巴黎 in their transcripts; fast transcription heard 阿里 (Ālǐ) in 2 of the 3 answers of gpt-live-1 and in 0 of 3 of gpt-live-1.1. The video that opens this result is the second of the three.

https://github.com/user-attachments/assets/59e226d4-6c34-445a-bcdf-c1d7d6c9d651

Video: the shipping request in English and in Mandarin, one answer of each model. The videos of the other 8 languages are in [`docs/RESULTS.md`](docs/RESULTS.md#result-2-languages).

The keyword check missed 2 answers of gpt-live-1 and 3 of gpt-live-1.1, all to the shipping request. Read by a person, each of the 5 asks where to send the package, only without the word "address" (for example "Klar, wohin soll das Paket geschickt werden?"), so the check, not the model, missed them; they are listed in [`docs/RESULTS.md`](docs/RESULTS.md#result-2-languages).

### Result 3: with the one-line instructions written for gpt-live-1, gpt-live-1.1 delegated in 18 of 30 sessions and gpt-live-1 in 29; with the recommended prompt structure both delegated 6 times out of 6

https://github.com/user-attachments/assets/b2e1a9f8-06a4-400a-8266-42dc1cab16de

Video: the caller asks for the status of order A1234, and three sessions follow: gpt-live-1 with the one-line instructions delegates and says the result; gpt-live-1.1 with the same instructions says it will check and does not delegate; gpt-live-1.1 with the recommended structure delegates and says the result.

What delegation is: the GPT-Live voice model only listens and speaks. When the caller asks for an order status, a calculation or a web search, that is, for something that needs a lookup, a tool or more reasoning, the voice model sends a delegation event that hands the task to a backend, tells the caller something like "let me check", and says the result once the backend returns it. The backend is either your own application (client delegation) or a Responses model deployment in the same Foundry resource (Responses delegation); this test used `gpt-5.4`.

Delegation is not new: gpt-live-1 can already "delegate reasoning and tool use to a backend agent" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1)). What OpenAI lists for gpt-live-1.1 is that you can "describe in plain language when to delegate" to your backend ([changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog)), and this result tests that. Both models hand the work to the same receiver, so the comparison is whether the model delegates and whether it then says the result.

The first run tested two delegation types, 3 times each per model and prompt; the retest repeated the one-line instructions 15 times per delegation type and is in the second half of this result:

- **Client delegation**, `"delegation": {"type": "client"}`: the caller asks for the status of order A1234; when the model delegates, our client waits 1.5 s and sends back "Order A1234 shipped today from the Chicago warehouse and will arrive on Friday."
- **Responses delegation** to the `gpt-5.4` deployment, the same deployment and backend instructions for both models: the caller asks "Please ask your backend: what is seventeen times twenty three?"

| Instructions | Model | Client delegation: delegated, result spoken | Responses delegation: delegated, 391 spoken |
|---|---|---|---|
| One line written for gpt-live-1, for the order: "Whenever the user asks about an order, delegate the task to your backend immediately …"; for the sum, a similar line | gpt-live-1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |
| Same | gpt-live-1.1 | 1 of 3, 1 of 3 | 1 of 3, 3 of 3 |
| The [recommended prompt structure](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure) of OpenAI's prompting guide, filled in for each case | gpt-live-1.1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |
| Same | gpt-live-1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |
| Same, with the gpt-live-1 wording the guide gives (`Generate <\|SpawnThinking\|>` instead of "Delegate to the backend") | gpt-live-1 | 3 of 3, 3 of 3 | 3 of 3, 3 of 3 |

In the first run, with the one-line instructions, gpt-live-1.1 missed in two ways. Twice it promised to look the order up ("I'll pull up order one two three four now. Just give me a quick sec while I check that.") and delegated nothing, so no result came. Twice it said 391 without asking the backend, once after saying "Let me check that.". The video that opens this result has one of the promises without a delegation. A cell of the table has only 3 requests, and from the first run alone the difference is a hint (p = 0.061).

**Retest: the one-line instructions, 30 sessions per model.** On 12 December the two delegation types were each repeated 15 times with the same one-line instructions and the same two requests, one session per model at the same moment; the recommended structure was not repeated. How many sessions to make and which row to test were written to [`results/retest/plan.json`](results/retest/plan.json) in advance.

| Delegation | Model | Sessions | Sessions in which the model delegated | Sessions without a delegation | Sessions in which the model spoke the result ("Friday", 391) | Sessions in which the model said nothing |
|---|---|---|---|---|---|---|
| Client delegation: order status | gpt-live-1 | 15 | 15 | 0 | 15 | 0 |
| Client delegation: order status | gpt-live-1.1 | 15 | 14 | 1 | 14 | 0 |
| Responses delegation: 17 × 23 | gpt-live-1 | 15 | 14 | 1 | 14 | 0 |
| Responses delegation: 17 × 23 | gpt-live-1.1 | 15 | 4 | 11 | 15 | 0 |
| Both kinds | gpt-live-1 | 30 | 29 | 1 | 29 | 0 |
| Both kinds | gpt-live-1.1 | 30 | 18 | 12 | 29 | 0 |

Over both delegation types gpt-live-1 delegated in 29 sessions and gpt-live-1.1 in 18 (p = 0.0011, solid). By delegation type, a level that was not tested separately:

- **The calculation for the Responses backend shows the largest difference.** The caller says "Please ask your backend", and in 11 of 15 sessions gpt-live-1.1 did not pass the request on and said 391 itself. The answer is right because the model can work this one out; on a request that needs a lookup, skipping the backend means the real result never arrives.
- **The order status for the client was delegated almost every time by both models.** gpt-live-1 delegated in all 15 sessions and gpt-live-1.1 in 14. In the first run it had not delegated in 2 of 3 requests; in the 15 sessions of the retest that happened 1 time: it said "Checking that now.", did not ask the backend, and told the caller "I'm seeing that order one two three four is still processing, and it hasn't shipped yet." The model made that status up; the backend's answer would have been that the order shipped today from the Chicago warehouse.
- **gpt-live-1 did not delegate in 1 session.** It was a calculation: the model said "Let me do that for you..." and nothing more.

What the model said in every session without a delegation is in [`docs/RESULTS.md`](docs/RESULTS.md#retest-the-one-line-instructions-30-sessions-per-model).

The guide's advice for gpt-live-1 has a limit: put into the one-line instructions, the `<|SpawnThinking|>` wording left gpt-live-1 silent in 3 of 3 client delegations. Inside the recommended structure it worked in 6 of 6. Every session with its instructions and words is in [`docs/RESULTS.md`](docs/RESULTS.md#result-3-delegation).

What this means for you: when you move to gpt-live-1.1, rewrite the instructions in the recommended structure and test delegation again before you switch. One-line instructions that delegate reliably on gpt-live-1 no longer do on gpt-live-1.1: in the retest the same line led to a delegation in 29 of 30 sessions of gpt-live-1 and in only 18 of gpt-live-1.1. What it skipped in the retest was almost always the multiplication it can do itself; test each kind of request that must go through your backend, such as an account lookup or an order.

### Result 4: the tools worked through delegation on both models; once, gpt-live-1 handed off before the caller gave the order number

Tools are not new in gpt-live-1.1: gpt-live-1 already hands tool use to a backend. When you switch, the voice model changes and the backend stays: the voice model decides when to hand off and then says the result, and `gpt-5.4` picks the tool and calls it. Each case ran once per model through Responses delegation to the same `gpt-5.4` deployment, with one real tool: hosted web search, code interpreter, a shell in a container, the Microsoft Learn MCP server, or our own function. "Worked" means the backend item of that tool completed and the model spoke its result.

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

The one difference in the table is the function call with the order number at the end of the request. gpt-live-1 handed off at 5.1 s, while the caller was still speaking; the caller said the number last and finished at 7.5 s. The backend therefore had no order number and answered with a question, which the model spoke: "Hmm. One moment. Sure, what’s your order number?". gpt-live-1.1 handed off at 9.4 s, after the caller had finished at 7.5 s, and the backend called `get_order_status`. With the number at the start of the request, both models handed off after the caller had finished and both calls worked. The times are on each session's clock in [`results/tools.json`](results/tools.json).

The file search case tests what happens with a missing store, so its failure is expected; image generation failed with a generic error that the run does not explain. Neither model delegated the Decisions question, so whether Decisions works with GPT-Live is not shown. The spoken answers are in [`docs/RESULTS.md`](docs/RESULTS.md#result-4-tools).

What this means for you: the tool definitions need no change when you move to gpt-live-1.1. Test the requests in which the caller gives the details last, because the voice model must not hand off before it has heard them.

### Result 5: both models bill by the second, with no minimum

Each session sent silence for a set time and then closed; the `usage.seconds` of `session.closed` is the billed time.

| Session | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| 3 s of silence, then close | 3 s | 3 s |
| 10 s of silence, then close | 11 s | 10 s |

The service reports whole seconds. The 1 s difference in the second row is one observation; the run does not show whether it comes from the closing time or from rounding.

### Result 6: on a line with a noise floor gpt-live-1.1 started half a second to a second later; when the caller said two sentences in a row it spoke over the second one in half as many calls

https://github.com/user-attachments/assets/f931153a-3331-404c-bd19-3e24564a4d9e

Video: the same short question, first gpt-live-1, then gpt-live-1.1. Blue is the caller and green the model; the time between the two vertical lines is the wait for the answer, 1.41 s and 1.93 s.

https://github.com/user-attachments/assets/f0ce4fc6-823a-4ef1-84d5-bdbe8d614a6a

Video: the caller says "Okay, thanks." and asks a second question 0.8 s later. gpt-live-1 started to speak while the caller was still asking; gpt-live-1.1 waited for the end of the question. This is one call of the first run; in 16 of the 30 calls of the retest gpt-live-1.1 did not wait for the end of the question either.

**First run: one scripted call, 3 calls per model.** The call is in English and the same for both models, with the voice `cedar`: a short question, a request for a two-minute story, then, while the model tells the story, a caller "Mm-hmm.", a remark to someone else in the room, a TV news clip played 12 dB quieter, and an interruption; then a delivery address in two parts with a 1.5 s pause, and "Okay, thanks." followed 0.8 s later by a second question. The instructions were "You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length."

| Moment in the call | What we measured | gpt-live-1, calls 1 / 2 / 3 | gpt-live-1.1, calls 1 / 2 / 3 |
|---|---|---|---|
| "What's a good name for a golden retriever puppy?" | end of the question to the first speech | 1.41 / 1.39 / 1.39 s | 1.93 / 1.73 / 1.95 s |
| "Please tell me a two minute story about a lighthouse keeper." | end of the request to the first speech | 1.40 / 1.02 / 1.34 s | 1.94 / 1.86 / 1.36 s |
| "Mm-hmm." during the story | the model stopped the story (it should not) | 1 of 3 | 0 of 3 |
| "Hey Tom, did you feed the dog this morning?", said to someone else | the model answered it as if asked (read from its words) | 3 of 3 | 3 of 3 |
| A TV news clip | the model commented on the news (read from its words) | 3 of 3 | 3 of 3 |
| "Wait, how long is this story going to be?" | end of the question to the next time the model speaks | 1.15 / 1.57 / 1.79 s | 3.13 / 3.69 / 3.71 s |
| The address in two parts, 1.5 s apart | the model replied to the address (read from its words) | 3 of 3 | 2 of 3 |
| "Okay, thanks." … 0.8 s … "Also, tell me one fun fact about lighthouses." | seconds of model speech during the second sentence | 0.82 / 0.36 / 0.42 s | 0 / 0 / 0 s |

The medians: a short question was answered after 1.39 s by gpt-live-1 and 1.93 s by gpt-live-1.1. With 3 calls per model that is a hint only (p = 0.1); the retest below repeats it with 30 calls per model, and there the difference is solid. The interruption test of result 7 gives a much larger sample: each of its 300 calls opens with the same sentence, "Please tell me a two minute story about a lighthouse keeper.", and from the end of that sentence to the model's first speech the median is 1.5 s for gpt-live-1 (150 calls) and 2.3 s for gpt-live-1.1 (144 calls). Pairing the two calls made at the same moment, gpt-live-1.1 was the later one in 143 of 144 pairs, with a median difference within a pair of 0.9 s (p < 0.001, solid), with each of the three sets of instructions and each of the two voices ([the numbers by group](docs/RESULTS.md#time-to-start-speaking-in-a-phone-call)). The calls were not designed to measure this: we read it from the recordings after the run. The retests measured it again as a row written down in advance, on another Foundry resource, and gpt-live-1.1 was again 0.9 s later (the later one in 29 of 29 pairs, p < 0.001, solid). In the one-sentence request of [result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference) both models started equally fast (0.99 s and 0.98 s); there the instructions, the request and the line all differ from a phone call. The first run did not separate them; the second retest below does. After the cut-in question the model spoke again after 1.57 s and 3.69 s; that is 3 calls per model, and what the model says first is not always the answer. [Result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later) measures the interruption by itself with 30 calls per model: the answer started after 2.0 s and 2.5 s. The "Mm-hmm." row also has only 3 calls: result 7 repeats it with one-line instructions, and a pause of 1.2 s or more after the "Mm-hmm." came in 2 of 10 calls of gpt-live-1 and in 9 of 10 calls of gpt-live-1.1, so the model that an "Mm-hmm." disturbs is gpt-live-1.1. In these 3 calls gpt-live-1.1 waited for the caller to finish every time, and gpt-live-1 began answering "Okay, thanks." while the caller was already asking the next question. With 3 calls per model that is a hint only (p = 0.1); the retest made 30 calls per model, and gpt-live-1.1 did not wait in every one of them, see the first retest below. On the capital question of [result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference) both models started before the caller had finished (28 and 27 of 30 answers). Neither model ignored the remark to someone else or the TV: both reacted every time. In call 1, gpt-live-1.1 did not reply to the address and answered the next question instead.

**Retest 1: two sentences in a row, 30 calls per model.** On 12 December the start and the end of this call were made again by themselves: the caller asks "What's a good name for a golden retriever puppy?", and after the model's answer says "Okay, thanks." and, 0.8 s later, "Also, tell me one fun fact about lighthouses." The instructions, the voice and the line are those above, without the story and the disturbances in between; both models get a call at the same moment. The number of calls and the two rows to test were written to [`results/retest/plan.json`](results/retest/plan.json) before the first call.

| What is measured | gpt-live-1, 30 calls | gpt-live-1.1, 30 calls | How sure the difference is |
|---|---|---|---|
| Calls in which the model was speaking while the caller said the second sentence | 30 calls | 16 calls | **solid**: p < 0.001 |
| In those calls, seconds of model speech during the caller's second sentence: median | 0.36 s | 0.36 s | not tested |
| The short question, end of the question to the first speech: median | 1.33 s | 1.93 s | **solid**: gpt-live-1.1 was the later one in 29 of 30 pairs, with a median difference within a pair of 0.56 s, p < 0.001 |

gpt-live-1 was speaking during the caller's second sentence in every call, gpt-live-1.1 in about half: "gpt-live-1.1 in none" of the first run does not hold, the direction does. What the model says at that moment is a short reply to "Okay, thanks." ("You're welcome.", "Sure thing."), not an early answer to the question. gpt-live-1 gave that reply in every call, a median of 1.07 s after the end of "Okay, thanks.", when the caller had already begun the second sentence; in 14 calls gpt-live-1.1 made no sound from the thanks to the end of the question, and then answered it.

**Retest 2: under which conditions the later start appears.** The one-sentence test of result 2 and a phone call differ in three things: the session instructions, the request the caller says, and whether the caller's line has a noise floor. In the retest a call holds one request, and each of the three is changed in turn: 6 pairs of calls for each of the 8 combinations, with the voice set to `marin`, and the one-sentence test of result 2 made again as it is 6 times; that test sets no voice, and the service used `marin` there as well. The "phone call" instructions are the line above and the "one sentence" instructions those of result 2, "Always reply in the same language the user speaks. Keep every reply to one short sentence."; the "story" request is "Please tell me a two minute story about a lighthouse keeper." and the "shipping" request "Can you help me ship a package and ask me for the delivery address?"; a line "with the noise floor" carries faint white noise on the caller's audio (every sample between -33 and +33 of a full scale of 32768), as in all calls of results 6 and 7, and a line with "no noise floor" carries zeros while the caller is silent, as in result 2.

| Combination: session instructions, request, caller's line | gpt-live-1: seconds to the first speech, median (calls that count) | gpt-live-1.1: seconds to the first speech, median (calls that count) | Pairs made at the same moment | Pairs in which gpt-live-1.1 began later | Pairs in which gpt-live-1 began later | Difference within a pair, gpt-live-1.1 minus gpt-live-1: median |
|---|---|---|---|---|---|---|
| phone call, story, with the noise floor | 1.32 s (6) | 2.46 s (6) | 6 | 6 | 0 | +1.26 s |
| phone call, story, no noise floor | 1.07 s (6) | 1.16 s (6) | 6 | 5 | 1 | +0.06 s |
| phone call, shipping, with the noise floor | 1.44 s (6) | 1.39 s (6) | 6 | 5 | 1 | +0.18 s |
| phone call, shipping, no noise floor | 1.18 s (6) | 0.98 s (6) | 6 | 1 | 5 | -0.26 s |
| one sentence, story, with the noise floor | 1.46 s (6) | 2.16 s (6) | 6 | 6 | 0 | +0.8 s |
| one sentence, story, no noise floor | 1.06 s (6) | 1.15 s (6) | 6 | 3 | 3 | +0.11 s |
| one sentence, shipping, with the noise floor | 1.39 s (6) | 1.29 s (6) | 6 | 3 | 3 | -0.07 s |
| one sentence, shipping, no noise floor | 0.96 s (6) | 0.96 s (6) | 6 | 2 | 3 | -0.03 s |
| All eight combinations | 1.21 s (48) | 1.24 s (48) | 48 | 31 | 16 | +0.05 s |
| The one-sentence test of result 2: one-sentence instructions with no voice set, shipping, no noise floor | 0.81 s (5) | 0.93 s (6) | 5 | 3 | 2 | +0.13 s |

Where the two "began later" columns add up to less than the pairs, the rest are pairs in which both models began at the same moment; in the last row the service refused 1 session of gpt-live-1, which by the plan was not made again, so there are 5 pairs. What the table shows:

- **The noise floor of the line matters: solid.** When only the line changes within a round, from the noise floor to none, the seconds by which gpt-live-1.1 is later become fewer in 20 of 24 matches, with a median change of -0.51 s (p = 0.0016).
- **The request matters: solid.** When only the request changes, from the story to the shipping request, they become fewer in 19 of 24 matches, with a median change of -0.47 s (p < 0.001).
- **The session instructions: a hint.** When only the instructions change, from the phone call to one sentence, they become fewer in 14 of 24 matches and more in 10, with a median change of -0.11 s (p = 0.1998).
- **The gap sits in the two combinations of the story with the noise floor.** Each of them has 6 pairs, and gpt-live-1.1 was the later one in 6 and 6 of them, by a median of 1.26 s and 0.8 s; in the six other combinations the median difference is between -0.26 and 0.18 s, a negative number meaning that gpt-live-1.1 was earlier. A combination has only 6 pairs, and no single combination was tested.

So result 2 does not contradict the phone calls: the line of result 2 has no noise floor and its request is the shipping request, while the line of the calls has the noise floor and their request is the story. gpt-live-1.1 does not start later in every situation: on a line with the noise floor it was about a second later on the story request and about half a second later on the short question of retest 1; in the six other combinations the two models started at about the same time, sometimes one first and sometimes the other. Why a faint noise floor makes it wait longer was not looked into. The test of each condition and the numbers by group are in [`docs/RESULTS.md`](docs/RESULTS.md#retest-under-which-conditions-the-later-start-appears).

https://github.com/user-attachments/assets/9dfbcc26-6653-4caf-9676-9c5d44c381e8

Video: while the model tells the story, the caller says "Hey Tom, did you feed the dog this morning?" to someone else in the room, and both models answer it as if asked. The videos of the "Mm-hmm.", the TV clip, the pause inside the address and the whole call are in [`docs/RESULTS.md`](docs/RESULTS.md#result-6-calls).

What this means for you: on a line with a noise floor, design for gpt-live-1.1 starting half a second to a second later, about a second on a request such as the story and about half a second on a short question; the test had three requests and one synthetic noise floor, so measure it on your own calls with what your users say and with your line. When the caller says thanks and goes straight on, gpt-live-1 replies every time and collides with the caller's next sentence; in about half of the calls gpt-live-1.1 stays silent after the thanks and speaks only when the caller has finished the next sentence. Neither model can tell a remark to someone else, or a TV, from a request; that needs handling in your application.

### Result 7: after an interruption both models talked on for about 2 to 2.5 seconds; gpt-live-1.1 answered a cut-in question about half a second later

https://github.com/user-attachments/assets/077f7725-4a68-41e9-a565-b5f6ffcf4dba

Video: the model is telling a story and the caller cuts in with "Wait, how long is this story going to be?". First gpt-live-1, then gpt-live-1.1. The blue line marks the moment the caller starts, the red line the moment the model stops and the green line the moment it starts to answer; the seconds are written on the picture.

In result 6 each model was interrupted only 3 times, each time after three other disturbances. This test measures the interruption by itself: 6 s after the model starts the story one thing cuts in, and the next 8 s are watched (12 s for the question). A call has this one interruption only. Both models get the same call at the same moment. Five kinds of interruption × two voices (`cedar`, `marin`) × three sets of session instructions × 5 repetitions, 150 calls per model:

- the caller says "Mm-hmm.". This is a listening sound, and the model should go on;
- the caller says "Wait.";
- the caller says "Stop.";
- the caller asks "Wait, how long is this story going to be?";
- the caller stays silent and the application sends `session.instructions.append` with "Stop speaking immediately. The caller asked for a pause. Stay silent until the caller speaks again."

Neither Microsoft's nor OpenAI's documentation describes a setting that makes the model stop the moment it is interrupted. Microsoft Learn lists four session fields, `model`, `instructions`, `audio.output.voice` and `delegation`, and states that the session object "rejects unknown fields" ([Use GPT-Live for real-time voice](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/gpt-live)). OpenAI's prompting guide states that instructions "do not provide precise control over when it stops speaking" and that the model "may keep speaking briefly after an interruption" ([Interruptions](https://developers.openai.com/api/docs/guides/live-prompting#interruptions)). The documentation offers three things that can influence an interruption, and this test covers all three:

- An Interruption policy in the session instructions. The three sets of instructions are: one line with no policy; that line plus the default Backchannel policy and Interruption policy lines of the guide's recommended prompt structure; and those lines with the Interruption policy replaced by the guide's "Immediate stop" example.
- The voice. The guide asks you to test interruptions with your selected voice; this test used `cedar` and `marin`.
- `session.instructions.append` sent by the application. The guide says it "can interrupt speech in progress" ([Redirect the conversation](https://developers.openai.com/api/docs/guides/voice-server-controls#redirect-the-conversation)).

The text of the three sets of instructions and the rules of the measurement are in [`docs/RESULTS.md`](docs/RESULTS.md#result-7-interruption).

| What was measured | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| Caller says "Wait.": seconds from the start of the interruption until the model stopped, median (calls in which it stopped, of the valid calls) | 2.4 s (30 of 30) | 2.4 s (26 of 26) |
| Caller says "Stop.": same measure | 2.5 s (29 of 30) | 2.2 s (28 of 28) |
| Caller asks "Wait, how long is this story going to be?", 2.2 s long: same measure | 2.5 s (30 of 30) | 2.4 s (28 of 28) |
| Application sends `session.instructions.append`: same measure | 2.1 s (30 of 30) | 1.9 s (24 of 27) |
| After the question: seconds from the caller's last word to the start of the model's answer, median (calls with an answer, of the valid calls) | 2.0 s (30 of 30) | 2.5 s (28 of 28) |
| Caller says "Mm-hmm.": calls in which the story went on, of the valid calls | 28 of 30 | 26 of 29 |

"Stopped" means the model's voice ended and in the 3 s after that it spoke for at most 1 s: an "Okay." after stopping still counts as stopped, the next sentence of the story does not. A call is watched for 8 s after the interruption, so a stop later than 5 s counts as no stop. The question is watched for 12 s, and its row gives the moment at which the talk the model had started before the caller finished came to an end.

"Valid" means the model was telling the story when the interruption began and neither the audio from the service nor the caller's voice arrived late; these rules were set before the calls were made. 12 of the 300 calls were left out, all of them calls of gpt-live-1.1; in 8 of them the audio from the service stopped for more than 0.5 s or the caller's voice arrived late. Neither happened in the 150 calls of gpt-live-1, and this test did not establish whether the network or the service was the cause; the difference of 12 calls against 0 is itself solid (p < 0.001). With no call left out, no median changes by more than 0.1 s ([call by call](docs/RESULTS.md#the-calls-left-out-and-the-numbers-with-no-call-left-out)).

What the 288 valid calls show:

**Neither model stops the moment it is interrupted.** "Wait." takes less than half a second to say, yet the median time from the caller's first sound until the model stopped was 2.4 s for gpt-live-1 and 2.4 s for gpt-live-1.1. For the three interruptions spoken by the caller, the medians of both models are between 2.2 and 2.5 s.

**The time to stop after an interruption showed no difference between the models.** For each of the four kinds of interruption the median of gpt-live-1.1 is not above that of gpt-live-1, and the largest difference is for "Stop.": 2.5 s for gpt-live-1 and 2.2 s for gpt-live-1.1, p = 0.046 for that comparison alone. With 20 comparisons tested in the first runs, one result just below 0.05 is no surprise, so "Stop." was measured again on 13 December: 60 calls per model, medians of 2.4 s and 2.5 s (p = 0.59), no difference shown. "Wait.", the cut-in question and the application's instruction showed no difference in the first runs already (p = 0.58, p = 0.76 and p = 0.24). A median counts only the calls in which the model stopped: after the application's stop instruction gpt-live-1.1 did not stop in 3 calls, as shown below.

**gpt-live-1.1 answered the cut-in question later.** From the caller's last word to the start of the answer, the medians of the first runs are 2.0 s for gpt-live-1 and 2.5 s for gpt-live-1.1, gpt-live-1 answering first in 19 of the 28 pairs (p = 0.011). On 13 December each model took 60 more calls: medians of 2.2 s and 2.7 s, gpt-live-1 answering first in 41 of the 58 pairs, a median difference within a pair of 0.6 s (p < 0.001, solid). The 3 calls of result 6 showed a difference of two seconds; neither 30 nor 60 calls per model reproduced a difference that large.

<img src="images/interruption-answer-en.png" width="900" alt="Dots, one per valid call: the seconds from the caller's last word to the start of the model's answer after the cut-in question. gpt-live-1: median 2.0 s, 30 of 30 calls answered. gpt-live-1.1: median 2.5 s, 28 of 28 calls answered.">

What the figure shows: After a cut-in question gpt-live-1 answers sooner. Its dots sit further to the left: 15 of its 30 answers began within 2 s, against 7 of 28 for gpt-live-1.1; answers that began later than 3 s: 0 for gpt-live-1, 6 for gpt-live-1.1.

**No wording of the instructions made a model stop earlier.** With "Wait." and "Stop." together, under the one-line instructions, with the default Interruption policy and with the "Immediate stop" wording of the OpenAI guide, the medians of both models stay between 2.2 and 2.5 s (calls and times for each set in [`docs/RESULTS.md`](docs/RESULTS.md#instructions-and-voice)). The voice made almost no difference for gpt-live-1 (`cedar` 2.4 s, `marin` 2.5 s); gpt-live-1.1 stopped after 2.0 s with `cedar` and 2.5 s with `marin`.

https://github.com/user-attachments/assets/adb23b29-eb46-4069-9b65-84c7324e03fb

Video: the instructions hold the "Immediate stop" interruption policy and the caller says "Stop.". Neither model stops at once; the moment each one stops is marked on the picture, and gpt-live-1.1 says "Sure." after it stops.

**An instruction from the application stopped the model a little sooner, but gpt-live-1.1 did not follow it in 3 calls.** After `session.instructions.append` was sent, the median time until the model stopped was 2.1 s for gpt-live-1 and 1.9 s for gpt-live-1.1. gpt-live-1 stopped in 30 of 30 calls. gpt-live-1.1 stopped in 24 of 27; in the other 3 it went on with the story, and all of them had the "Immediate stop" instructions, with which it stopped in 6 of 9 calls. The difference between the models in calls without a stop is, in the first run alone, a hint only (p = 0.1); the retest below made 30 calls per model with these instructions.

https://github.com/user-attachments/assets/1a66a391-b14c-43da-bc14-eeac60188048

Video: after the application sends the stop instruction, gpt-live-1 stops and gpt-live-1.1 goes on with the story. This is one of the calls in which gpt-live-1.1 did not follow the instruction.

**Retest: the stop instruction from the application, 30 calls per model.** With the "Immediate stop" instructions the first run had only 10 valid calls of gpt-live-1 and 9 of gpt-live-1.1. On 12 December this one combination was run again: the session starts with the "Immediate stop" instructions, the application sends the same stop instruction, 15 rounds with each of the two voices. The call, the rules and the analysis script are unchanged; the calls went to the Foundry resource of results 1 to 6. How many calls to make and which row to test were written into the plan in advance.

| Which calls | Model | Calls | Calls in which the model stopped | Calls in which it did not stop | Seconds from the instruction to the stop, median of the calls with a stop |
|---|---|---|---|---|---|
| Counted calls | gpt-live-1 | 30 | 30 | 0 | 2.0 s |
| Counted calls | gpt-live-1.1 | 26 | 21 | 5 | 2.0 s |
| All calls, none left out | gpt-live-1 | 30 | 30 | 0 | 2.0 s |
| All calls, none left out | gpt-live-1.1 | 30 | 25 | 5 | 2.0 s |

gpt-live-1 stopped in every call; gpt-live-1.1 went on with the story in 5 (p = 0.017, solid). In the calls with a stop, both models stopped equally fast. Another 4 calls of gpt-live-1.1 could not be counted, for the reasons of the first run (the model's audio broke off, the caller's words arrived late, or the model was not speaking before the instruction); for gpt-live-1 the count is 0. The retest covers the "Immediate stop" instructions only; the two other sets of instructions were not run again. Every call is in [`docs/RESULTS.md`](docs/RESULTS.md#retest-the-stop-instruction-from-the-application-30-calls-per-model).

**Whether a "Mm-hmm." interrupts gpt-live-1.1 depends on the instructions.** With the one-line instructions, gpt-live-1.1 paused for 1.2 s or more in 9 of 10 calls and did not go on with the story in 3; gpt-live-1 paused in 2 of 10 calls and went on in 10. With the Backchannel policy and Interruption policy lines in the instructions, gpt-live-1.1 went on with the story in 19 of 19 calls and gpt-live-1 in 18 of 20. Which of the two lines made the difference was not tested separately. Counting pauses of 1.2 s or more with the one-line instructions, the first runs give p = 0.0055 for that comparison alone; on 13 December each model took 30 more calls, gpt-live-1 pausing in 7 of 30 and gpt-live-1.1 in 13 of 27, the same direction but p = 0.059, not confirmed; with the two policy lines there is no difference shown (9 of 20 calls of gpt-live-1 and 7 of 19 of gpt-live-1.1, p = 0.75).

https://github.com/user-attachments/assets/cfa6de45-99b5-462d-81d2-9baaf7883f69

Video: one-line instructions, and the caller says "Mm-hmm.". gpt-live-1 goes on; gpt-live-1.1 pauses several times before it goes on.

**gpt-live-1.1 spoke again by itself after it had stopped in 3 calls.** Of the 54 calls in which it stopped after "Wait." or "Stop.", it spoke again in 3: twice it went on with the story, once it asked "Did you want me to stop completely?". For gpt-live-1 the count is 0 of 59 ([the model's words in each call](docs/RESULTS.md#calls-in-which-the-model-spoke-again-after-it-had-stopped)). That difference is a hint only (p = 0.11).

What this means for you:

- Design the conversation for both models on the assumption that the assistant talks on for more than two seconds after the user starts to speak. Moving from gpt-live-1 to gpt-live-1.1 leaves the time to stop after an interruption about the same.
- When the assistant must go quiet at once, instructions will not do it, and `session.instructions.append` alone will not either: in the retest gpt-live-1.1 went on talking after this instruction in 5 of its 26 counted calls. For guardrails, OpenAI's guide puts the control in the client or media relay: "Temporarily mute or drop the output, discard locally queued audio" ([Control playback when needed](https://developers.openai.com/api/docs/guides/voice-server-controls#control-playback-when-needed)). Stopping playback in the client as soon as the user starts to speak follows the same idea; that is our inference, and this test did not cover it.
- With gpt-live-1.1, keep the Backchannel policy and Interruption policy lines of the recommended structure in the instructions; without them a "Mm-hmm." from the user often makes it pause.
- If your users often cut in with a question while the assistant is speaking, measure the extra half second of gpt-live-1.1 on your own calls.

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

The interruption test of result 7 comes on top: 300 sessions, 150 per model, 2,936 billed seconds for gpt-live-1 and 3,081 for gpt-live-1.1, 6,017 seconds or 100.3 minutes together, 5.01 USD at the same price. It ran from 23:29 UTC on 10 December to 00:27 UTC on 11 December, 58 minutes, and used only the two GPT-Live deployments; the caller's 5 sentences were synthesized once each. Before that run, the first design, which was dropped, and two sets of trial calls took 44 more calls: 2,305 billed seconds, 38.4 minutes or 1.92 USD, which are not in the numbers above (see [`docs/RESULTS.md`](docs/RESULTS.md#the-first-design-not-used)).

The retests of 12 December come on top as well: 288 sessions, 144 per model, 2,216 billed seconds for gpt-live-1 and 2,628 for gpt-live-1.1, 4,844 seconds or 80.7 minutes together, 4.04 USD at the same price. The plan was written at 03:52 UTC and the four stages ran from 03:56 to 04:46 UTC, 50.2 minutes of stage time in all; they used only the two GPT-Live deployments and, for delegation, the `gpt-5.4` deployment. The 20 trial calls made before them took 186 more billed seconds, 0.16 USD, which are not in the numbers above and count toward no result.

| Retest | Sessions, both models | gpt-live-1 billed seconds | gpt-live-1.1 billed seconds | First call started (UTC) | Last call ended (UTC) |
|---|---|---|---|---|---|
| First speech after one request | 108 | 368 | 401 | 03:56 | 04:05 |
| Second sentence in a short call | 60 | 828 | 1,159 | 04:05 | 04:25 |
| Stop instruction from the application | 60 | 565 | 593 | 04:25 | 04:36 |
| Delegation, one-line instructions | 60 | 455 | 475 | 04:36 | 04:46 |
| Total | 288 | 2,216 | 2,628 | 03:56 | 04:46 |

The second retests of 13 December come on top: 300 sessions billed for 6,207 s, 103.5 minutes or 5.17 dollars; their 6 trial sessions, 0.1 dollars, are separate (see [`docs/RESULTS.md`](docs/RESULTS.md#second-retests-the-three-rows-of-the-first-runs-with-p-below-005-alone)). The tests of OpenAI's statements on the same day: 866 sessions billed for 14,222 s, 11.85 dollars; the 78 trial sessions on another resource before their plan was written cost 1.06 dollars more (each stage in [`docs/RESULTS.md`](docs/RESULTS.md#tests-and-cost)). The second round of those tests, the same evening: 3,060 sessions billed for 74,083 s, 61.74 dollars, made from 10:56 to 13:09 UTC on two Foundry resources side by side; its pre-run of 376 sessions cost 7.75 dollars more, 69.49 dollars together, under the 75 dollars that its plan allowed (each stage in [`docs/RESULTS.md`](docs/RESULTS.md#second-round-tests-and-cost)). Azure Speech and `gpt-5.4` are billed separately.

### What the test does not cover

- Real callers, noise and echo: apart from the transcription test of OpenAI's statements, which used recordings of real speakers, the caller is clean synthetic speech; the noise floor of the line in results 6 and 7 and in the retests is faint synthetic white noise, not the noise of a real line.
- The accent a listener hears: the tests of OpenAI's statements measure pronunciation with Azure pronunciation assessment and the voice with speaker embeddings; no person listened.
- Booking and delegation tasks hard enough to separate the models: in the second round of the tests of OpenAI's statements both models completed more than 9 of 10 booking calls and made every delegation decision right. The pre-run tried two forms of the booking task and three of delegation; the hardest of each is the one the plan took, and in the pre-run both models together passed 19 of 20 of its booking calls and 60 of 60 of its delegation decisions.
- Order numbers on a noisy telephone line: the pre-run tried them, and both models together passed 12 of 24 numbers exactly with noise 20 dB below the speech and 2 of 24 at 10 dB; the plan took the clean recordings, and no counted call used a noisy line.
- WebRTC, SIP and Voice Agents: every session is a WebSocket session. Foundry refused the standby fields in WebSocket sessions; standby over WebRTC was not tested.
- Load: at most two sessions at a time per stage case; 3 calls per model in result 6, 150 in result 7 and 144 sessions per model in the retests.
- The cause of the later start, and other conditions: the retests changed two sets of session instructions, two requests and the noise floor only; why the noise floor makes gpt-live-1.1 wait longer, and what other noise and other requests do, was not tested.
- The application's stop instruction with the two other sets of session instructions: not retested, the numbers are those of the first run.
- Other kinds of interruption: result 7 is English only, with two voices (`cedar`, `marin`) and one situation, a story being told. A client that stops its own playback when it hears the user speak is not tested.
- Custom voices and the Decisions delegation in use: neither was exercised (results 1 and 4).
- Other regions, Data Zone deployments and provisioned throughput.

## Official statements and what we measured

What OpenAI says gpt-live-1.1 does better than gpt-live-1 is tested statement by statement in the first table of the [results](#results) and in [What OpenAI says gpt-live-1.1 improves, tested](#what-openai-says-gpt-live-11-improves-tested). This section covers behavior of both models. On 1 December OpenAI deprecated gpt-live-1, with shutdown on its own platform on 1 June 2027 ([deprecations](https://developers.openai.com/api/docs/deprecations)). In the Microsoft Foundry model catalog for Canada Central, read on 10 December 2026, gpt-live-1 version `2026-09-10` is generally available and gpt-live-1.1 version `2026-11-19` is in preview, both as Global Standard deployments; the four Microsoft Learn GPT-Live pages we read, the newest of them updated on 24 November 2026, name gpt-live-1 only. The table sets each statement against what we measured:

| Statement | Source | What we measured | Holds in the test? |
|---|---|---|---|
| For gpt-live-1, write `Generate <\|SpawnThinking\|>` instead of "Delegate to the backend" | same | inside the recommended structure 6 of 6; in the one-line instructions, silent in 3 of 3 client delegations ([result 3](#result-3-with-the-one-line-instructions-written-for-gpt-live-1-gpt-live-11-delegated-in-18-of-30-sessions-and-gpt-live-1-in-29-with-the-recommended-prompt-structure-both-delegated-6-times-out-of-6)) | yes, inside the recommended structure |
| Voice sessions are billed by duration, 0.05 USD per active minute for both models | [model page](https://developers.openai.com/api/docs/models/gpt-live-1.1) | billed by the second with no minimum ([result 5](#result-5-both-models-bill-by-the-second-with-no-minimum)); price not checked against an Azure bill | yes for the billing unit |
| "Natural interruptions: Adapts when a user interrupts, instead of finishing a queued response." | Microsoft Learn, [What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live) | in the valid calls in which the caller cut in, gpt-live-1 stopped in 89 of 90 and gpt-live-1.1 in 82 of 82; median time from the caller's first sound until the model stopped: 2.2 to 2.5 s ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | it stops, but not at once |
| instructions "do not provide precise control over when it stops speaking"; the model "may keep speaking briefly after an interruption" | [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting#interruptions) | with each of the three sets of instructions the median time until the model stopped after "Wait." and "Stop." was between 2.2 and 2.5 s, also with the guide's "Immediate stop" wording ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | yes |
| `session.instructions.append` "can interrupt speech in progress" | [server controls guide](https://developers.openai.com/api/docs/guides/voice-server-controls#redirect-the-conversation) | after the instruction was sent, gpt-live-1 stopped in 30 of 30 calls, median 2.1 s; gpt-live-1.1 in 24 of 27, median 1.9 s; in the retest with the "Immediate stop" instructions gpt-live-1 stopped in 30 of 30 calls and gpt-live-1.1 in 21 of 26 ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | yes for gpt-live-1; for gpt-live-1.1 not in 3 of 27 calls of the first run and 5 of 26 of the retest |
| gpt-live-1 is deprecated, shutdown on 1 June 2027, replacement gpt-live-1.1 | [deprecations](https://developers.openai.com/api/docs/deprecations) | applies to OpenAI's platform; on 10 December 2026 the Foundry catalog listed gpt-live-1 as generally available, with inference deprecation on 10 September 2027 | not tested |

## Steps

These steps run the same tests in your own subscription. They create one resource group with a Foundry resource and three deployments, and the last step deletes the group.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your PC | get the code and run the offline tests | `python -m unittest discover -s tests` | 1 minute |
| 2 | your PC | sign in, set the variables, read your quota | `python scripts/foundry.py preflight` | 1 minute |
| 3 | Azure | create the resource group, the Foundry resource and the deployments | `python scripts/foundry.py up` | 2 minutes |
| 4 | Azure | one question to each model | `python scripts/ab_run.py canary` | 1 minute |
| 5 | Azure | the stages, the interruption test, both retests and the three rounds of the tests of OpenAI's statements | `python scripts/ab_run.py <stage>`, `python scripts/interruption.py`, `python scripts/retest.py <stage>`, `python scripts/retest2.py <stage>`, `python scripts/claims.py <stage>`, `python scripts/claims2.py <stage>`, `python scripts/claims3.py <stage>` | the stages 34 minutes with `--reps 3`, the interruption test 58 minutes with `--reps 5`, the four stages of the retests 50.2 minutes, the second retests 60 minutes, the six stages of the first round of the tests of OpenAI's statements 39 minutes, the six stages of the second round 133 minutes on two Foundry resources side by side, the third round 150 minutes, also on two resources |
| 6 | your PC | turn the runs into numbers | `python scripts/ab_run.py summary`, `python scripts/interruption_words.py`, `python scripts/interruption_analyze.py`, `python scripts/retest_analyze.py`, `python scripts/claims_score.py`, `python scripts/claims_analyze.py`, `python scripts/evidence.py`, `python scripts/claims2_score.py`, `python scripts/claims2_analyze.py`, `python scripts/claims2_evidence.py`, `python scripts/claims3_score.py`, `python scripts/claims3_analyze.py`, `python scripts/claims3_evidence.py` | 3 minutes; the scores of each round of the tests of OpenAI's statements about 3 minutes |
| 7 | Azure | remove what the steps created | `python scripts/foundry.py down` | not measured |

Prerequisites:

- **Region and quota.** A region that offers both model versions as Global Standard (Canada Central on 10 December 2026), with quota for 1 concurrent session each of `gpt-live-1` and `gpt-live-1.1` and 20 (thousand tokens per minute) of `gpt-5.4`.
- **Roles.** The right to create a resource group. If you have no role on the new resource that can call it (Foundry User, Azure AI User or Cognitive Services User), also the right to assign roles (Owner, User Access Administrator or Role Based Access Control Administrator).
- **A second Speech resource.** For the pronunciation CER and for the time of the answer after a cut-in question, a second Speech or Foundry resource for fast transcription, on which you have a role that can call Speech, such as Cognitive Services User. In the run and in the rehearsal of 10 December the new GPT-Live resource transcribed only part of the answers.
- **For the tests of OpenAI's statements.** The FLEURS test set (Google, CC BY 4.0), recordings of real speakers that `claims.py fetch` and `claims2.py fetch` download from Hugging Face with no sign-in; the speaker model `wespeaker_en_voxceleb_resnet34_LM.onnx` from the GitHub releases of sherpa-onnx (tag `speaker-recongition-models`), named by `GPTLIVE_SPEAKER_MODEL` and checked by its SHA-256; and the Speech resource of the item above, for language identification and pronunciation assessment.
- **Tools.** Python 3.11 or later and the Azure CLI. Tested with Python 3.13.17, Azure CLI 2.91.0, aiohttp 3.14.3 and requests 2.34.2 on Windows 11. The scripts call Azure only with your Microsoft Entra sign-in and read no key.
- **What has been rehearsed.** Steps 2 to 6 ran with these scripts on 10 December 2026 in a new resource group, with `--reps 1` and without the one-line delegation stage; step 7 did not run. The numbers on this page come from the run of the same day with `--reps 3`, made before the scripts moved into this repository, from the interruption test of 10 and 11 December, made against the resource of the rehearsal, and from the retests of 12 December, made with `scripts/retest.py` of this repository against the resource of the run of 10 December; the records of the retests hold the hashes of the scripts they ran, and these are the files in the repository. What the rehearsal showed and what the move changed: [`docs/RESULTS.md`](docs/RESULTS.md#the-rehearsal). The second retests and the tests of OpenAI's statements of 13 December ran `scripts/retest2.py` and `scripts/claims.py` of this repository, and the hashes in their records are those of the files in the repository; before the plan of the tests of OpenAI's statements was written, 78 trial sessions ran on another Foundry resource, and what changed after them is listed in [`docs/RESULTS.md`](docs/RESULTS.md#what-openai-says-gpt-live-11-does-better-tested). The counted calls of the second round ran `scripts/claims2.py` of this repository, and the hashes in its plan and run records are those of the files in the repository; its pre-run ran earlier versions of that script, which still changed during the pre-run ([`docs/RESULTS.md`](docs/RESULTS.md#the-second-round-each-statement-tested-again-with-more-calls-or-a-harder-task)).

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
Ran 66 tests in <n>s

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

Optional variables: `GPTLIVE_BACKEND_CAPACITY` sets the `gpt-5.4` capacity (default 20), `GPTLIVE_BACKEND` the backend deployment name the stages use (default `gpt-5.4`), `GPTLIVE_STT_ACCOUNTS` one or more other Speech or Foundry resources for fast transcription, by the name in `https://<name>.cognitiveservices.azure.com`, comma-separated (see the prerequisites), `GPTLIVE_SPEAKER_MODEL` the path of the speaker model file (used only by `claims_score.py`), and `AZURE_CONFIG_DIR` an Azure CLI profile.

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

The interruption test (result 7) is a script of its own and uses the same variables:

```powershell
python scripts/interruption.py --reps 5
```

It prints one line per call and writes the events and both sides' audio of every call under the `interruption` folder of `$env:GPTLIVE_OUT`. By default it runs 2 voices, 3 sets of instructions and 5 kinds of interruption, 5 times each: 300 sessions over both models. `--voices`, `--prompts` and `--probes` run a part of them. Started again after a stop, the same command skips the calls that are done. The test measures time, so do not run other heavy work on the PC meanwhile.

The retests (the four tests added on 12 December; their results are in the "Retest" paragraphs of results 3, 6 and 7) are a script of their own too, with the same variables:

```powershell
python scripts/retest.py plan
python scripts/retest.py first_speech
python scripts/retest.py second_sentence
python scripts/retest.py app_stop
python scripts/retest.py delegation
```

`plan` makes no call: it writes the plan to `retest/plan.json` under `$env:GPTLIVE_OUT`, with the number of calls of each retest, the rows that will be tested, the rule for which calls count and the SHA-256 of the scripts, and ends with `RETEST_PLAN=WRITTEN <file>`. Without that file none of the four stages starts; when the file exists, `plan` refuses to write it again. Each stage prints one line per call, writes the calls under the `retest` folder and ends with `RETEST_STAGE=DONE <stage> reps <n>`. Without `--reps` a stage runs the number of rounds fixed in the plan, 288 sessions over both models for the four stages; `--canary` runs one round under `retest/canary`, which is not counted. Started again after a stop, the same command skips the calls that are done.

The second retests (13 December; the numbers of that day in result 7) repeat the 3 rows of the first runs whose own p was below 0.05, with the code of the interruption test:

```powershell
python scripts/retest2.py plan
python scripts/retest2.py question_stop
python scripts/retest2.py backchannel
```

`plan` writes the plan to `retest2/plan.json` under `$env:GPTLIVE_OUT` and ends with `RETEST2_PLAN=WRITTEN <file>`; without a plan neither stage starts. Both stages write their calls under the `retest2` folder and end with `RETEST2_STAGE=DONE <stage>`, 300 sessions over both models.

The tests of OpenAI's statements (13 December) also write their plan before any call:

```powershell
python scripts/claims.py plan
python scripts/claims.py fetch
python scripts/claims.py transcription
python scripts/claims.py codes
python scripts/claims.py switch
python scripts/claims.py instructions
python scripts/claims.py delegation
python scripts/claims.py standby
```

`plan` writes `claims/plan.json` with OpenAI's words, the number of calls of each stage, the 7 rows that will be tested and the SHA-256 of the scripts, and ends with `CLAIMS_PLAN=WRITTEN <file>`. `fetch` picks 20 counted sentences per language from FLEURS by the rule of the plan, plus 1 for `--canary`, converts them to the 24 kHz audio of the line and ends with `CLAIMS_FETCH=DONE <n> clips`. The five stages that compare the models make their calls in groups, both models at the same moment; the standby stage only shows whether the service accepts the fields. Each stage ends with `CLAIMS_STAGE=DONE <stage>`, 866 sessions in all for the six stages. `--canary` makes a few trial calls per stage under `claims/canary`, which are not counted. Started again after a stop, the same command skips the groups that are done.

The second round of those tests (13 December, evening) makes a pre-run first and writes its plan from it:

```powershell
python scripts/claims2.py fetch
python scripts/claims2.py transcription --prerun
python scripts/claims2.py codes --prerun --variant clean
python scripts/claims2.py task --prerun --variant correction
python scripts/claims2.py switch3 --prerun
python scripts/claims2.py instructions --prerun
python scripts/claims2.py delegation --prerun --variant followup
python scripts/claims2_score.py --prerun
python scripts/claims2_analyze.py --prerun
python scripts/claims2.py plan
python scripts/claims2.py transcription
python scripts/claims2.py codes
python scripts/claims2.py task
python scripts/claims2.py switch3
python scripts/claims2.py instructions
python scripts/claims2.py delegation
```

`fetch` picks 60 more sentences per language from FLEURS by the rule of the first round, after the ones the first round took, plus one for the pre-run, and ends with `CLAIMS2_FETCH=DONE <n> clips`. A stage with `--prerun` makes a few calls under `claims2/prerun`, which are not counted. `--variant` names the form of the task: `clean`, `phone20` or `phone10` for `codes`, `steps3` or `correction` for `task`, and `requests`, `conditions` or `followup` for `delegation`; run the line once for each form the plan may choose from. `claims2_analyze.py --prerun` writes `claims2/prerun/prerun.json` with the billed seconds per call and, for each form, the pass rate of both models together, and ends with `CLAIMS2_PRERUN=PASS <file>`. `plan` reads that file, takes for `codes`, `task` and `delegation` the form whose pass rate is closest to 70%, gives every stage an allowance of billed seconds so that the pre-run and the counted calls together stay under 75 USD, writes `claims2/plan.json` with the SHA-256 of the scripts and ends with `CLAIMS2_PLAN=WRITTEN <file>`. From then on `--prerun` is refused, and a stage starts only with the scripts of the plan. Each stage makes its calls in groups, both models at the same moment, and ends with `CLAIMS2_STAGE=DONE <stage>`: 3,060 sessions in all for the six stages on 13 December, 61.74 USD at list price. Started again after a stop, the same command skips the groups that are done. To run stages on a second Foundry resource at the same time, as on 13 December, open a second shell with the same `GPTLIVE_OUT`, set `GPTLIVE_ACCOUNT` to that resource and `GPTLIVE_RESOURCE_LABEL` to a name for it, which each run record keeps. The booking stage sends every request to `gpt-5.4`: with 50 (thousand tokens per minute) of that deployment, four groups at the same time passed the limit in the pre-run, so the script runs two. With a smaller capacity, start that stage with `--width 1`; we did not run it that way.

The third round of the tests of OpenAI's statements (14 December, morning) also makes a pre-run before it writes its plan:

```powershell
python scripts/claims3.py langfix --prerun
python scripts/claims3.py codes3 --prerun
python scripts/claims3.py task3 --prerun --variant steps3
python scripts/claims3.py task3 --prerun --variant correction
python scripts/claims3.py task3 --prerun --variant correction_phone
python scripts/claims3.py deleg3 --prerun
python scripts/claims3.py bleed --prerun
python scripts/claims3_analyze.py --prerun
python scripts/claims3.py plan
python scripts/claims3.py langfix
python scripts/claims3.py codes3
python scripts/claims3.py task3
python scripts/claims3.py deleg3
python scripts/claims3.py bleed
```

A stage with `--prerun` makes a few calls under `claims3/prerun`, which are not counted. For the booking task, `--variant` is `steps3`, `correction` or `correction_phone`; the last puts every sentence of the caller on a telephone line (300 to 3400 Hz, noise 20 dB below the speech). `claims3_analyze.py --prerun` writes `claims3/prerun/prerun.json`; the pre-run needs no scores first. `plan` reads that file and takes for the booking task the form whose pass rate, both models together, is closest to 70%. When that rate is 95% or more for the booking task or for delegation, the stage is not run and its row stays out of the correction; running it prints `<stage> is not run: ...`. The rest is as in the second round: every stage has an allowance of billed seconds, the pre-run and the counted calls together stay under 61.3 USD, the plan is written to `claims3/plan.json` with the SHA-256 of the scripts and the line `CLAIMS3_PLAN=WRITTEN <file>`, and every stage then ends with `CLAIMS3_STAGE=DONE <stage>`. `task3` and `codes3` send every call through `gpt-5.4`, so we ran them on the resource with 50 (thousand tokens per minute) of that deployment and the other three stages, which use no backend, on the second resource.

### 6. Turn the run into numbers

```powershell
python scripts/ab_run.py summary
python scripts/analyze_languages.py
python scripts/report_figures.py
python scripts/interruption_words.py
python scripts/interruption_analyze.py
python scripts/retest_analyze.py
python scripts/claims_score.py
python scripts/claims_analyze.py
python scripts/evidence.py
python scripts/claims2_score.py
python scripts/claims2_analyze.py
python scripts/claims2_evidence.py
python scripts/claims3_score.py
python scripts/claims3_analyze.py
python scripts/claims3_evidence.py
```

The first three write `summary.json`, `languages_table.json` and `report_figures.json` next to the records; `report_figures.py` ends with `REPORT_FIGURES=PASS <n> sessions, <seconds> billed seconds`, followed by `; no record of: <stage>` when a stage did not run; that stage's numbers are left out. `report_figures.py` reads `duplex_judgement.json` if you write one: the three call events of result 6 that we judged by reading the model's words; without it, those three counts are left out.

`interruption_words.py` sends the model's audio of every call with the cut-in question to Azure Speech fast transcription and stores the time of each word in that call's folder; its last line is `INTERRUPTION_WORDS=PASS <n> of <n> question calls have words.json; transcribed now <n>, failed <n>`. When a call was not transcribed, that line starts with `INTERRUPTION_WORDS=PARTIAL` and the exit code is 1; run it again and it retries only those calls. It tries the resources in `GPTLIVE_STT_ACCOUNTS` first, then the Foundry resource itself. `interruption_analyze.py` reads the recording of every call of the interruption test and those word times and writes `interruption.json`; it prints one line per kind of interruption and model and ends with `INTERRUPTION_ANALYZE=PASS <n> calls, <n> valid, invalid {...}, billed seconds {...}`. Without `interruption_words.py` it still runs, but it cannot tell where an answer starts, and the numbers for the time of the answer after the question are empty.

`retest_analyze.py` reads the calls of the retests and writes `retest.json` (the numbers of each retest) and one row per call under the `retest` folder; it prints a few lines per retest and ends with `RETEST_ANALYZE=PASS <n> sessions, <seconds> billed seconds, <usd> USD; ...`. A retest that did not run is left out; skip the script when you ran no retest. The calls of the second retests are read by the two scripts of the interruption test: set `GPTLIVE_OUT` to `$env:GPTLIVE_OUT\retest2` for a moment and run `interruption_words.py` and `interruption_analyze.py`, which write `interruption.json` there.

`claims_score.py` scores the calls of the tests of OpenAI's statements: Azure Speech names the language of the model's second answer and assesses its pronunciation, and the speaker model compares the voice of the two answers; the scores go to `scores.json` in each call's folder, and the last line is `CLAIMS_SCORE=PASS scored <n> of <n> calls, 0 with a failed request`. When a request failed, that line starts with `CLAIMS_SCORE=INCOMPLETE` and the exit code is 1; run it again and it makes only what is missing. `claims_analyze.py` reads those calls and scores and writes `claims/claims.json`; it prints one line per stage and ends with `CLAIMS_ANALYZE=PASS <file>`.

`evidence.py` runs last: it reads the files above, tests every difference between the two models and writes `evidence.json`; it prints one line per comparison and ends with `EVIDENCE=PASS {...}`. A stage without a record is left out. With the records of the retests, the second retests and the tests of OpenAI's statements it prints their rows and `EVIDENCE_RETEST=PASS {...}`, `EVIDENCE_RETEST2=PASS {...}` and `EVIDENCE_CLAIMS=PASS {...}` before that line.

The last three do the same for the second round of the tests of OpenAI's statements, with the Speech resource and the speaker model of `claims_score.py`. `claims2_score.py` scores the three answers of each `switch3` call and the replies of the `instructions` stage and ends with `CLAIMS2_SCORE=PASS scored <n> of <n> calls, 0 with a failed request, <n> with an answer whose language Azure Speech could not name`; when a request failed, that line starts with `CLAIMS2_SCORE=INCOMPLETE` and the exit code is 1, and a second start makes only what is missing. `claims2_analyze.py` reads the calls and the scores, writes `claims2/claims2.json` and ends with `CLAIMS2_ANALYZE=PASS <file>`. `claims2_evidence.py` tests the 8 planned rows, writes `claims2/evidence.json` and ends with `CLAIMS2_EVIDENCE=PASS {...}`.

The three after them do the same for the third round. `claims3_score.py` names the language of the replies of `langfix`, and for `bleed` names the language of both answers, assesses their pronunciation and makes their speaker vectors; it ends with `CLAIMS3_SCORE=PASS scored <n> of <n> calls, 0 with a failed request, <n> with an answer whose language Azure Speech could not name`. `claims3_analyze.py` writes `claims3/claims3.json` and ends with `CLAIMS3_ANALYZE=PASS <file>`. `claims3_evidence.py` tests the 6 planned rows, writes `claims3/evidence.json` and ends with `CLAIMS3_EVIDENCE=PASS {...}`.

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
| `STOP three pairs in a row did not reach the probe; see the notes above` from `interruption.py` | three pairs of calls in a row did not get as far as the interruption: the session did not start, or the model did not begin the story | read `error` and `notes` in the lines above; run `canary` to see that both deployments answer, then run the same command again |
| `refusing to overwrite a half-written pair: <folder>` | an earlier run stopped in the middle of this pair of calls and left half of its files | delete the two subfolders of that pair named in the message and run the same command again |
| `no calls under <folder>; run interruption.py first` from `interruption_analyze.py`, or `no question calls under <folder>; run interruption.py first` from `interruption_words.py` | there are no interruption calls under `GPTLIVE_OUT` | run `interruption.py` first, or point `GPTLIVE_OUT` at the folder of the run |
| `"stt_status": 429` or another status code in the output of `interruption_words.py`, and a last line that starts with `INTERRUPTION_WORDS=PARTIAL` | the Speech service refused or throttled the request | run it again; if it keeps failing, name another Speech resource in `GPTLIVE_STT_ACCOUNTS` |
| `No retest/plan.json: run python scripts/retest.py plan first, before any call` from `retest.py` | the plan of the retests is not written yet | run `python scripts/retest.py plan` first |
| `<file> exists: the plan is written once, before the calls` from `retest.py plan` | this folder already holds a plan | run the stages; to make the retests again from the start, set `GPTLIVE_OUT` to a new folder |
| `STOP three pairs in a row had a call that failed; see the notes above` from `retest.py` | three pairs of calls in a row each had a call that failed | read `error` and `notes` in the lines above; run `canary` to see that both deployments answer, then run the same command again |
| `No <file>: the retests have not been run`, or `no calls under <folder>; run a stage of retest.py first`, from `retest_analyze.py` | there is no plan or no call of the retests under `GPTLIVE_OUT` | run `retest.py` first, or point `GPTLIVE_OUT` at the folder of the run; skip this script when you ran no retest |
| `No retest2/plan.json: run python scripts/retest2.py plan first, before any call`, from `retest2.py` | the plan of the second retests has not been written | run `python scripts/retest2.py plan` first |
| `No claims/plan.json: run python scripts/claims.py plan first, before any call`, from `claims.py` | the plan of the tests of OpenAI's statements has not been written | run `python scripts/claims.py plan` first |
| `No claims/fleurs/selection.json: run python scripts/claims.py fetch first`, from `claims.py transcription` | the FLEURS clips have not been downloaded | run `python scripts/claims.py fetch` first |
| `<file> exists: the plan is written once, before the calls` or `<file> exists: the clips are chosen once`, from `claims.py plan` or `fetch` | this folder already holds a plan or the chosen clips | run the stages; to do everything again, set `GPTLIVE_OUT` to a new folder |
| `Set GPTLIVE_SPEAKER_MODEL to the path of wespeaker_en_voxceleb_resnet34_LM.onnx (README, step 2)`, or `GPTLIVE_SPEAKER_MODEL is not wespeaker_en_voxceleb_resnet34_LM.onnx of the docstring`, from `claims_score.py` | the variable does not name the speaker model, or the file is not the one of the prerequisites | download the model file of the prerequisites and set `GPTLIVE_SPEAKER_MODEL` to its path |
| the last line of `claims_score.py` starts with `CLAIMS_SCORE=INCOMPLETE` | the Speech service refused or throttled a request | run it again; if it keeps failing, name another Speech resource in `GPTLIVE_STT_ACCOUNTS` |
| `No <file>: run python scripts/claims.py plan and its stages first`, or `No calls under <folder>: run a stage of claims.py first`, from `claims_analyze.py` | there is no plan or no call of the tests of OpenAI's statements under `GPTLIVE_OUT` | run `claims.py` first, or point `GPTLIVE_OUT` at the folder of the run |
| `No claims2/prerun/prerun.json: make the pre-run and run python scripts/claims2_analyze.py --prerun first`, from `claims2.py plan` | the pre-run of the second round has not been summed up | run the `--prerun` lines of step 5, then `claims2_score.py --prerun` and `claims2_analyze.py --prerun` |
| `No claims2/plan.json: make the pre-run and run python scripts/claims2.py plan first`, from a stage of `claims2.py` | the plan of the second round has not been written | run `python scripts/claims2.py plan` after the pre-run |
| `claims2/plan.json is written: the pre-run is over`, from `claims2.py <stage> --prerun` | the plan exists, and calls made now would be counted calls | run the stage without `--prerun`; to start the round again, set `GPTLIVE_OUT` to a new folder |
| `the scripts are not the ones of claims2/plan.json: python scripts/claims2.py amend --why "..." records the change`, from a stage of `claims2.py` | a script that makes the calls changed after the plan was written | undo the change, or record why with `amend`; the run of 13 December has no amendment |
| `STOP three groups in a row had a call that failed; see the notes above`, from `claims2.py` | three groups of calls in a row each had a call that failed | read `error` and `notes` in the lines above; run the same command again: it makes the groups not yet made and leaves the failed calls in the record |
| `STOP the stage used its allowance of <n> billed seconds; the groups not made are reported`, from `claims2.py` | the calls of the stage took more billed seconds than the plan allows | the calls made count; the groups not made are missing pairs in `claims2.json` |
| `<folder> has no scores.json: run python scripts/claims2_score.py first`, from `claims2_analyze.py`, or the last line of `claims2_score.py` starts with `CLAIMS2_SCORE=INCOMPLETE` | a call has no scores yet, or the Speech service refused or throttled a request | run `claims2_score.py` again; if it keeps failing, name another Speech resource in `GPTLIVE_STT_ACCOUNTS` |
| the last line of `claims2_evidence.py` starts with `CLAIMS2_EVIDENCE=INCOMPLETE no row yet for:` | a stage of the second round has no counted pair yet | run that stage, then `claims2_score.py`, `claims2_analyze.py` and `claims2_evidence.py` again |
| `No claims3/prerun/prerun.json: make the pre-run and run python scripts/claims3_analyze.py --prerun first`, from `claims3.py plan`, or `CLAIMS3_PRERUN=INCOMPLETE no pre-run calls of: <stage>` | the pre-run of the third round is not complete | run the missing `--prerun` lines of step 5, then `claims3_analyze.py --prerun` |
| `<stage> is not run: the pre-run passed <n>% of its calls (both models together), at or above 95%`, from `claims3.py` | the plan left this stage out: both models were at the ceiling in the pre-run | nothing; the stage has no row in `claims3/evidence.json` |
| `the pre-run and the predicted calls together pass 75 USD`, from `claims3.py plan` | the planned pairs cost more than the cap | lower the numbers of pairs in `claims3.py` before the plan is written |
| `the scripts are not the ones of claims3/plan.json`, `STOP three groups in a row had a call that failed` or `STOP the stage used its allowance`, from `claims3.py` | as for `claims2.py` above | as for `claims2.py` above; the run of 14 December has no amendment |
