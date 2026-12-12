# gpt-live-1.1 and gpt-live-1 on Microsoft Foundry: Voices, 10 Languages, Delegation, Tools and Full-Duplex Calls, Measured Side by Side

[![Measured](https://img.shields.io/badge/measured-10%E2%80%9312%20Dec%202026%20%C2%B7%20Canada%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Models](https://img.shields.io/badge/models-gpt--live--1%20(GA)%20%C2%B7%20gpt--live--1.1%20(preview)-0078D4)](#purpose)
[![Videos](https://img.shields.io/badge/videos-30%20with%20sound%2C%20play%20on%20the%20page-0078D4)](docs/RESULTS.md#how-the-videos-are-made)
[![Run it](https://img.shields.io/badge/run%20it-Python%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-37%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

A team that runs a voice assistant on gpt-live-1 has to decide whether to move to gpt-live-1.1, which OpenAI released on 19 November 2026 and Microsoft Foundry offers in preview, and what to change when it does. GPT-Live is the full-duplex voice API of Microsoft Foundry: the model listens while it speaks, and it hands requests that need reasoning or tools to a backend while the conversation goes on ([What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live)). We sent the same audio to both models at the same moment, from one client to one Foundry resource, to answer seven questions:

1. Which voice names does each model accept, and do the non-English and new voices speak?
2. How well does each model hear, answer and pronounce 10 languages?
3. Does delegation still happen with instructions written for gpt-live-1?
4. After the switch, do the tools that the backend calls through Responses delegation still work?
5. How is a session billed?
6. How does each model behave in a full-duplex call: speed, backchannels, side talk, TV sound, interruption and pauses?
7. When the model is interrupted while it speaks, how long does it talk on, and do the three things the documentation offers shorten that?

The answers are under [Results](#results), which open with three tables of the differences between the two models and how sure each one is. A result that has recordings opens with a video with sound that plays on this page, showing the waveforms of the caller and the model, the measured moments and the model's words. What OpenAI and Microsoft say about GPT-Live, set against our measurements, is under [Official statements and what we measured](#official-statements-and-what-we-measured). To run the same tests in your own subscription, follow the [Steps](#steps).

<img src="images/test-setup-en.png" width="900" alt="Test setup diagram. Left frame, the test client, a Windows virtual machine in Japan East: scripts/ab_run.py runs one stage at a time and opens one session per model at the same moment; caller audio is Azure text-to-speech clips sent as 24 kHz PCM16 in real time in 100 ms frames, silence included; it keeps every server event and both sides' audio. A dashed box lists what is read from each session: the input transcript against the synthesized text gives the recognition error rate (CER); model audio in 20 ms windows, speech meaning RMS above 400, gives when the model starts and stops talking; a fast transcription of the model audio against the model's own transcript gives the pronunciation CER; the usage of session.closed gives the billed seconds; delegation and backend item events show whether work was handed off and which tool ran. Right frame, our subscription with one resource group in Canada Central: a Foundry resource (AIServices) with key sign-in off, holding the deployments gpt-live-1 2026-09-10 generally available Global Standard, gpt-live-1.1 2026-11-19 preview Global Standard, and gpt-5.4 2026-03-05, the Responses backend for delegated work and tools, reached from the GPT-Live deployments by a dashed arrow labeled delegation; Azure Speech on the same resource for text to speech and fast transcription; Microsoft Entra ID, the client signs every call with a token from az account get-access-token, no keys; hosted tools the backend calls: web search, code interpreter, shell in a container, the Microsoft Learn MCP server, and our own function that returns a fixed order status. Below, outside the resource group: a second Speech resource in Southeast Asia that transcribed 80 of the 120 answers, where the first resource returned an error.">

What the figure shows: the only difference between the two sides of every comparison is the model. Both deployments live in the same Foundry resource, the client opens their sessions at the same moment with the same audio, and the same code reads the results. The figure is our own drawing with the official Azure and Microsoft Entra icons: the Microsoft Learn GPT-Live pages have no figure, and the Ignite 2026 slide that names GPT-Live (session BRK244, slide 12 of the [public deck](https://ignite.microsoft.com/en-US/sessions/BRK244), "Announcing: Voice Agents in Foundry") is about the Voice Agents product, which this test does not use.

Five things to know before you rely on a number: gpt-live-1.1 is a preview model, and Microsoft Learn says of preview models that "Microsoft doesn't recommend using preview models in production" and that their deployments are upgraded to later versions ([Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)), and on 10 December 2026 the catalog set the end of inference for this preview version for 19 February 2027; results 1 to 6 come from one run on 10 December 2026 and result 7 from one run on 10 and 11 December, so a count such as "1 of 3" is what happened in that run, not a rate; the retests of 12 December made four of those tests again with 30 to 54 sessions per model, and are written under "Retest" in results 3, 6 and 7; every word the caller says is Azure text to speech, clean audio with no echo, and real callers will be harder for both models, and in the calls of results 6 and 7 the caller's audio also carries a faint synthetic noise floor, which results 1 to 5 do not have; a model "starts speaking" at the first 20 ms window of its audio whose RMS is above 400, because GPT-Live streams silence as well, and CER is the character error rate after removing spaces and punctuation, with the details in [`docs/RESULTS.md`](docs/RESULTS.md#method); and in `results/` the resource names are placeholders and the records hold no key or token.

## Results

**The verdict first: this test answers "does moving from gpt-live-1 to gpt-live-1.1 break anything"; it cannot answer "which model is stronger".** In the first runs (10 and 11 December) the two models were compared on 21 points; only 3 differences were solid, and 6 were hints only, resting on 3 to 6 sessions per model or on a few calls out of several dozen. On 12 December we ran retests to a plan written down in advance: 4 of the hints and 1 of the solid differences again, with 30 sessions per model, and 3 more rows to find the conditions under which gpt-live-1.1 starts later. 7 of the 8 retest rows are solid, and all 5 repeated rows point the same way as the first runs. The solid differences of both rounds:

- **Two in favor of gpt-live-1.1.** It pronounced the 10 languages more accurately. When the caller said thanks and went straight on with another sentence, it spoke at the same time as the caller in fewer calls: 16 of 30, against 30 of 30 for gpt-live-1.
- **Four in favor of gpt-live-1.** On a line with a noise floor gpt-live-1.1 started to speak later: about 0.9 s later on the request for a story and about 0.56 s later on a short question; without the noise floor, or with the shipping request instead of the story, that gap became smaller (the effect of these two conditions is solid as well), and its size is under [result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls). With the one-line instructions written for gpt-live-1, gpt-live-1.1 delegated in only 18 of the 30 sessions that needed the backend, and gpt-live-1 in 29. After the application sent a stop instruction, gpt-live-1.1 went on talking in 5 of 26 calls, and gpt-live-1 stopped in all 30. And 12 of the 150 calls of gpt-live-1.1 in the interruption test could not be counted, because its audio stopped, the caller's audio arrived late or it was not speaking when the interruption came, against 0 calls of gpt-live-1.

3 more differences are likely: gpt-live-1.1 answered a cut-in question about half a second later; with one-line instructions a single "Mm-hmm." made it pause more often; and after the caller said "Stop." it stopped about 0.3 s sooner. Speaking again after a stop and the recognition error rate remain hints only; they were not retested. The time a model talks on after the other kinds of interruption, the time to answer a one-sentence request on a line without a noise floor, voices, tools and billing showed no difference.

**1. Differences that hold** (the first seven rows are solid, the last three likely; numbers marked "retest" come from the retests of 12 December)

| What is compared | gpt-live-1 | gpt-live-1.1 | Better | How sure the difference is |
|---|---|---|---|---|
| Pronunciation CER, lower is better: two sentences in each of 10 languages, 60 answers per model ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference)) | 2.3% on the shipping request, 18.4% on the capital question | 0.9% on the shipping request, 5.7% on the capital question | gpt-live-1.1 | **solid**: lower for gpt-live-1.1 in 10 of the 10 languages, p = 0.002 |
| Time to start speaking in a phone call after a request for a story, on a line with a noise floor: the same request that opens every call of the interruption test, end of the request to the first speech, median ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | first run 1.5 s, 150 calls; retest 1.5 s, 30 calls | first run 2.3 s, 144 calls; retest 2.3 s, 29 calls | gpt-live-1 | **solid** in both rounds: in the first run gpt-live-1.1 was the later one in 143 of the 144 pairs of calls made at the same moment, with a median difference within a pair of 0.9 s, p < 0.001; the retest went to another Foundry resource, and it was the later one in 29 of 29 pairs, by 0.9 s, p < 0.001. Without the noise floor on the line, or with the shipping request, the gap is smaller (both solid, p = 0.0016 and p < 0.001) |
| A short question in a phone call, end of the question to the first speech, on a line with a noise floor: median of the 30 retest calls per model ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | 1.33 s | 1.93 s | gpt-live-1 | **solid**: gpt-live-1.1 was the later one in 29 of the 30 pairs of calls made at the same moment, with a median difference within a pair of 0.56 s, p < 0.001; the first run had 3 calls per model, 1.39 s and 1.93 s, a hint (p = 0.1) |
| The caller says "Okay, thanks." and goes on with another sentence 0.8 s later: calls in which the model was speaking during that sentence, retest ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | 30 of 30 | 16 of 30 | gpt-live-1.1 | **solid**: p < 0.001; the first run had 3 calls per model, 3 and 0 calls, a hint (p = 0.1). What the model says at that moment is a short reply to the thanks, not an early answer to the question |
| One-line instructions written for gpt-live-1: sessions with a delegation among those that needed the backend, 30 retest sessions per model ([result 3](#result-3-with-the-one-line-instructions-written-for-gpt-live-1-gpt-live-11-delegated-in-18-of-30-sessions-and-gpt-live-1-in-29-with-the-recommended-prompt-structure-both-delegated-6-times-out-of-6)) | 29 | 18 | gpt-live-1 | **solid**: p = 0.0011; the difference is in the calculation handed to the Responses backend (14 and 4 of 15 sessions), and the order status went to the client in 15 and 14; the first run had 6 requests per model, 6 and 2 delegations, a hint (p = 0.061) |
| The application sends a stop instruction, session started with the "Immediate stop" instructions: calls in which the model did not stop, retest ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 0 of 30 | 5 of 26 | gpt-live-1 | **solid**, with the largest p of the 7 solid retest rows: p = 0.017; the first run, all three sets of instructions together, had 0 of 30 and 3 of 27, a hint (p = 0.1) |
| Calls of the interruption test that could not be counted: the model's audio stopped, the caller's audio arrived late, or the model was not speaking when the interruption came ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 0 of 150 | 12 of 150 | gpt-live-1 | **solid**: p < 0.001; whether the model, the preview service or the network was the cause was not established. In the stop-instruction calls of the retest the counts are 0 of 30 and 4 of 30, not tested |
| A question cut in while the model speaks, end of the question to the start of the answer: median ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 2.0 s, 30 calls | 2.5 s, 28 calls | gpt-live-1 | **likely**: gpt-live-1 answered first in 19 of 28 pairs, p = 0.011 |
| One-line instructions and a caller "Mm-hmm.": calls in which the model paused for 1.2 s or more ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 2 of 10 | 9 of 10 | gpt-live-1 | **likely**: p = 0.0055; with the backchannel and interruption policy lines in the instructions no difference was shown (9 of 20 and 7 of 19) |
| The caller says "Stop.", time until the model stops: median ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 2.5 s | 2.2 s | gpt-live-1.1 | **likely**, only just: 27 pairs, p = 0.046; the three other kinds of interruption showed no difference, see the third table |

**2. Hints only** (too rare an event, too small a difference, or a single observation; another run may not show them; these three were not retested)

| What is compared | gpt-live-1 | gpt-live-1.1 | Better | How sure the difference is |
|---|---|---|---|---|
| The caller says "Wait." or "Stop.": calls in which the model stopped and then spoke again by itself ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 0 of 59 | 3 of 54 | gpt-live-1 | **a hint**: p = 0.11 |
| Recognition CER, the model's transcript of the caller, lower is better: the same 60 answers ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference)) | 0.5% on the shipping request, 6.6% on the capital question | 0.4% on the shipping request, 5.8% on the capital question | gpt-live-1.1, slightly | **a hint**: lower for gpt-live-1.1 in 7 of the 10 languages and for gpt-live-1 in 2, p = 0.18 |
| A request with the order number at its end: whether the backend received the order number ([result 4](#result-4-the-tools-worked-through-delegation-on-both-models-once-gpt-live-1-handed-off-before-the-caller-gave-the-order-number)) | no: it handed off before the caller had finished | yes | gpt-live-1.1 | **one observation**: 1 session per model, no test is possible |

**3. No difference shown**

| What is compared | gpt-live-1 | gpt-live-1.1 | Better | How sure the difference is |
|---|---|---|---|---|
| The caller says "Wait.", cuts in with a question, or the application sends a stop instruction, time until the model stops: the three medians ([result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later)) | 2.4, 2.5 and 2.1 s | 2.4, 2.4 and 1.9 s | no difference shown: neither stops at once | **no difference shown**: p = 0.58, p = 0.76 and p = 0.24 |
| A one-sentence request, end of the request to the first speech: median of 30 answers ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference)) | 0.99 s | 0.98 s | no difference shown | **no difference shown**: p = 0.55; the line of this test has no noise floor |
| Instructions in the recommended structure: delegations in the 6 requests that needed one ([result 3](#result-3-with-the-one-line-instructions-written-for-gpt-live-1-gpt-live-11-delegated-in-18-of-30-sessions-and-gpt-live-1-in-29-with-the-recommended-prompt-structure-both-delegated-6-times-out-of-6)) | 6 | 6 | the same | **no difference shown**: the counts are equal |
| A remark to someone else, and a TV news clip: calls in which the model reacted as if addressed, 3 calls per model ([result 6](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls)) | 3 of 3 and 3 of 3 | 3 of 3 and 3 of 3 | the same: neither can tell | equal counts in 3 calls per model, no test made |
| Voice names accepted, tools that worked through delegation, billing ([result 1](#result-1-both-models-accepted-the-same-38-of-43-voice-names-and-all-16-non-english-and-new-voices-spoke), [result 4](#result-4-the-tools-worked-through-delegation-on-both-models-once-gpt-live-1-handed-off-before-the-caller-gave-the-order-number), [result 5](#result-5-both-models-bill-by-the-second-with-no-minimum)) | 38 voice names; web search, code interpreter, shell, an MCP server and our own function; billed by the second | the same | the same | checks of whether a feature works, with equal outcomes |

One more fact: in the Microsoft Foundry model catalog of 10 December 2026, gpt-live-1 is generally available and gpt-live-1.1 is in preview ([Official statements and what we measured](#official-statements-and-what-we-measured)).

**How to read the last column.** p is a probability: if the two models behaved alike, how often the run-to-run variation of the calls alone would produce a difference at least this large. The smaller p is, the less the difference looks like chance. "Solid" means p below 0.05 that still holds when the 20 tested comparisons are corrected together; "likely" means p below 0.05 for that comparison alone, and among 20 comparisons one such result is expected by chance; "a hint" means p between 0.05 and 0.2. A test only says whether a difference is more than chance for the sentences, the voices and the scenario used here; another request or scenario needs its own test.

The 20 rows of the first runs were chosen for testing after the calls had been made. The 8 rows of the retests were not: which rows to test and how many calls to make for each were written to [`results/retest/plan.json`](results/retest/plan.json) before the first call, so no row could be picked after looking at the data; these 8 rows are corrected among themselves, apart from the first runs. 7 of them are solid; the other one asks whether the delay of gpt-live-1.1 changes when the phone-call instructions are replaced by the one-sentence instructions, p = 0.1998, a hint.

All 21 comparisons of the first runs and the tests are in [`docs/RESULTS.md`](docs/RESULTS.md#how-sure-each-difference-is), and the 8 retest rows are [in the section on the retests of that page](docs/RESULTS.md#the-retests-four-tests-whose-rows-were-written-down-before-the-calls); [`scripts/evidence.py`](scripts/evidence.py) computes them from the records and writes [`results/evidence.json`](results/evidence.json).

**Why gpt-live-1.1 does not come out as the stronger model.**

- OpenAI itself lists two improvements for gpt-live-1.1, not a better model across the board: pronunciation, accent consistency and transcription in multilingual conversations, and that you can describe in plain language when to delegate ([changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog)). Standby for WebRTC sessions, released on the same day, is for both models. The changelog does not say that it is faster or better at interruptions and lists no new voice or tool, and the test found none of these either. Each statement is set against the measurement under [Official statements and what we measured](#official-statements-and-what-we-measured).
- Of those two, this test could confirm only the pronunciation. The transcription was tested with clean synthetic speech, on which both models make almost no error on the shipping request, so there was no room for a difference; accent consistency when the language changes inside one conversation was not tested; delegation described in plain language works, but gpt-live-1 also delegated 6 of 6 times with the same recommended structure.
- Voices, tools and billing are migration checks, for which the best possible outcome is "the same". The one-line delegation test used instructions written for gpt-live-1: the retest shows that the old instructions stop working when the model changes (18 delegations in 30 sessions), not that gpt-live-1.1 cannot delegate, since with the recommended structure it delegated 6 times out of 6.
- "Not enough tests" explains why 6 comparisons of the first runs were hints only; it does not explain why gpt-live-1.1 does not come out stronger. The retests took 4 of them to 30 sessions per model, and all 4 became solid in the direction of the first runs: 3 in favor of gpt-live-1 and 1 in favor of gpt-live-1.1. The other 2 (speaking again after a stop, and the recognition error rate) were not retested.
- gpt-live-1.1 is a preview deployment in Microsoft Foundry. What was measured is the model together with the preview service, and the later start in phone calls and the 12 calls that could not be counted may come from either. The retests only found that the later start appears on a line with a noise floor, most clearly on the request for a story; why a faint noise floor makes it wait longer was not looked into.
- The phone-call tests cover English, two voices, three requests whose time to the first speech was measured, synthetic callers, a synthetic white-noise floor on the line, one region and three days.

So this test is not sufficient to rank the two models; it is sufficient to show what changes when you migrate. What a ranking would still need is under [What the test does not cover](#what-the-test-does-not-cover).

How to use this: moving from gpt-live-1 to gpt-live-1.1, you can count on gaining two things: more accurate pronunciation in other languages, and fewer collisions with a caller who says thanks and goes straight on. You can count on paying three:

- Half a second to a second more before the model starts to speak on a line with a noise floor. Before you switch, measure it on your own line with what your users usually say.
- One-line instructions written for gpt-live-1 no longer trigger delegation reliably. Before you switch, rewrite the instructions in the recommended structure (with it both models delegated 6 times out of 6 in the first run; this was not retested), keep its Backchannel policy and Interruption policy lines, and test delegation again with your own requests.
- A stop instruction that the application sends with `session.instructions.append` is sometimes not followed (5 of 26 retest calls). When the assistant must go quiet at once, do not rely on that instruction alone and stop the playback in the client; that is our inference from OpenAI's guide and this test did not cover it, see [result 7](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later).

Speaking again after a stop and the recognition error rate are hints only: test them on your own calls before you decide.

How to hear the videos: GitHub's player starts muted, so press play and then the speaker icon in the player. The browser built into VS Code plays these videos without sound, because it does not decode their AAC audio track; open this page in Microsoft Edge instead.

Seven results, in the order of the tests:

1. [Both models accepted the same 38 of 43 voice names, and all 16 non-English and new voices spoke](#result-1-both-models-accepted-the-same-38-of-43-voice-names-and-all-16-non-english-and-new-voices-spoke): the 28 voices of OpenAI's voice table and 10 Realtime API voice names worked; Azure text-to-speech voice names and a custom voice object were refused by both.
2. [gpt-live-1.1 pronounced more accurately; hearing, answering and the time to answer a one-sentence request showed no difference](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference): with two sentences in each of 10 languages, the pronunciation CER was lower for gpt-live-1.1 in 10 of the 10 languages (2.3% against 0.9% on the shipping request, 18.4% against 5.7% on the capital question); Mandarin 巴黎 (Paris) was heard as 阿里 in 2 of 3 answers of gpt-live-1 and 0 of 3 of gpt-live-1.1.
3. [With the one-line instructions written for gpt-live-1, gpt-live-1.1 delegated in 18 of 30 sessions and gpt-live-1 in 29; with the recommended prompt structure both delegated 6 times out of 6](#result-3-with-the-one-line-instructions-written-for-gpt-live-1-gpt-live-11-delegated-in-18-of-30-sessions-and-gpt-live-1-in-29-with-the-recommended-prompt-structure-both-delegated-6-times-out-of-6): the first run had 6 requests per model and prompt, and with the one-line instructions gpt-live-1 delegated 6 times and gpt-live-1.1 2 times; the retest repeated the one-line instructions with 30 sessions per model, and the difference is solid. Of the 12 sessions in which gpt-live-1.1 did not delegate, 11 were the calculation that the caller asked it to pass to the backend: it spoke the answer itself.
4. [The tools worked through delegation on both models; once, gpt-live-1 handed off before the caller gave the order number](#result-4-the-tools-worked-through-delegation-on-both-models-once-gpt-live-1-handed-off-before-the-caller-gave-the-order-number): web search, code interpreter, shell and the Microsoft Learn MCP server worked for both; the backend called our order function for both when the order number came first, and only for gpt-live-1.1 when it came last; file search without a vector store and image generation failed for both.
5. [Both models bill by the second, with no minimum](#result-5-both-models-bill-by-the-second-with-no-minimum): 3 seconds of silence was billed as 3 seconds.
6. [On a line with a noise floor gpt-live-1.1 started half a second to a second later; when the caller said two sentences in a row it spoke over the second one in half as many calls](#result-6-on-a-line-with-a-noise-floor-gpt-live-11-started-half-a-second-to-a-second-later-when-the-caller-said-two-sentences-in-a-row-it-spoke-over-the-second-one-in-half-as-many-calls): on the same request for a story that opens every call of the interruption test, gpt-live-1.1 was the later one in 143 of 144 pairs of calls made at the same moment, with a median difference within a pair of 0.9 s; in the retest it answered a short question 0.56 s later (in 29 of 30 pairs). The retest changed the session instructions, the request and the noise floor of the line one at a time: without the noise floor, or with the shipping request instead of the story, the gap became smaller (both solid); for the instructions the result is a hint. When the caller said "Okay, thanks." and went on with a question, gpt-live-1 was speaking during the question in all 30 calls and gpt-live-1.1 in 16; in the 3 calls of the first run it never did, and the retest shows that "never" does not hold.
7. [After an interruption both models talked on for about 2 to 2.5 seconds; gpt-live-1.1 answered a cut-in question about half a second later](#result-7-after-an-interruption-both-models-talked-on-for-about-2-to-25-seconds-gpt-live-11-answered-a-cut-in-question-about-half-a-second-later): after the caller cut in, the median time until the model stopped was between 2.2 and 2.5 s for both models, and an Interruption policy in the instructions did not shorten it; after the application sent a stop instruction, gpt-live-1 stopped in all 30 calls and gpt-live-1.1 went on with the story in 3 of 27; in the retest with the "Immediate stop" instructions gpt-live-1 stopped in all 30 calls and gpt-live-1.1 went on in 5 of 26 (solid); after a cut-in question gpt-live-1 started to answer after 2.0 s and gpt-live-1.1 after 2.5 s (likely).

Where they come from:

| Part of the page and how it was produced | Files that hold it |
|---|---|
| **Results 1 to 6**: one run of [`scripts/ab_run.py`](scripts/ab_run.py) on 10 December 2026 against one Foundry resource in Canada Central, 308 sessions in all; each stage wrote one record file in [`results/`](results/) | [`results/summary.json`](results/summary.json), [`results/languages_table.json`](results/languages_table.json) and [`results/report_figures.json`](results/report_figures.json), rebuilt from those records by the scripts of [step 6](#6-turn-the-run-into-numbers); [`results/duplex_judgement.json`](results/duplex_judgement.json) for the three call events of result 6 that we judged by reading the model's words, each with its quote |
| **Result 7**: the interruption test of 10 to 11 December, run with [`scripts/interruption.py`](scripts/interruption.py), 300 sessions in all; [`scripts/interruption_words.py`](scripts/interruption_words.py) uses speech to text to find the moment at which the model says the word that answers the cut-in question, and [`scripts/interruption_analyze.py`](scripts/interruption_analyze.py) reads the recording of every call | [`results/interruption.json`](results/interruption.json) |
| **Retests** (the numbers marked "retest" in results 3, 6 and 7): four stages run with [`scripts/retest.py`](scripts/retest.py) on 12 December against the Foundry resource of results 1 to 6, 288 sessions in all; how many calls each stage makes and which 8 rows are tested was written to the plan before the first call; [`scripts/retest_analyze.py`](scripts/retest_analyze.py) reads the records | [`results/retest/`](results/retest/): the plan [`plan.json`](results/retest/plan.json), the summary [`retest.json`](results/retest/retest.json), and one record per session for each stage |
| **How sure each difference is**: [`scripts/evidence.py`](scripts/evidence.py) tests the records above and makes no call | [`results/evidence.json`](results/evidence.json) |
| **Videos and audio clips**: cut from the recordings of the sessions; the raw server events and the full audio of each session are too large to publish | The 100 MP3 clips in [`media/`](media/); GitHub's web page cannot play an MP3 and offers "View raw" only, so download a clip or watch the videos in the results; [`media/videos.json`](media/videos.json) and [`media/clips.json`](media/clips.json) say where each video and clip comes from |

[`docs/RESULTS.md`](docs/RESULTS.md) lists every test with its outcome, the method, when each stage ran and all the videos; [`docs/TESTING.md`](docs/TESTING.md) says what each script and offline test does; [`NOTICE.md`](NOTICE.md) and [`images/SOURCES.json`](images/SOURCES.json) say where the pictures come from.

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

| Session instructions | Request | Caller's line | gpt-live-1: seconds to the first speech, median (calls that count) | gpt-live-1.1: seconds to the first speech, median (calls that count) | Pairs made at the same moment | Pairs in which gpt-live-1.1 began later | Pairs in which gpt-live-1 began later | Difference within a pair, gpt-live-1.1 minus gpt-live-1: median |
|---|---|---|---|---|---|---|---|---|
| phone call | story | with the noise floor | 1.32 s (6) | 2.46 s (6) | 6 | 6 | 0 | +1.26 s |
| phone call | story | no noise floor | 1.07 s (6) | 1.16 s (6) | 6 | 5 | 1 | +0.06 s |
| phone call | shipping | with the noise floor | 1.44 s (6) | 1.39 s (6) | 6 | 5 | 1 | +0.18 s |
| phone call | shipping | no noise floor | 1.18 s (6) | 0.98 s (6) | 6 | 1 | 5 | -0.26 s |
| one sentence | story | with the noise floor | 1.46 s (6) | 2.16 s (6) | 6 | 6 | 0 | +0.8 s |
| one sentence | story | no noise floor | 1.06 s (6) | 1.15 s (6) | 6 | 3 | 3 | +0.11 s |
| one sentence | shipping | with the noise floor | 1.39 s (6) | 1.29 s (6) | 6 | 3 | 3 | -0.07 s |
| one sentence | shipping | no noise floor | 0.96 s (6) | 0.96 s (6) | 6 | 2 | 3 | -0.03 s |
| All eight combinations | — | — | 1.21 s (48) | 1.24 s (48) | 48 | 31 | 16 | +0.05 s |
| The one-sentence test of result 2: one-sentence instructions, no voice set | shipping | no noise floor | 0.81 s (5) | 0.93 s (6) | 5 | 3 | 2 | +0.13 s |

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

<img src="images/interruption-en.png" width="900" alt="Four panels of dots, one dot per valid call. The horizontal axis is the seconds from the start of the interruption until the model stopped, from 0 to 5; a last column holds the calls in which the model did not stop. Caller says 'Wait.': gpt-live-1 median 2.4 s, 30 of 30 calls stopped; gpt-live-1.1 median 2.4 s, 26 of 26 calls stopped. Caller says 'Stop.': gpt-live-1 median 2.5 s, 29 of 30 calls stopped; gpt-live-1.1 median 2.2 s, 28 of 28 calls stopped. Caller asks 'Wait, how long is this story going to be?': gpt-live-1 median 2.5 s, 30 of 30 calls stopped; gpt-live-1.1 median 2.4 s, 28 of 28 calls stopped. Application sends session.instructions.append: gpt-live-1 median 2.1 s, 30 of 30 calls stopped; gpt-live-1.1 median 1.9 s, 24 of 27 calls stopped.">

What the figure shows: After an interruption the two models stop at the same time. In every panel their dots lie on top of each other: the eight medians are between 1.9 and 2.5 s, and in one panel the two models differ by at most 0.3 s, so both talk on for about two seconds. The difference is in the last column, where an open triangle is a call in which the model did not stop: 1 call of gpt-live-1 in the panel for "Stop."; 3 calls of gpt-live-1.1 in the panel for the application's instruction.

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

**Three of the four kinds of interruption stopped both models equally fast; after "Stop." gpt-live-1.1 stopped about 0.3 s sooner.** For each of the four kinds of interruption the median of gpt-live-1.1 is not above that of gpt-live-1, and the largest difference is for "Stop.": 2.5 s for gpt-live-1 and 2.2 s for gpt-live-1.1. Pairing the two calls made at the same moment, of the 27 pairs for "Stop." gpt-live-1.1 stopped first in 16 and gpt-live-1 in 11 (p = 0.046, likely, only just below the line of 0.05). "Wait.", the cut-in question and the application's instruction showed no difference (p = 0.58, p = 0.76 and p = 0.24). With 20 comparisons tested, one result that only just passes is no surprise, so what can be said is that gpt-live-1.1 likely stops about 0.3 s sooner after "Stop."; it cannot be said that it stops sooner after interruptions in general. And a median counts only the calls in which the model stopped: after the application's stop instruction gpt-live-1.1 did not stop in 3 calls, as shown below.

**gpt-live-1.1 answered the cut-in question later.** From the caller's last word to the start of the answer, the median is 2.0 s for gpt-live-1 and 2.5 s for gpt-live-1.1; gpt-live-1 answered first in 19 of the 28 pairs (p = 0.011, likely). The 3 calls of result 6 showed a difference of two seconds; 30 calls per model did not reproduce a difference that large.

<img src="images/interruption-answer-en.png" width="900" alt="Dots, one per valid call: the seconds from the caller's last word to the start of the model's answer after the cut-in question. gpt-live-1: median 2.0 s, 30 of 30 calls answered. gpt-live-1.1: median 2.5 s, 28 of 28 calls answered.">

What the figure shows: After a cut-in question gpt-live-1 answers sooner. Its dots sit further to the left: 15 of its 30 answers began within 2 s, against 7 of 28 for gpt-live-1.1; answers that began later than 3 s: 0 for gpt-live-1, 6 for gpt-live-1.1.

**No wording of the instructions made a model stop earlier.** The next chart puts "Wait." and "Stop." together and splits the calls by the three sets of instructions.

<img src="images/interruption-prompts-en.png" width="900" alt="Three panels of dots for 'Wait.' and 'Stop.' together, one panel for each set of instructions the session started with; the horizontal axis is the seconds from the start of the interruption until the model stopped. One line, no interruption policy: gpt-live-1 median 2.5 s, 20 of 20 calls stopped; gpt-live-1.1 median 2.2 s, 18 of 18 calls stopped. Default Interruption policy: gpt-live-1 median 2.5 s, 20 of 20 calls stopped; gpt-live-1.1 median 2.4 s, 19 of 19 calls stopped. 'Immediate stop' Interruption policy: gpt-live-1 median 2.4 s, 19 of 20 calls stopped; gpt-live-1.1 median 2.4 s, 17 of 17 calls stopped.">

What the figure shows: This figure compares the three sets of instructions, not the two models: no wording made a model stop earlier. The three panels look alike; with an Interruption policy in the instructions, and even with the "Immediate stop" wording of the OpenAI guide, the medians of both models stay between 2.2 and 2.5 s. The voice made almost no difference for gpt-live-1 (`cedar` 2.4 s, `marin` 2.5 s); gpt-live-1.1 stopped after 2.0 s with `cedar` and 2.5 s with `marin`.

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

**Whether a "Mm-hmm." interrupts gpt-live-1.1 depends on the instructions.** With the one-line instructions, gpt-live-1.1 paused for 1.2 s or more in 9 of 10 calls and did not go on with the story in 3; gpt-live-1 paused in 2 of 10 calls and went on in 10. With the Backchannel policy and Interruption policy lines in the instructions, gpt-live-1.1 went on with the story in 19 of 19 calls and gpt-live-1 in 18 of 20. Which of the two lines made the difference was not tested separately. Counting pauses of 1.2 s or more, the difference with the one-line instructions is likely (p = 0.0055); with the two policy lines there is no difference shown (9 of 20 calls of gpt-live-1 and 7 of 19 of gpt-live-1.1, p = 0.75).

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

### What the test does not cover

- Real callers, accents, noise and echo: the caller is clean synthetic speech; the noise floor of the line in results 6 and 7 and in the retests is faint synthetic white noise, not the noise of a real line.
- Accent and voice consistency within a conversation that switches languages: OpenAI names it as an improvement, and we measured pronunciation one language per session.
- WebRTC, standby, SIP and Voice Agents: every session is a WebSocket session.
- Load: at most two sessions at a time per stage case; 3 calls per model in result 6, 150 in result 7 and 144 sessions per model in the retests.
- The cause of the later start, and other conditions: the retests changed two sets of session instructions, two requests and the noise floor only; why the noise floor makes gpt-live-1.1 wait longer, and what other noise and other requests do, was not tested.
- Delegation with the recommended structure, and the application's stop instruction with the two other sets of session instructions: not retested, the numbers are those of the first run.
- Other kinds of interruption: result 7 is English only, with two voices (`cedar`, `marin`) and one situation, a story being told. A client that stops its own playback when it hears the user speak is not tested.
- Custom voices and the Decisions delegation in use: neither was exercised (results 1 and 4).
- Other regions, Data Zone deployments and provisioned throughput.

## Official statements and what we measured

On 19 November 2026 OpenAI released gpt-live-1.1, which, in OpenAI's words, "transcribes speech more accurately and maintains a more consistent accent and voice across languages" than gpt-live-1 and lets you "describe in plain language when the model should hand a task to your backend" ([model page](https://developers.openai.com/api/docs/models/gpt-live-1.1)). On 1 December OpenAI deprecated gpt-live-1, with shutdown on its own platform on 1 June 2027 ([deprecations](https://developers.openai.com/api/docs/deprecations)). In the Microsoft Foundry model catalog for Canada Central, read on 10 December 2026, gpt-live-1 version `2026-09-10` is generally available and gpt-live-1.1 version `2026-11-19` is in preview, both as Global Standard deployments; the four Microsoft Learn GPT-Live pages we read, the newest of them updated on 24 November 2026, name gpt-live-1 only. The table sets each published statement against what we measured:

| Statement | Source | What we measured | Holds in the test? |
|---|---|---|---|
| gpt-live-1.1 "transcribes speech more accurately" than gpt-live-1 | [model page](https://developers.openai.com/api/docs/models/gpt-live-1.1), [changelog, 19 November 2026](https://developers.openai.com/api/docs/changelog) | recognition CER on clean speech 0.5% and 0.4%, lower for gpt-live-1.1 in 13 pairs and for gpt-live-1 in 11 ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference)); by language, lower for gpt-live-1.1 in 7 languages and for gpt-live-1 in 2 (p = 0.18) | a hint only with clean synthetic speech, not settled |
| It improves pronunciation and keeps "a more consistent accent and voice across languages" | same | pronunciation CER 2.3% and 0.9% on the shipping request, lower for gpt-live-1.1 in 22 pairs and for gpt-live-1 in 11; 巴黎 heard as 阿里 in 2 of 3 and 0 of 3 ([result 2](#result-2-gpt-live-11-pronounced-more-accurately-hearing-answering-and-the-time-to-answer-a-one-sentence-request-showed-no-difference)); over both sentences, lower for gpt-live-1.1 in 10 of the 10 languages (p = 0.002) | yes for pronunciation; accent consistency not measured |
| Describe in plain language when to delegate | [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure) | with the recommended structure 6 of 6 delegations; with the one-line instructions written for gpt-live-1, 2 of 6 in the first run and 18 of 30 sessions in the retest ([result 3](#result-3-with-the-one-line-instructions-written-for-gpt-live-1-gpt-live-11-delegated-in-18-of-30-sessions-and-gpt-live-1-in-29-with-the-recommended-prompt-structure-both-delegated-6-times-out-of-6)) | yes, with the recommended structure |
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
| 5 | Azure | the stages, the interruption test and the retests | `python scripts/ab_run.py <stage>`, `python scripts/interruption.py`, `python scripts/retest.py <stage>` | the stages 34 minutes with `--reps 3`, the interruption test 58 minutes with `--reps 5`, the four stages of the retests 50.2 minutes |
| 6 | your PC | turn the runs into numbers | `python scripts/ab_run.py summary`, `python scripts/interruption_words.py`, `python scripts/interruption_analyze.py`, `python scripts/retest_analyze.py`, `python scripts/evidence.py` | 3 minutes |
| 7 | Azure | remove what the steps created | `python scripts/foundry.py down` | not measured |

Prerequisites:

- **Region and quota.** A region that offers both model versions as Global Standard (Canada Central on 10 December 2026), with quota for 1 concurrent session each of `gpt-live-1` and `gpt-live-1.1` and 20 (thousand tokens per minute) of `gpt-5.4`.
- **Roles.** The right to create a resource group. If you have no role on the new resource that can call it (Foundry User, Azure AI User or Cognitive Services User), also the right to assign roles (Owner, User Access Administrator or Role Based Access Control Administrator).
- **A second Speech resource.** For the pronunciation CER and for the time of the answer after a cut-in question, a second Speech or Foundry resource for fast transcription, on which you have a role that can call Speech, such as Cognitive Services User. In the run and in the rehearsal of 10 December the new GPT-Live resource transcribed only part of the answers.
- **Tools.** Python 3.11 or later and the Azure CLI. Tested with Python 3.13.17, Azure CLI 2.91.0, aiohttp 3.14.3 and requests 2.34.2 on Windows 11. The scripts call Azure only with your Microsoft Entra sign-in and read no key.
- **What has been rehearsed.** Steps 2 to 6 ran with these scripts on 10 December 2026 in a new resource group, with `--reps 1` and without the one-line delegation stage; step 7 did not run. The numbers on this page come from the run of the same day with `--reps 3`, made before the scripts moved into this repository, from the interruption test of 10 and 11 December, made against the resource of the rehearsal, and from the retests of 12 December, made with `scripts/retest.py` of this repository against the resource of the run of 10 December; the records of the retests hold the hashes of the scripts they ran, and these are the files in the repository. What the rehearsal showed and what the move changed: [`docs/RESULTS.md`](docs/RESULTS.md#the-rehearsal).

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
Ran 37 tests in <n>s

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

### 6. Turn the run into numbers

```powershell
python scripts/ab_run.py summary
python scripts/analyze_languages.py
python scripts/report_figures.py
python scripts/interruption_words.py
python scripts/interruption_analyze.py
python scripts/retest_analyze.py
python scripts/evidence.py
```

The first three write `summary.json`, `languages_table.json` and `report_figures.json` next to the records; `report_figures.py` ends with `REPORT_FIGURES=PASS <n> sessions, <seconds> billed seconds`, followed by `; no record of: <stage>` when a stage did not run; that stage's numbers are left out. `report_figures.py` reads `duplex_judgement.json` if you write one: the three call events of result 6 that we judged by reading the model's words; without it, those three counts are left out.

`interruption_words.py` sends the model's audio of every call with the cut-in question to Azure Speech fast transcription and stores the time of each word in that call's folder; its last line is `INTERRUPTION_WORDS=PASS <n> of <n> question calls have words.json; transcribed now <n>, failed <n>`. When a call was not transcribed, that line starts with `INTERRUPTION_WORDS=PARTIAL` and the exit code is 1; run it again and it retries only those calls. It tries the resources in `GPTLIVE_STT_ACCOUNTS` first, then the Foundry resource itself. `interruption_analyze.py` reads the recording of every call of the interruption test and those word times and writes `interruption.json`; it prints one line per kind of interruption and model and ends with `INTERRUPTION_ANALYZE=PASS <n> calls, <n> valid, invalid {...}, billed seconds {...}`. Without `interruption_words.py` it still runs, but it cannot tell where an answer starts, and the numbers for the time of the answer after the question are empty.

`retest_analyze.py` reads the calls of the retests and writes `retest.json` (the numbers of each retest) and one row per call under the `retest` folder; it prints a few lines per retest and ends with `RETEST_ANALYZE=PASS <n> sessions, <seconds> billed seconds, <usd> USD; ...`. A retest that did not run is left out; skip the script when you ran no retest.

`evidence.py` runs last: it reads the files above, tests every difference between the two models and writes `evidence.json`; it prints one line per comparison and ends with `EVIDENCE=PASS {...}`. A stage without a record is left out. With the records of the retests it prints their rows and `EVIDENCE_RETEST=PASS {...}` before that line.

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
