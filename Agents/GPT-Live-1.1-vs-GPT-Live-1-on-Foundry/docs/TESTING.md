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

Every script reads its settings from environment variables (README, step 2), writes into `$GPTLIVE_OUT` and leaves an existing stage record in place: to run a stage again, use a new output folder.

## The offline tests

[`tests/test_offline.py`](../tests/test_offline.py) runs with the Python standard library and the two packages of `requirements.txt`, with no sign-in and no network:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

| Test | What it checks |
|---|---|
| `RebuildFromRecords.test_scripts_exit_zero` | `ab_run.py summary`, `analyze_languages.py` and `report_figures.py` run on a copy of the published records and exit with code 0 |
| `RebuildFromRecords.test_summary` | the rebuilt `summary.json` equals the published one, apart from the run folder and the resource name |
| `RebuildFromRecords.test_language_table` | the rebuilt `languages_table.json` equals the published one |
| `RebuildFromRecords.test_report_figures` | the rebuilt `report_figures.json`, the source of the README's numbers, equals the published one |
| `Evidence.test_audio_clips_match_their_hashes` | every clip of `media/clips.json` exists with its size and SHA-256, and no other MP3 is in `media/` |
| `Evidence.test_judgement_quotes_are_in_the_records` | every quote of `duplex_judgement.json` is in the field of `duplex.json` it names, for each of the 6 calls |
| `Evidence.test_billed_seconds_add_up` | the billed seconds per stage add up to the totals, and the cost equals seconds ÷ 60 × the rate |
| `Evidence.test_rehearsal_ran_these_scripts` | every script in `scripts/` has the SHA-256 that `results/rehearsal.json` recorded at the end of the rehearsal, and the last run of every rehearsal step exited with code 0 |
| `Rules.test_character_error_rate` | the CER ignores case, spaces and punctuation and counts Chinese characters one by one: 巴里 for 巴黎 is 0.5 |
| `Rules.test_voiced_windows` | silence has no speech window and a 1 kHz tone at amplitude 1000 is speech in every window |
| `Rules.test_backend_answer_check` | the 391 check accepts "391" and "three hundred ninety-one" and rejects "three hundred and nineteen" |
| `Rules.test_tool_outcome` | a refused session, a completed tool item, a missing tool call and an undelegated Decisions question get the outcome the README uses |
| `Rules.test_closed_usage` | the billed seconds of a call come from `session.closed`, not from `session.usage.updated` |
| `Rules.test_stage_refuses_to_overwrite` | a stage stops when its record already exists |
| `Guards.test_scripts_stop_without_their_variables` | `ab_run.py` and `foundry.py` stop with the README's message when their variables are missing |
| `Guards.test_figures_skip_a_stage_that_did_not_run` | `report_figures.py` runs without `delegation.json`, names the missing stage and leaves it out of the billed seconds |
| `Guards.test_no_local_paths_or_secrets` | no text file holds a local user path, a subscription resource ID, a storage key or an API key |

## What the tests do not cover

They test the scripts' rules and the published records, not GPT-Live: whether the models behave as in the records is checked only by running the stages again. They do not create Azure resources, do not judge audio by ear and do not check the clips' content against the sessions they come from, which are not published. The rehearsal of the steps on 10 December 2026 is recorded in [`docs/RESULTS.md`](RESULTS.md#the-rehearsal).
