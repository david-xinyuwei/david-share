# Scripts and offline tests

[Back to the README](../README.md) · [中文](TESTING_CN.md)

## The scripts

| Script | What it does | Calls Azure |
|---|---|---|
| [`scripts/foundry.py`](../scripts/foundry.py) | `preflight` reads your sign-in, the model versions and your quota in the region; `up` creates the resource group, the Foundry resource (key sign-in off) and the deployments `gpt-live-1`, `gpt-live-1.1` and `gpt-5.4`, and gives you the Foundry User role if you have no role that can call the resource; `check` reads them back; `down` deletes the resource group and purges the resource | yes, through the Azure CLI |
| [`scripts/ab_run.py`](../scripts/ab_run.py) | runs one stage (`canary`, `voices`, `languages`, `stt`, `delegation`, `delegation_template`, `tools`, `billing`, `duplex`) and writes `<stage>.json`, the server events and the audio of every session to `$GPTLIVE_OUT`; `summary` rebuilds `summary.json` from the stage records without signing in | yes, except `summary` |
| [`scripts/gptlive.py`](../scripts/gptlive.py) | the GPT-Live client: a Microsoft Entra token from the Azure CLI, Azure text to speech for the caller's clips, and one WebSocket session that streams real-time audio and records every server event; also the test sentences, voice names and tool cases | yes |
| [`scripts/duplex.py`](../scripts/duplex.py) | the scripted call: the caller's microphone, the playback of the model's audio on the client clock, and the saved timeline | yes |
| [`scripts/duplex_analyze.py`](../scripts/duplex_analyze.py) | turns one call's timeline and audio into the metrics of result 6 | no |
| [`scripts/analyze_languages.py`](../scripts/analyze_languages.py) | the per-language table of result 2 and the paired comparison, `languages_table.json` | no |
| [`scripts/report_figures.py`](../scripts/report_figures.py) | every number the README quotes, `report_figures.json`, from the records, `summary.json` and `languages_table.json`; a stage without a record is left out and named under `stages_missing` | no |
| [`scripts/interruption.py`](../scripts/interruption.py) | the interruption test of result 7: for each voice and each set of instructions, pairs of calls (one per model, at the same moment) in which the caller asks for a story and one thing cuts in; writes the events and both sides' audio of every call to `$GPTLIVE_OUT/interruption/` | yes |
| [`scripts/interruption_words.py`](../scripts/interruption_words.py) | sends the model's audio of each call with the cut-in question to Azure Speech fast transcription and stores the time of every word in that call's folder | yes |
| [`scripts/interruption_analyze.py`](../scripts/interruption_analyze.py) | reads the recording and the events of every interruption call, applies the rules of result 7 and writes `interruption.json` | no |
| [`scripts/retest.py`](../scripts/retest.py) | the four retests of 12 December: `plan` writes `retest/plan.json` before the first call (the number of calls of each retest, the rows that will be tested, the rule for which calls count, and the SHA-256 of the scripts), and no stage starts without it; `delegation`, `app_stop`, `second_sentence` and `first_speech` each run one retest and write its calls to `$GPTLIVE_OUT/retest/`; `--canary` runs one round that is not counted | yes, except `plan` |
| [`scripts/retest_analyze.py`](../scripts/retest_analyze.py) | reads the calls of the retests and writes, under `retest/`, `retest.json` (the numbers of each retest), `second_sentence.json` and `first_speech.json` (one row per call) and `interruption.json` (the calls with the stop instruction from the application, read with the rules of `interruption_analyze.py`) | no |
| [`scripts/evidence.py`](../scripts/evidence.py) | reads `report_figures.json`, `languages.json` and `interruption.json`, tests every difference between the two models (Fisher's exact test, sign test, Wilcoxon signed-rank test, Mann-Whitney U test), sets its level from p and Holm's correction and writes `evidence.json`; a stage without a record is left out. When `retest/retest.json` is there, it tests the rows of the plan the same way, corrects them among themselves and writes them under `retest` | no |

Every script reads its settings from environment variables (README, step 2), writes into `$GPTLIVE_OUT` and leaves an existing stage record in place: to run a stage again, use a new output folder. `interruption.py` and the stages of `retest.py` can be started again in the same folder: they skip the pairs of calls they have finished.

## The offline tests

[`tests/test_offline.py`](../tests/test_offline.py) runs with the Python standard library and the two packages of `requirements.txt`, with no sign-in and no network:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

| Test | What it checks |
|---|---|
| `RebuildFromRecords.test_scripts_exit_zero` | `ab_run.py summary`, `analyze_languages.py`, `report_figures.py` and `evidence.py` run on a copy of the published records and exit with code 0 |
| `RebuildFromRecords.test_summary` | the rebuilt `summary.json` equals the published one, apart from the run folder and the resource name |
| `RebuildFromRecords.test_language_table` | the rebuilt `languages_table.json` equals the published one |
| `RebuildFromRecords.test_report_figures` | the rebuilt `report_figures.json`, the source of the README's numbers, equals the published one |
| `RebuildFromRecords.test_evidence` | the rebuilt `evidence.json`, how sure each difference is, equals the published one, and its counts of comparisons and of tested comparisons match its rows, for the first runs and for the retests |
| `Evidence.test_audio_clips_match_their_hashes` | every clip of `media/clips.json` exists with its size and SHA-256, and no other MP3 is in `media/` |
| `Evidence.test_judgement_quotes_are_in_the_records` | every quote of `duplex_judgement.json` is in the field of `duplex.json` it names, for each of the 6 calls |
| `Evidence.test_billed_seconds_add_up` | the billed seconds per stage add up to the totals, and the cost equals seconds ÷ 60 × the rate |
| `Evidence.test_rehearsal_ran_these_scripts` | every script that `results/rehearsal.json` recorded at the end of the rehearsal has the same SHA-256 in `scripts/`, the only scripts written after it are the three of the interruption test, `evidence.py` and the two of the retests, and the last run of every rehearsal step exited with code 0 |
| `Interruption.test_tables_follow_from_the_calls` | every table of `results/interruption.json` (by interruption, by instructions, by voice, by combination, with and without the calls left out), and the summary of the time to start speaking after the request that opens every call, is what `interruption_analyze.py` computes from the calls listed in the same file |
| `Interruption.test_run_used_these_scripts` | the scripts that made the calls and the script that analysed them have the SHA-256 recorded in `results/interruption.json` |
| `Interruption.test_instructions_are_the_ones_of_the_script` | the three sets of instructions, the application's instruction and the voices in the record are the constants of `interruption.py` |
| `Interruption.test_other_calls_add_up` | in `results/interruption_other_calls.json`, the calls that are in none of the numbers, their parts add up to the totals and the cost equals seconds ÷ 60 × the rate of the run |
| `Interruption.test_stop_rule` | the stop rule of result 7: an "Okay." after stopping still counts as stopped, a pause followed by more of the story does not, and a stop later than 5 s is not seen |
| `Retest.test_plan_came_first_and_its_rows_are_the_tested_ones` | `results/retest/plan.json` is the plan held in `retest.py`, it was written before the first call of the retests, the retest rows of `evidence.json` are the rows of the plan with the tests it names, and every retest made the number of sessions per model that the plan fixed |
| `Retest.test_run_used_these_scripts` | the scripts that made the calls of the retests have the SHA-256 written in the plan and in the records of the runs |
| `Retest.test_numbers_follow_from_the_calls` | the numbers of `results/retest/retest.json` are what `retest_analyze.py` and `interruption_analyze.py` compute from the rows of the calls in `second_sentence.json`, `first_speech.json`, `delegation.json` and `interruption.json` |
| `Retest.test_what_was_sent_is_what_the_scripts_hold` | the instructions, requests and voices in the records of the retests are the constants of the scripts, the eight combinations of the first-speech retest are all there, and every delegation session used the one-line instructions as written |
| `Retest.test_quotes_on_the_pages_are_in_the_records` | the words of the model that the pages quote from the retests are in the records of the delegation sessions and of the short calls |
| `Retest.test_billed_seconds_add_up` | the sessions and billed seconds of the four retests add up to the totals, and the cost equals seconds ÷ 60 × the rate, also for the trial calls that are not counted |
| `Rules.test_character_error_rate` | the CER ignores case, spaces and punctuation and counts Chinese characters one by one: 巴里 for 巴黎 is 0.5 |
| `Rules.test_voiced_windows` | silence has no speech window and a 1 kHz tone at amplitude 1000 is speech in every window |
| `Rules.test_backend_answer_check` | the 391 check accepts "391" and "three hundred ninety-one" and rejects "three hundred and nineteen" |
| `Rules.test_tool_outcome` | a refused session, a completed tool item, a missing tool call and an undelegated Decisions question get the outcome the README uses |
| `Rules.test_closed_usage` | the billed seconds of a call come from `session.closed`, not from `session.usage.updated` |
| `Rules.test_stage_refuses_to_overwrite` | a stage stops when its record already exists |
| `EvidenceRules.test_fisher` | Fisher's exact test gives the values worked out by hand: 34/70 for the tea-tasting table, 920/167960 for 2 of 10 calls against 9 of 10 |
| `EvidenceRules.test_sign` | the sign test: 2/1024 for 10 against 0, 74/256 for 6 against 2 |
| `EvidenceRules.test_wilcoxon` | the Wilcoxon signed-rank test: 2/32 for five pairs in one direction, 4/32 when the smallest difference goes the other way; equal sizes share a rank, differences of 0 are left out, and many pairs use the normal approximation |
| `EvidenceRules.test_mann_whitney` | the Mann-Whitney U test: 2/20 for 3 calls against 3 with no overlap, 1 for two equal groups; too many splits use the normal approximation |
| `EvidenceRules.test_levels` | the levels: solid when the comparison still holds after Holm's correction, likely when only its own p is below 0.05, a hint below 0.2, no test with one session per model; a p below 0.001 is written as 0.001 with a flag, and a p that two digits would write as 0.05 or 0.2 gets more digits |
| `Guards.test_evidence_needs_the_figures_and_skips_a_missing_record` | `evidence.py` stops with a message without `report_figures.json`; without `interruption.json` it runs, names the missing record and writes no row of result 7; without the `retest/` folder it writes no retest rows |
| `Guards.test_scripts_stop_without_their_variables` | `ab_run.py` and `foundry.py` stop with the README's message when their variables are missing |
| `Guards.test_interruption_scripts_stop_with_a_message` | `interruption.py` stops without `GPTLIVE_ACCOUNT`, and the two other interruption scripts stop when there are no calls, each with the README's message |
| `Guards.test_retest_needs_its_plan_before_a_stage` | no stage of `retest.py` starts without `retest/plan.json`; `plan` writes the plan held in the script once and refuses to write it again; with the plan in place a stage stops without `GPTLIVE_ACCOUNT`; `retest_analyze.py` stops with a message when there is no plan or no call |
| `Guards.test_figures_skip_a_stage_that_did_not_run` | `report_figures.py` runs without `delegation.json`, names the missing stage and leaves it out of the billed seconds |
| `Guards.test_no_local_paths_or_secrets` | no text file holds a local user path, a subscription resource ID, a storage key or an API key |

## What the tests do not cover

They test the scripts' rules and the published records, not GPT-Live: whether the models behave as in the records is checked only by running the stages again. They do not create Azure resources, do not judge audio by ear and do not check the clips' content against the sessions they come from, which are not published. For the interruption test, the measurements of each call in `results/interruption.json` come from recordings that are not published; the tests check that the tables follow from those measurements, not the measurements themselves. The same holds for the retests and the files under `results/retest/`. The rehearsal of the steps on 10 December 2026 is recorded in [`docs/RESULTS.md`](RESULTS.md#the-rehearsal).
