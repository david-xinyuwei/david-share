# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page says what each check of the repository proves, how answers are scored, how the numbers in the README were measured, and what has not been tested. It also holds the commands that repeat results 5 to 8.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python only | the scripts' own decisions: which training jobs have a deployable adapter, which models named with `--adapter-model` are deployed, how adapter deployments are named, how a session's saved checkpoint and metrics are read, how answers are scored, when a receipt is PASS, what a deployment template sets, how the figures of a template comparison are computed, when the comparison stops before it creates anything and what its `stop` command deletes; for the speed-lever scripts of result 6, their own offline checks, that they stop before any call without an account, and that the README's figures equal those recomputed from their published summaries; for the scripts of result 7, their training settings, the merge check and the README's figures from their results; for the download check of result 8, which models it checks, the three forms of an address, how a refusal is recorded, that a returned credential is not kept, and that its published result holds no account values and gives the README's figures | that Azure accepts the requests |
| Local preparation for Programmed Training | `<cookbook python> training/programmed_training_sft.py --resource-group <name> --prepare` | the cookbook's Python environment; no Azure sign-in, about 3 minutes | both sample files have their pinned SHA-256; every row renders within 2,048 tokens and has answer tokens to train on; the plan for the session: 28 batches of 16 rows per epoch, 56 optimizer steps; the list price | that a session starts in your subscription; anything about the trained adapter |
| Deployment check | `python infra/verify.py --resource-group <name>` | a deployment (the GPUs are billed while it exists) | through the public endpoint: the target and the adapter deployments are `Succeeded`, the base model answers, each adapter answers and is served by a different model than the base, an unknown name is rejected | that an adapter improves anything |
| Full comparison | `python infra/verify.py --resource-group <name> --full` | the same deployment; 100 comparison calls and 6 streamed calls on top of the deployment check, about 5 minutes | on the 50 validation rows the adapter gives different answers than the base model; answer lengths; streaming speed | accuracy, see [How answers are scored](#how-answers-are-scored) |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 61 tests call no service. They feed the scripts the shapes of real service responses (job objects, project models, deployment-template records, request records) and check the decisions.

| Test class | Tests | What it asserts |
|---|---|---|
| `DeployableAdapters` | 7 | a succeeded job without a registered adapter is not deployable; an adapter is found through its job; a job that points to a model missing from the project is skipped; running and failed jobs are skipped; the newest job wins for one name; an adapter of another base model is excluded; at most 8 adapters per target |
| `AdapterNames` | 3 | the portal's display name is preferred over the job suffix; characters outside letters, digits, `.`, `_` and `-` are replaced; the name falls back to the job ID and stays within 64 characters |
| `NamedAdapters` | 7 | a project model named with `--adapter-model` is deployed under its label and needs no training job; without a label the model's name is used; an unknown name and a model that is not a LoRA model stop the script; so does a model of another base model; named adapters come before the adapters of jobs; a model that is named is listed once; two adapters with one deployment name stop the script |
| `Sessions` | 2 | the final checkpoint of a session is found by the session tag on the project model, and a model without that tag is not taken; the summary of a metrics file counts optimizer steps, training tokens and validation passes |
| `Scoring` | 5 | the reference format of the sample data is read; the `####` marker wins over later numbers; without a marker the last number is used; an answer without a number is not correct; a right answer followed by another number is scored wrong (the known limit described below) |
| `Receipts` | 2 | a receipt is PASS only when every step passed; an empty receipt is not a PASS |
| `Endpoints` | 4 | the chat route is on the account endpoint; the Azure Resource Manager URLs carry the API versions the requests were tested with; the adapter's ID is read from the job's Managed compute option; a list is read past an empty first page to the page that its `nextLink` names |
| `Templates` | 5 | the speculative-decoding setting, the GPUs per instance, the context length, the runtime image and the LoRA flag are read from a template record; a template without the setting is reported as none; the setting is printed as its method and its number of draft tokens; the templates of a model come from its version record; a comparison deployment is named after the last part of its template, within 64 characters |
| `Comparison` | 8 | the summary takes medians and leaves failed requests out; the cost per million output tokens is the hourly price over the tokens that all streams produce in an hour; without a price or without an answer there is no cost; the plan names one deployment per template with its price; `run` stops before it creates anything when the quota is short, and when a deployment of that name exists; `stop` deletes the comparison deployments and nothing else; `stop` fails while a comparison deployment is left |
| `Levers` | 5 | the offline checks of `levers/run1/selftest.py` and of `levers/run2/bench2.py selftest` pass; `levers/run1/bench.py preflight` without the three `LEVERS_` variables stops with their names before it calls anything; the 8 summaries in `levers/` hold no subscription ID and no account endpoint, and name the account and the project `<account>` and `<project>`; three comparisons of result 6 in README.md and README_CN.md equal the values recomputed from those summaries (total tokens per second at 1 and 128 concurrent requests, one answer on one H100 against TP2, BF16 against FP8); all 16 scripts compile |
| `Byow` | 6 | the six Python files of result 7 in `byow/` compile and its three shell scripts start with `#!/usr/bin/env bash`; every `BYOW_` variable that the scripts read is named on the pages of both languages; the training settings in `train_lora.py` (rank, alpha, batch size, epochs, learning rate, seed) are those in `train_summary.json`, and 56 optimizer steps are logged; `merge_check.json` has no failed check, 256 changed and 943 equal tensors, 18 shards and the 7 other files identical to the base model's; the training and merge figures of result 7 on the pages of both languages equal the values in those results; the scripts and results hold no subscription ID, written-out account endpoint, storage address or user name of the virtual machine |
| `Download` | 7 | `download/check_download.py` of result 8: a storage address gives the same three forms with or without a trailing slash; by default every model whose record says `managedBy` `FineTuning` is checked, whatever its weight type, and a model uploaded by a user is not; a model named with `--model` is checked whatever its record says, and an unknown name, or a project without a model of Foundry training, stops the script; the three requests send the three forms, and a refusal is recorded with the service's error code and message; of a credential that Foundry returns, only its permissions and expiry are kept, not its signature; the published result holds no subscription ID, account, storage account, container or model ID of the run; in it, the 8 models got 24 answers, all HTTP 400 `UserError` naming the model and the address of their own request, and the figures of result 8 on the pages of both languages equal those in the result |

## Programmed Training script

`training/programmed_training_sft.py` runs in the Python environment of the Programmed Training cookbook. With `--prepare` it stops after step 2/5: it signs in to nothing and starts no session.

| Step | What it does | Passes when |
|---|---|---|
| 1/5 Sample data | downloads the two pinned GSM8K files, or reuses the copies that `up.py` downloaded | each file has its pinned SHA-256 |
| 2/5 Local preparation | renders every row with the cookbook's renderer for this model, builds the batches and reads the list price | every training row and every validation row renders within 2,048 tokens and has answer tokens to train on, and the batch counts equal the plan |
| 3/5 Project | finds the account and project that `up.py` created in the resource group | they exist |
| 4/5 Training session | opens one session, runs the loop, saves the final checkpoint and closes the session | the loop logged every planned optimizer step and at least 2 validation passes |
| 5/5 Saved adapter | lists the project's models, up to 12 times at intervals of 10 seconds | a LoRA model that carries the session in its tags and whose name ends in `-final` is listed |

No step fails on the value of a loss. The losses are printed so that you can compare them with the README.

How the script relates to the session reported in the README:

- **Same training code.** The functions that render the data and run the session (`prepare_custom_sft`, `run_custom_sft` and the 5 definitions they use) are the driver that ran the second test. The two files were compared as syntax trees: all 7 definitions are identical, and so are the model, the renderer and the settings.
- **Same plan.** `--prepare` was run from this repository, in the cookbook environment of the test client. Its plan equals the plan that the second test saved, in every field that does not name a folder: the SHA-256 of both files, 449 and 50 rows, 28 batches per epoch, 56 planned steps and 219,768 planned training tokens. The session itself counted 219,652: the 449 rows hold 110,106 tokens, an epoch trains 448 of them, and each epoch is shuffled again and leaves another row out.
- **Reading the service's answers.** `session_adapter`, `named_adapters` and `session_summary` in `infra/foundry.py` were run on the model records and the metrics file that the second test saved. They returned the model of the final checkpoint, the model ID that the test's adapter deployment named, and the 56 steps, 219,652 training tokens and losses reported in the README.
- **Run end to end.** On 24 November 2026 the script ran all five steps in a new resource group: one session, all 56 optimizer steps, 219,652 training tokens, validation loss from 0.91 to 0.41, and step 5/5 found the final checkpoint in the project; `up.py --deploy --adapter-model` then deployed it. See [The Steps run end to end](RESULTS.md#the-steps-run-end-to-end).

## Deploy and delete scripts

`infra/up.py` creates these resources in step 2:

| Created | Name | Notes |
|---|---|---|
| Resource group | `<name>` | created when it does not exist, with the tag `solution=foundry-managed-training-lora` |
| Foundry account | `ftlora-<hash>` | kind `AIServices`, key authentication disabled; the name is also the endpoint's subdomain |
| Foundry project | `lora-demo` | holds the files, the training jobs and the registered adapters |
| Role assignment | Foundry User for you, on the account | pass `--principal-id` and `--principal-type` to give it to another identity |
| Two uploaded files | `gsm8k-train.jsonl`, `gsm8k-validation.jsonl` | 449 and 50 rows, checked against a pinned SHA-256 |

The scripts keep their state outside the repository, in `<home>/.foundry-lora/<name>/`: `up-receipt.json`, `verify-report.json`, `down-receipt.json`, `run.log`, `state.json` and the downloaded sample files. Running the command again continues from what exists and changes nothing that is already in place.

| Parameter of `up.py` | Default | Meaning |
|---|---|---|
| `--resource-group` | required | the resource group to create or reuse |
| `--location` | `eastus2` | region of a new deployment; ignored once the resource group holds one |
| `--subscription` | the Azure CLI's current subscription | subscription name or ID |
| `--account-name` | `ftlora-<hash>` | Foundry account name; must be globally unique |
| `--project-name` | `lora-demo` | Foundry project name |
| `--target` | `qwen38-lora` | name of the target deployment; adapter deployments are named `<target>-<display name>` |
| `--deploy` | off | create the target and adapter deployments (step 4) |
| `--adapter-model NAME[=LABEL]` | none | also deploy this LoRA model of the project, such as the adapter that option B of step 3 saves; `LABEL` ends the adapter deployment's name; the option can be repeated |
| `--wait-training MINUTES` | 0 | keep checking for a registered adapter for this long |
| `--train-api` | off | submit the training job through the API (see step 3) |
| `--principal-id`, `--principal-type` | you | the identity that receives Foundry User |
| `--ignore-recent-teardown` | off | skip the waiting period after `down.py` (see step 4) |

Details of step 4:

Steps 1/7 to 3/7 repeat first and change nothing. The command starts no GPU when no adapter is registered, when fewer than 2 GPUs of quota are free, or when `down.py` removed this resource group's target deployment less than 60 minutes earlier. That waiting period is a precaution, not a measured threshold: in our tests two target deployments created 23 and 33 seconds after a deletion reached `Succeeded` and then returned HTTP 404 to model calls, and one created 8 hours after a deletion worked. `--ignore-recent-teardown` skips the wait. While the target is new, step 7/7 can print `first call to qwen38-lora: HTTP 404; retrying in 30 s` for several minutes before the first answer: it came 8 seconds after `Succeeded` in the first test and after 553 seconds in the second; in the end-to-end run the first call, 68 seconds after `Succeeded`, was answered at once.

After option B alone, with `--adapter-model`, 4/7 is this line:

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1
```

The other lines are the ones shown above, with `qwen38-lora-gsm8k-pt` as the adapter deployment's name; `gsm8k-pt` is a label of your choice. In the end-to-end run the session was also listed among the project's training jobs, with its final checkpoint as the adapter; without `--adapter-model`, step 4 selects it as well, as `qwen38-lora-<the last 8 characters of the session ID>`. If you trained with both options, this one command deploys both adapters on the same target deployment, and steps 4/7 and 6/7 list both:

Every adapter that a Managed Training job registered and every model named with `--adapter-model` is deployed when it was trained on the same base-model version, up to 8 on the target deployment. The charge runs until step 7.

Output of `infra/down.py --all` when it succeeds:

```text
<time> to delete: adapter deployments none, managed compute deployments none
<time> [PASS] GPU deployments removed: deleted 0 adapter deployment(s) and 0 managed compute deployment(s); still present: none
<time> project ftlora-<hash>/lora-demo: deletion accepted (HTTP <code>)
<time> project ftlora-<hash>/lora-demo: gone (<n> s)
<time> Foundry account ftlora-<hash>: deletion accepted (HTTP <code>)
<time> Foundry account ftlora-<hash>: gone (<n> s)
<time> soft-deleted account ftlora-<hash> (purge): deletion accepted (HTTP <code>)
<time> soft-deleted account ftlora-<hash> (purge): gone (<n> s)
<time> [PASS] Foundry account removed and purged: account ftlora-<hash>: deleted=True, purged=True
<time> [PASS] Resource group removed: az group exists: false

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/down-receipt.json
```

## Deployment check

`infra/verify.py` reads the deployment back from Azure Resource Manager and then calls the account endpoint the way an application does: a Microsoft Entra token for `https://ai.azure.com`, `model` set to a deployment name.

| Check | What it sends | Passes when |
|---|---|---|
| Target deployment is Succeeded | a read of the target deployment | its provisioning state is `Succeeded` |
| Adapter deployments are Succeeded | a list of the adapter deployments | at least one is attached to the target and all of them are `Succeeded` |
| The base model answers under the target's name | "Tom has 3 apples and buys 5 more. How many apples does he have? Answer with a number." | HTTP 200 and the answer contains 8 |
| Adapter `<name>` answers under its own name | the same question with `model` = the adapter deployment's name | HTTP 200, the answer contains 8, and the response's `model` differs from the base model's |
| An unknown deployment name is rejected | the same question with a made-up name | HTTP 404 |

`--full` adds:

| Check | What it sends | Passes when |
|---|---|---|
| Held-out rows through `<deployment>`, once for the base model and once for the adapter | the 50 validation rows, 4 at a time, `temperature` 0, `reasoning_effort` `"none"`, `max_tokens` 800, up to 3 attempts per row | all 50 rows are answered |
| The adapter changes the answers | nothing; it compares the two sets of answers | fewer than 50 answers are identical |
| Streaming speed of `<deployment>`, once per side | 3 streamed requests, one at a time, up to 600 tokens, reasoning at its default | every request yields a rate |

No check fails on the number of correct answers. The automatic score is printed and saved, and every answer is written to `verify-rows-<time>.jsonl` in the state directory so that the rows can be read.

`--full` repeats the comparison of [result 4](../README.md#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right) on your deployment: the 50 validation rows through the base model and through the adapter, then the streaming speed test. With more than one adapter it compares the one whose training job used the uploaded sample file, the Managed Training adapter; `--adapter qwen38-lora-gsm8k-pt` compares the Programmed Training adapter instead.

```text
<time> [PASS] Held-out rows through qwen38-lora: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] Held-out rows through qwen38-lora-gsm8k: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] The adapter changes the answers: <n> of 50 outputs identical to the base model's; rows saved to verify-rows-<time>.jsonl
<time> [PASS] Streaming speed of qwen38-lora: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
<time> [PASS] Streaming speed of qwen38-lora-gsm8k: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
```

The exit code is 0 when every check passes and 1 otherwise. The report lists each check; with `--full`, every answer is saved next to it so that you can read the rows yourself. "Correct by last number" is the automatic score described under Results and understates long answers. What each check proves and what was not tested: [`docs/TESTING.md`](TESTING.md).

## Template comparison script

`infra/compare_templates.py` has three commands. `templates` reads the model catalog and costs nothing. `run` is billed per GPU-hour: it creates one deployment per deployment template, measures each through the account endpoint and deletes it right after its own measurement. `stop` deletes the comparison deployments that an interrupted run left behind.

| Step of `run` | What it does | Passes when |
|---|---|---|
| Sign-in and Foundry account | finds the account that `up.py` created in the resource group, or the one named with `--account-name`, and its project endpoint | they exist |
| Templates read from the model catalog | reads the model's version record and the record of each template to compare | every template is a template of that model version |
| Quota and list price | reads the Global managed compute quota and the list price of each GPU type | the free quota covers the GPUs of the templates |
| Deployment names are free | reads, on the account, each deployment name it will use | none of them exists |
| Dry run, with `--dry-run` only | prints the deployments it would create and their hourly list price; the run ends here | always; nothing is created |
| Measured | per deployment: the create request, the wait for `Succeeded`, the wait for the first HTTP 200, 1 warm-up request, 9 requests one at a time (3 prompts × 3 runs), 2 rounds of 8 requests at once, the deletion | every deployment was measured |
| Comparison deployments deleted | deletes whatever is left of the run and lists the account's deployments | none of the run's deployments is listed |

No step fails on a speed. Three limits end a deployment without a measurement, and it is deleted: it is not `Succeeded` 40 minutes after its create request, it does not answer within 12 minutes of `Succeeded`, or the hard stop is less than 8 minutes away. The hard stop comes `--max-minutes` after the start, 60 by default: every deployment that is left then is deleted.

How the script relates to the two runs reported in the README:

- **Run of 4 December 2026: the published script.** The file in this repository is the file that ran, byte for byte: the run's folder holds a copy, and both have the same SHA-256. The run named the test account with `--account-name`, because `up.py` had not created it, and set `--max-minutes 36`.
- **Run of 3 December 2026: the first revision.** It sent the same prompts with the same request settings and computed tokens per second with the same formula, but it had fixed names and its own file layout, and it is not part of this repository. Its request records were summarized again with `summarize()` of the published script; the figures on the pages are that result.
- **`stop`.** In both runs the run itself deleted every deployment. `stop` has therefore only run against an account without comparison deployments, where it deleted nothing and ended with `RESULT: PASS`; two offline tests cover what it deletes.

### Repeat result 5: compare the deployment templates

Listing the templates takes 1 minute, the measurement about 26. Global managed compute quota for 1 `A100_80GB`, 1 `H100_80GB` and 1 `H200_141GB`, on top of the 2 `H100_80GB` of a target deployment that exists at the same time. The three deployments cost 20.96 USD per hour together at list price while they exist, about 26 minutes in the two runs behind result 5. "Step N" below means the [Steps](../README.md#steps) of the README.

This step is not needed to train or to serve an adapter. It repeats [result 5](../README.md#result-5-speculative-decoding-mtp-comes-with-the-deployment-template) in your subscription and needs only the account of step 2, so do it before `down.py --all`. First list the templates; this reads the model catalog and costs nothing:

```powershell
python infra/compare_templates.py templates
```

```text
qwen--qwen3-8-27b--256k-nvidia-a100: 1 x A100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding mtp, 1 draft token
qwen--qwen3-8-27b--256k-nvidia-2xa100: 2 x A100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding mtp, 2 draft tokens
qwen--qwen3-8-27b--256k-nvidia-h200: 1 x H200_141GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding mtp, 2 draft tokens
qwen--qwen3-8-27b--256k-nvidia-h100: 1 x H100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--256k-nvidia-2xh100: 2 x H100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--256k-amd-mi300x: 1 x MI300_192GB; context 262144 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--64k-amd-mi300x: 1 x MI300_192GB; context 65536 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--256k-amd-2xmi300x: 2 x MI300_192GB; context 262144 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--64k-amd-2xmi300x: 2 x MI300_192GB; context 65536 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--lora-256k-nvidia-2xh100: 2 x H100_80GB; context 262144 tokens; runtime image hf-vllm-v0-29-0-nvidia; serves LoRA adapters yes; speculative decoding none

10 deployment templates of qwen--qwen3.8-27b version 7; 3 of them set speculative decoding.
```

`--model <name>` lists another model of the catalog registry `azure-huggingface`. Then let the script check what a comparison would create; it creates nothing:

```powershell
python infra/compare_templates.py run --resource-group <name> --dry-run
```

```text
<time> [PASS] Sign-in and Foundry account: subscription <your subscription>; account ftlora-<hash> in eastus2; endpoint https://ftlora-<hash>.services.ai.azure.com
<time> [PASS] Templates read from the model catalog: qwen--qwen3-8-27b--256k-nvidia-a100: 1 x A100_80GB, speculative decoding mtp, 1 draft token; qwen--qwen3-8-27b--256k-nvidia-h100: 1 x H100_80GB, speculative decoding none; qwen--qwen3-8-27b--256k-nvidia-h200: 1 x H200_141GB, speculative decoding mtp, 2 draft tokens
<time> [PASS] Quota and list price: A100_80GB: <used> used of <limit> GPUs, 1 needed, 3.95 USD per GPU-hour; H100_80GB: <used> used of <limit> GPUs, 1 needed, 7.91 USD per GPU-hour; H200_141GB: <used> used of <limit> GPUs, 1 needed, 9.1 USD per GPU-hour
<time> [PASS] Deployment names are free: cmp-256k-nvidia-a100, cmp-256k-nvidia-h100, cmp-256k-nvidia-h200
<time> [PASS] Dry run: would create 3 deployments of qwen--qwen3.8-27b/versions/<version>: cmp-256k-nvidia-a100, cmp-256k-nvidia-h100, cmp-256k-nvidia-h200; 20.96 USD per hour together at list price while they exist; nothing was created

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/compare-receipt.json
```

The comparison itself is billed per GPU-hour from the moment each deployment is created. The script deletes each deployment right after its own measurement, and `--max-minutes` (60 by default) after the start it deletes whatever is left:

```powershell
python infra/compare_templates.py run --resource-group <name>
```

```text
<time> creating 3 deployments of qwen--qwen3.8-27b/versions/<version>: 20.96 USD per hour together at list price while they exist. Each is deleted right after its own measurement; 60 minutes from now every deployment that is left is deleted.
<time> cmp-256k-nvidia-a100: create request accepted (HTTP 201); 1 x A100_80GB, 3.95 USD per hour at list price
[...]
<time> cmp-256k-nvidia-a100: Succeeded (<n> min)
<time> cmp-256k-nvidia-a100: first HTTP 200 <n> s after Succeeded; measuring
[...]
<time> cmp-256k-nvidia-a100: measured
<time> managed compute deployment cmp-256k-nvidia-a100: deletion accepted (HTTP <code>)
<time> managed compute deployment cmp-256k-nvidia-a100: gone (<n> s)
[...]
<time> [PASS] Measured: 3 of 3 deployments: cmp-256k-nvidia-a100, cmp-256k-nvidia-h100, cmp-256k-nvidia-h200; results in compare-<time>/results.json
<time> [PASS] Comparison deployments deleted: still present: none
<time> cmp-256k-nvidia-a100: 1 x A100_80GB; speculative decoding mtp, 1 draft token; 3.95 USD per hour; Succeeded after <n> min; one request at a time <n> tokens per second (median of 9; <n> to <n>); by prompt <n> / <n> / <n>; first token after <n> s; 8 at once <n> tokens per second per request (<n> of 16 answered); <n> USD per million output tokens with 8 streams
<time> cmp-256k-nvidia-h100: 1 x H100_80GB; speculative decoding none; 7.91 USD per hour; Succeeded after <n> min; one request at a time <n> tokens per second (median of 9; <n> to <n>); by prompt <n> / <n> / <n>; first token after <n> s; 8 at once <n> tokens per second per request (<n> of 16 answered); <n> USD per million output tokens with 8 streams
<time> cmp-256k-nvidia-h200: 1 x H200_141GB; speculative decoding mtp, 2 draft tokens; 9.1 USD per hour; Succeeded after <n> min; one request at a time <n> tokens per second (median of 9; <n> to <n>); by prompt <n> / <n> / <n>; first token after <n> s; 8 at once <n> tokens per second per request (<n> of 16 answered); <n> USD per million output tokens with 8 streams

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/compare-receipt.json
```

The three result lines are the comparison: compare them with the table under [result 5](../README.md#result-5-speculative-decoding-mtp-comes-with-the-deployment-template). `results.json` holds the same figures and `requests.jsonl`, next to it, one line per request. The exit code is 0 only when every deployment was measured and none is left. `--template <name>`, once per template, compares other templates of the model.

If the run is interrupted, or ends with anything other than `RESULT: PASS`, delete what it left:

```powershell
python infra/compare_templates.py stop --resource-group <name>
```

```text
<time> comparison deployments on account ftlora-<hash>: none
<time> [PASS] Comparison deployments deleted: deleted 0; still present: none

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/compare-stop-receipt.json
```

`stop` deletes only deployments whose names start with `cmp-`; the target deployment and the adapters stay.

When this script stops:

| You see | Do |
|---|---|
| `Global managed compute quota for <GPU> has <n> free GPUs; the comparison needs <n>` | the optional template comparison needs one GPU of each type: request quota for that type, or name templates you have quota for with `--template` |
| `Deployment template <name> is not a template of` | run `python infra/compare_templates.py templates` and pass a name from its list to `--template` |
| `was not found in the catalog registry` | check the name given to `--model`: the registry uses names such as `qwen--qwen3.8-27b` |
| `A deployment named <name> already exists on account` | an earlier template comparison left it, and it may be billed: run `python infra/compare_templates.py stop --resource-group <name>`, then start the comparison again |
| `not Succeeded in time` | that deployment was deleted without a measurement; run the comparison again, with a larger `--max-minutes` if the hard stop was near |
| `A comparison deployment may still exist and be billed` | run `python infra/compare_templates.py stop --resource-group <name>` and check that it ends with `RESULT: PASS` |

## Speed-lever scripts

`levers/` holds the scripts that measured [result 6](RESULTS.md#speed-levers) on 4 December 2026 and the summaries they wrote. They were written for those two runs, not as tools of this repository: they log their progress in their own words instead of `[PASS]` lines, and a few values are fixed for that day, such as the time window that `observability.py` reads. `bench2.py` imports `bench.py` from `levers/run1/`; both use `infra/foundry.py`, `infra/compare_templates.py` and `infra/down.py`.

| Script | What it does | Cost |
|---|---|---|
| `run1/bench.py` | `preflight` signs in, reads the account, the templates, the GPU quota, the list prices and the two adapters, checks that the deployment names are free and writes `plan.json`. `run` creates the five deployments of run 1 and measures load, prefix caching and long input on the three single-GPU templates, routing and 32 concurrent requests on the template with 2 instances, and the base model next to two adapters on the LoRA template; each deployment is deleted after its own measurement. `status` prints the state; `stop` deletes every adapter and deployment whose name starts with `inf-` | `run` is billed per GPU-hour, 52.6 USD per hour while all five deployments exist; the other commands are not |
| `run1/t2_key.py` | waits for the routing test of `bench.py run` and sends the same probes with `prompt_cache_key` to the deployment with 2 instances, under the same background load | no deployment of its own |
| `run1/watchdog.py` | runs `bench.py stop` when the run has not finished by its deadline | not billed |
| `run1/follow.py` | prints new lines of `run.log` until a marker appears | not billed |
| `run1/analyze.py` | writes `analysis.txt` and `analysis.json` from the run's records | not billed |
| `run1/t2_instances.py` | counts which instance answered each routing probe, from the response header `azureml-model-session` | not billed |
| `run1/observability.py` | reads the metrics that Azure Monitor recorded for the account in the time window of the run of 4 December 2026; no figure on the pages comes from it | not billed |
| `run1/selftest.py` | offline checks of the summaries of `bench.py` | not billed |
| `run2/bench2.py` | plan A: the three sampling settings on the A100, H100 and H200 templates, and on the H100 template a long prompt while 16 answers stream, the 90-second check and structured output; plan B: the load measurement of `bench.py` and the long prompt on the 2 × H100 template; plan C: Qwen3.6-27B in BF16 and in FP8 on H200 with the load measurement, a 134K-token prompt and the 50 GSM8K questions. `run` holds each deployment for a review window after its tests and then deletes it; the other commands are `selftest`, `preflight`, `hold`, `release`, `status` and `stop` (names starting with `abc-`) | `run` is billed per GPU-hour |
| `run2/bench2_fallback.py` | plans C and A again without H200: C on 1 × H100 and on 1 × A100, A on the 2 × A100 template; its deployments are named `abd-*` | `run` is billed per GPU-hour |
| `run2/over90.py` | the 90-second check again on its own A100 deployment: one streamed request with up to 12,000 tokens and one not streamed with up to 8,000, at the same time; deletes the deployment at the end | billed, 3.95 USD per hour |
| `run2/analyze2.py` | tables of the main batch of run 2 next to run 1 | not billed |
| `run2/analyze3.py` | tables of run 2 from the main batch, the fallback batch and the 90-second retry, next to run 1; it wrote `levers/run2/results/analysis.txt` and `analysis.json` | not billed |
| `run2/follow.py`, `run2/watchdog.py`, `run2/watchdog_fb.py` | as in run 1; the two watchdogs run `bench2.py stop` and `bench2_fallback.py stop` | not billed |

Differences from the files that ran:

- **14 of the 16 scripts are the files that ran**, byte for byte: each has the SHA-256 of its copy in the run's folder.
- **`run1/bench.py`, 6 replacements.** The subscription, the resource group and the account are read from `LEVERS_SUBSCRIPTION`, `LEVERS_RESOURCE_GROUP` and `LEVERS_ACCOUNT` instead of being fixed in the file, `import os` is added for that, and `solution()` stops with the three names when one of them is empty. The library path points to `infra/` instead of the run's `lib/` folder, whose `foundry.py`, `compare_templates.py` and `down.py` have the SHA-256 of the files in `infra/`.
- **`run2/bench2.py`, 4 replacements.** It imports `bench.py` from `../run1/` instead of its own folder. The docstring, a comment on deletion and the plan's `approval` field quoted the approval of the run in Chinese; they now paraphrase it in English.
- The 10 replacements change 9 lines and add 3.
- **The 8 summaries in `results/`** are the runs' files with Windows line endings changed to LF and 22 replacements in 4 of them: the subscription and the resource group in Azure Resource Manager paths, the account name and the project name became `<subscription>`, `<resource group>`, `<account>` and `<project>`; the model names that the service gave the two adapters in the author's project became `model_<adapter A>-final` and `model_<bug adapter>-final`; and the quoted approval in the `approval` field of run 2's two result files became "approved before the run". No measured value was changed.
- **Not published:** the per-request records (`requests.jsonl`), the run logs and the GSM8K copy that run 2 read. The figures on the pages come from the summaries in `results/`. One statement rests on an unpublished record of run 2: deleting a deployment in `Creating` returned HTTP 409.

### Repeat result 6: measure the speed levers

The two runs take about 41 and 102 minutes. Global managed compute quota for the deployments each run creates at once: 5 `H100_80GB`, 1 `A100_80GB` and 1 `H200_141GB` for run 1 (52.60 USD per hour together at list price); 3 `H100_80GB`, 3 `H200_141GB` and 1 `A100_80GB` for run 2 (54.98 USD per hour); 2 `H100_80GB` and 4 `A100_80GB` for its fallback batch (31.62 USD per hour). Run 1 also needs two adapters of Qwen3.8-27B in the project; see [the step](#repeat-result-6-measure-the-speed-levers). "Step N" below means the [Steps](../README.md#steps) of the README.

This step is not needed to train or to serve an adapter. It repeats [result 6](../README.md#result-6-speed-depends-on-the-deployment-template-and-the-load) with the scripts in `levers/`. They are the scripts of the two runs of 4 December 2026 with a few replacements, listed under [Speed-lever scripts](#speed-lever-scripts); they were written for those runs, so they log their progress in their own words rather than in the `[PASS]` lines of the other scripts. Every deployment they create is billed per GPU-hour until it is deleted. Each run deletes its deployments when it ends, and a watchdog started next to it deletes whatever is left after a deadline.

Both runs use the account of step 2, named in three environment variables:

```powershell
$env:LEVERS_SUBSCRIPTION = "<subscription ID>"
$env:LEVERS_RESOURCE_GROUP = "<name>"
$env:LEVERS_ACCOUNT = "ftlora-<hash>"
```

**Run 1: load, prefix caching, two instances, adapters.** Its LoRA test needs two adapters of Qwen3.8-27B in the project: `preflight` takes the newest one whose training file name contains `gsm8k`, which step 3 trains, and the newest whose training file name contains `bug`; train the second the same way on `Text-Bug-Detection` of [`microsoft-foundry/fine-tuning`](https://github.com/microsoft-foundry/fine-tuning). `preflight` costs nothing and writes `plan.json`; `run` creates five deployments:

```powershell
python levers/run1/bench.py preflight runs/levers-1
python levers/run1/bench.py run runs/levers-1
```

In two more terminals, start these right after `run`: `t2_key.py` waits for the routing test and sends the same probes with `prompt_cache_key`; `watchdog.py` runs `bench.py stop` if the run has not finished after 120 minutes.

```powershell
python levers/run1/t2_key.py runs/levers-1
python levers/run1/watchdog.py runs/levers-1 120
```

The first two lines and the last line of `runs/levers-1/run.log` look like this:

```text
<time> run started: 5 deployments, 52.6 USD per hour while all exist; each is deleted after its own measurement; at <time> everything left is deleted
<time> inf-t3-lora: create accepted (HTTP 201); 1 instance(s) x 2 x H100_80GB, 15.82 USD per hour at list price
[...]
<time> run finished: measured 5 of 5 (inf-t3-lora, inf-t2-h100x2, inf-t1-a100, inf-t1-h100, inf-t1-h200); left: adapters none, deployments none
```

`python levers/run1/analyze.py runs/levers-1` then writes `analysis.txt` and `analysis.json` into `runs/levers-1`; compare them with [`levers/run1/results/`](../levers/run1/results/).

**Run 2: TP2, long prompts, FP8, sampling settings, the 90-second timeout.** Its FP8 comparison reads the 50 GSM8K validation questions from `levers/run2/data/gsm8k_chat_validation.jsonl`, which is not in the repository: copy the file that step 2 downloaded and checked, `<home>/.foundry-lora/<name>/data/gsm8k-validation.jsonl`, to that name. The run holds each deployment for 10 minutes after its tests are complete; `python levers/run2/bench2.py release runs/levers-2/run` deletes them at once.

```powershell
python levers/run2/bench2.py preflight runs/levers-2/run
python levers/run2/bench2.py run runs/levers-2/run
```

In a second terminal, right after `run`, start `python levers/run2/watchdog.py runs/levers-2/run 100`: it runs `bench2.py stop` if the run has not finished after 100 minutes.

H200 deployments can stay in `Creating`, as all three did on 4 December 2026; the run does not measure a deployment that has not left `Creating` 40 minutes after its create request. `bench2_fallback.py` runs plans C and A on H100 and A100 instead. Plan A's 90-second check asks the model to count to 3000 with reasoning off, and the model can stop long before 90 seconds (after 103 tokens on 4 December 2026); `over90.py` repeats the check on its own A100 deployment with a question that needs long reasoning. Start each with its watchdog in a second terminal, `python levers/run2/watchdog_fb.py runs/levers-2/run_fallback 100` and `python levers/run2/watchdog.py runs/levers-2/run_over90 55`; then write the tables of run 2:

```powershell
python levers/run2/bench2_fallback.py preflight runs/levers-2/run_fallback
python levers/run2/bench2_fallback.py run runs/levers-2/run_fallback
python levers/run2/over90.py runs/levers-2/run_over90
python levers/run2/analyze3.py runs/levers-2 runs/levers-1
```

The main batch and the fallback batch each end their log with a line like this one from the fallback batch:

```text
<time> run finished: measured 5 of 5 (abd-c-q36-bf16-h100, abd-c-q36-fp8-h100, abd-c-q36-bf16-a100, abd-c-q36-fp8-a100, abd-a-2xa100); left deployments: none
```

`analyze3.py` reads the three folders of run 2 and the folder of run 1 and writes the tables of run 2; compare them with [`levers/run2/results/`](../levers/run2/results/).

If a run is interrupted, or its log does not end with `run finished` and nothing left, delete what it left:

```powershell
python levers/run1/bench.py stop runs/levers-1
python levers/run2/bench2.py stop runs/levers-2/run
python levers/run2/bench2_fallback.py stop runs/levers-2/run_fallback
```

`stop` deletes only the deployments and adapters whose names start with `inf-`, `abc-` and `abd-` respectively; `over90.py` deletes its `abc-x-a100` itself when it ends, and `bench2.py stop` deletes it too. A deployment that is still `Creating` cannot be deleted yet (HTTP 409): run the same `stop` again once it has left `Creating`.

When these scripts stop:

| You see | Do |
|---|---|
| `set LEVERS_SUBSCRIPTION, LEVERS_RESOURCE_GROUP and LEVERS_ACCOUNT to your Foundry account` | the optional lever runs: set the three variables to the account of step 2 |
| `two adapters with one base model not found` | lever run 1 needs a second adapter; see [the step](#repeat-result-6-measure-the-speed-levers) |
| `plan.json is not PASS: run preflight first` | run `preflight` of that lever script and resolve what it lists |

## Bring-your-own-weights scripts

`byow/` holds the nine scripts that ran for [result 7](RESULTS.md#an-adapter-trained-outside-foundry-bring-your-own-weights) on 18 December 2026, and the results that the virtual machine wrote. Five ran on the H100 virtual machine and keep everything on its local NVMe disk at `/nvme`: the base model, the adapter, the merged model and the logs. Four ran on the signed-in machine, the test client; they read the account and model names from `BYOW_` environment variables and write their records to `runs/byow` in this repository, or to `BYOW_RUN_DIR`.

| Script | What it does | Time in the run |
|---|---|---|
| `vm_setup.sh` | formats the local NVMe disk and mounts it at `/nvme` when nothing is mounted there yet; installs uv 0.14.0 and a Python 3.12 environment with PyTorch 2.16.0, Transformers 5.27.1, PEFT 0.22.0, Accelerate 1.16.0, safetensors 0.8.0 and the Hugging Face Hub client 2.8.0, the versions that the run installed, then flash-linear-attention 0.6.1 if it installs; downloads the two GSM8K files at the commit and SHA-256 that `infra/foundry.py` pins and checks them; downloads `Qwen/Qwen3.8-27B` at commit `37561816e66b5b9153b1b64c10968c18c1e6f4a0` | 76 seconds |
| `run_train_merge.sh` | runs `train_lora.py`, then `merge_lora.py`, and writes one line per stage to `/nvme/run/pipeline.log` | the two below |
| `train_lora.py` | trains a LoRA adapter with PEFT on the 449 training rows: rank 32, alpha 32, no dropout, on the q, k, v, o, gate, up and down projections of the language model; batch size 16, 2 epochs, learning rate 0.0001 falling linearly to zero, AdamW with betas 0.9 and 0.95, seed 42, loss on the answer tokens only. It computes the validation loss on the 50 validation rows before the first step and after each epoch, and writes `/nvme/adapter`, `train_log.jsonl` and `train_summary.json`, which ends with three validation rows answered by the adapter | 442.8 seconds |
| `merge_lora.py` | adds each adapted weight's update, alpha ÷ rank × B × A, to the base tensor of the same name in FP32 and stores it in BF16 in the base model's own shard file; copies every other tensor unchanged and, next to the shards, only the files that Learn lists for a checkpoint. It then checks the merged model before any upload and writes `/nvme/merged` and `merge_check.json`; any failed check ends it with exit code 1 | 76.6 seconds |
| `upload.sh` | on the virtual machine: copies a folder with AzCopy to the upload location whose address and write key it reads from a file, deletes that file, and writes `UPLOAD_START` and `UPLOAD_RC` to `/nvme/run/pipeline.log` | 14 seconds for the merged model |
| `register.py` | on the signed-in machine, with `azure-ai-projects` 2.12.1: `start` asks the project for an upload location and writes its address with the write key to a file outside the repository; `commit` registers the uploaded folder with the request body of `azd ai models create`, base model version 7 in `derivedModelInformation`, and waits until the version is listed; `show` prints the version's record. It calls `_extract_pending_upload_targets`, a private helper of that package version | the version was listed 17.6 seconds after the request |
| `deploy_compare.py` | creates the deployment of the registered model and, as the control, of the catalog's version 7 on the 1 × H100 template; waits until each answers and retries the first one every 10 minutes; sends the 50 validation rows to each through `held_out()` of `infra/verify.py` and counts the answers that end like the training data; leaves both deployments running | `Succeeded` 26.4 minutes after the request |
| `delete_deployments.py` | once `mc_run.log` has the `HELD` line, deletes the two deployments and waits until they are gone | not timed on its own |
| `try_unmerged_adapter.py` | creates a LoRA target deployment of version 7 on two H100 GPUs, requests the adapter deployment of the unmerged adapter once the target answers, compares the two on the 50 rows if the adapter serves, and deletes both deployments at the end, also after a failure | target `Succeeded` after 22.5 minutes; the adapter request refused at once |

Differences from the files that ran:

- **The 9 scripts are the files that ran, with 54 replacements.** An export script applies them and checks that every changed line comes from one of them.
- **The 4 training scripts: 9 replacements.** 5 comments named the author's virtual machine or a Programmed Training session ID; they now name the H100 virtual machine and adapter B. `vm_setup.sh` gave `/nvme` to the virtual machine's user name; it now gives it to the user who runs the script. 3 lines of `vm_setup.sh` now pin the versions that the run installed, read from its setup log; before, only Transformers was pinned. The two Python files have the same syntax tree as the files that ran once their docstrings are left out.
- **The 5 other scripts: 45 replacements.** Comments and docstrings named the author's machines and the user's approvals; they now name these steps. The subscription, resource group, account, project and model names were written in the files; they are now read from `BYOW_` variables. The path to `infra/` is relative to the repository instead of the author's folder. The 50 validation rows come from `dataset_bytes()` of `infra/foundry.py`, the same pinned file and SHA-256 as the run's copy. The region that `Solution` receives is empty; these calls do not use it. `delete_deployments.py` deletes the two deployments of these steps; the run's copy also deleted the deployment whose first request had failed.
- **Run again after the replacements.** The Python files compile, the shell scripts pass `bash -n`, and the offline tests check their names and variables. On 19 December 2026 the 8 scripts of steps 1 to 5 ran against Azure as published; see [Run again with the published scripts on 19 December 2026](#run-again-with-the-published-scripts-on-19-december-2026). `try_unmerged_adapter.py` has not run since the replacements.
- **The 4 files in `byow/results/`** are the run's files, unchanged.
- **Not published:** `vm_azd.sh`, which installed azd and AzCopy on the virtual machine and started an azd sign-in that the registration did not use (the steps of Repeat result 7 give its AzCopy lines); `vm_collect.sh`, which hashed the uploaded files, made the adapter folder and packed the small result files (the steps of Repeat result 7 give its two adapter-folder lines); and the launchers that ran the scripts in the background on the author's machine.

### Repeat result 7: deploy an adapter you trained yourself

About 10 minutes on the virtual machine and about 26 to deploy. While it runs, the virtual machine and two H100 on Managed compute are billed, one for your model and one for the catalog model it is compared with. "Step N" below means the [Steps](../README.md#steps) of the README.

This repeats [result 7](../README.md#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging): a LoRA adapter trained on a GPU of your own, merged into Qwen3.8-27B and served on Managed compute. It needs a Linux virtual machine with one GPU of at least 80 GB and a local NVMe disk; the run used `Standard_NC40ads_H100_v5` (one H100 NVL, peak use 68.8 GiB). `vm_setup.sh` formats that local disk and mounts it at `/nvme`, so use a VM whose local disk holds nothing you need. The VM is billed per hour from start to deallocation: 9.07 USD per hour at the list price of Spain Central, where the run took place. Steps 1 to 5 ran again as written on 19 December 2026, with the published scripts; [TESTING.md](#run-again-with-the-published-scripts-on-19-december-2026) compares that run with result 7.

1. On the VM, in a copy of this repository:

   ```bash
   bash byow/vm_setup.sh            # local NVMe at /nvme, Python environment, the pinned GSM8K files, Qwen/Qwen3.8-27B
   mkdir -p /nvme/run/scripts && cp byow/*.py /nvme/run/scripts/
   bash byow/run_train_merge.sh     # trains the adapter, merges it into the base model and checks the merged files
   ```

   Expected: `/nvme/run/pipeline.log` ends with `TRAIN_RC=0`, `MERGE_RC=0` and `PIPELINE_END`, and `/nvme/run/merge_check.json` has `"failures": []`. The merged model is in `/nvme/merged`: 18 SafeTensors shards and the 7 configuration and tokenizer files that Learn lists, 55.6 GB.

2. Register `/nvme/merged` as a full-weight model of your Foundry project, on base model version 7, with the commands of the run: the signed-in machine asks Foundry for an upload location, the VM copies the files there with AzCopy, and the signed-in machine registers the version, so the VM needs no Azure sign-in. On the signed-in machine, in this repository and signed in with `az login` as in [step 1, Get the code and sign in](../README.md#1-get-the-code-and-sign-in); every script in `byow/` reads these variables:

   ```powershell
   $env:BYOW_SUBSCRIPTION = "<subscription ID>"; $env:BYOW_RESOURCE_GROUP = "<resource group of the Foundry account>"
   $env:BYOW_ACCOUNT = "<Foundry account>"; $env:BYOW_PROJECT = "<project>"; $env:BYOW_MODEL = "<model name>"
   python -m pip install azure-ai-projects==2.12.1 azure-identity==1.27.1
   python byow/register.py start $env:BYOW_MODEL 1
   Get-Content -LiteralPath "$HOME\.byow\sas_$($env:BYOW_MODEL)_v1.txt" -Raw | ssh <user>@<VM> 'umask 077; tr -d "\r\n" > /nvme/run/sas.txt'
   Remove-Item -LiteralPath "$HOME\.byow\sas_$($env:BYOW_MODEL)_v1.txt"
   ```

   Expected: `PENDING_UPLOAD name=<model name> version=1 id=None blob=<upload location without its key>`. `id` is `None` because the reply carried no upload ID in the runs of 18 and 19 December 2026; `commit` does not need it. The file under `$HOME\.byow` holds the upload location with its write key (a SAS), so it is deleted as soon as the VM has it; `tr` removes the Windows line ending, which made the run's first AzCopy call fail. The records of these scripts go to `runs/byow` in this repository, or to `BYOW_RUN_DIR`; `BYOW_SECRET_DIR` moves the key file elsewhere. Then on the VM, in the copy of this repository, install AzCopy as the run did and copy the merged model:

   ```bash
   mkdir -p /nvme/tools /nvme/cache/tmp && cd /nvme/cache/tmp
   curl -fsSL https://aka.ms/downloadazcopy-v10-linux -o azcopy.tgz && mkdir -p azcopy_x && tar -xzf azcopy.tgz -C azcopy_x
   cp "$(find azcopy_x -type f -name azcopy | head -1)" /nvme/tools/azcopy && cd -
   bash byow/upload.sh /nvme/run/sas.txt /nvme/merged /nvme/run/upload_merged.log
   ```

   Expected: `/nvme/run/pipeline.log` ends with `UPLOAD_RC=0`, and `/nvme/run/sas.txt` is gone. Back on the signed-in machine:

   ```powershell
   python byow/register.py commit $env:BYOW_MODEL 1 FullWeight
   ```

   Expected: `REGISTERED` and the record of the new model version; its `artifactProfile.baseModelValidation.status` is `validated` or `validated_with_warnings` (the run's record is in [RESULTS.md](RESULTS.md#an-adapter-trained-outside-foundry-bring-your-own-weights)). In the portal, under Build, Models, Models tab, select the model: Artifact validation shows the same status, as in the screenshot of [result 7](../README.md#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging). `register.py` sends the request body of `azd ai models create`. Learn's single command for the same three calls, `azd ai models create --name <model name> --version 1 --base-model "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7" --weight-type FullWeight --source /nvme/merged`, runs where the files are and needs an Azure sign-in there; the run did not use it. Do not register through `project.beta.models.create(..., base_model=...)` of `azure-ai-projects` 2.12.1: the version it registered had no base model, and its deployment was refused with HTTP 400 `Custom model '<name>' does not have base model information`.

3. Wait about 10 minutes after the registration, then deploy the model, deploy the catalog model next to it as the control, and compare the two on the 50 validation rows:

   ```powershell
   python byow/deploy_compare.py run
   ```

   It creates `byow-merged` (your model; `BYOW_DEPLOYMENT` gives it another name, `BYOW_MODEL_VERSION` another version than 1) and `base-qwen38-v7` (the catalog's version 7) on the 1 × H100 template, waits until each answers, sends the 50 rows to each and writes `eval_byow-merged.json` and `eval_base-qwen38-v7.json`. The lines of `runs/byow/mc_run.log` that matter, with the run's values:

   ```text
   byow-merged: create HTTP 201
   byow-merged: Succeeded
   byow-merged: HTTP 200 2 s after Succeeded, served model qwen--qwen3.8-27b
   byow-merged: {"rows": 50, "answered": 50, "correctByLastNumber": 44, "meanCompletionTokens": 121.1, "cutAtTokenLimit": 0, "withMarker": 50, "withTrainedEnding": 50}
   base-qwen38-v7: {"rows": 50, "answered": 50, "correctByLastNumber": 39, "meanCompletionTokens": 311.2, "cutAtTokenLimit": 2, "withMarker": 0, "withTrainedEnding": 0}
   HELD: both deployments stay up; byow/delete_deployments.py deletes them
   ```

   Your counts can differ. The GPU charge of Managed compute starts with each deployment: 7.91 USD per hour for each H100, two of them here. A deployment sent too soon after the registration fails with `ByowSnapshotMaterializationFailed` ("has no usable reserved hash reference"), as one sent 23 seconds after registration did in the run; the script then retries every 10 minutes, as Learn's troubleshooting table advises. `python byow/deploy_compare.py status` prints where it is.

4. Call it with `python examples/chat.py <chat URL> byow-merged "<question>"`, as in [step 6, Call it from your code](../README.md#6-call-it-from-your-code).

5. Delete both deployments, then deallocate or delete the VM:

   ```powershell
   python byow/delete_deployments.py
   ```

   Expected: `cleanup PASS` in `runs/byow/mc_cleanup.log`. It deletes only once `mc_run.log` has the `HELD` line; if the run stopped before that, delete the deployments in the portal (Models, Deployments). The model versions stay in the project.

6. Optional, the unmerged adapter of result 7: register the adapter's own files as a `LoRA` model version and ask for an adapter deployment of it. On the VM, put the two adapter files in a folder of their own, as the run did:

   ```bash
   mkdir -p /nvme/adapter_upload && cp /nvme/adapter/adapter_config.json /nvme/adapter/adapter_model.safetensors /nvme/adapter_upload/
   ```

   Register it with the commands of step 2, with `$env:BYOW_ADAPTER_MODEL = "<adapter model name>"` in place of `$env:BYOW_MODEL`, `/nvme/adapter_upload` as the folder that `upload.sh` copies, and this commit (`BYOW_ADAPTER_VERSION` when the version is not 1):

   ```powershell
   python byow/register.py commit $env:BYOW_ADAPTER_MODEL 1 LoRA lora_rank=32 lora_alpha=32 lora_target_modules=q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj lora_dropout=0
   python byow/try_unmerged_adapter.py
   ```

   `try_unmerged_adapter.py` creates a LoRA target deployment of version 7 (2 × H100, 15.82 USD per hour), asks for the adapter deployment once the target answers, and deletes both at the end, also after a failure. The lines of `runs/byow/lora_run.log` that matter, with the run's values:

   ```text
   extlora-lora-target: HTTP 200 3 s after Succeeded, served model qwen--qwen3.8-27b
   extlora-lora-target-ext: create HTTP 400 {"error": {"code": "BadRequest", "message": "Base model not found."}}
   OUTCOME ADAPTER_REFUSED; deleting the test deployments
   CLEANUP PASS: {"extlora-lora-target": true}; left []
   ```

### Run again with the published scripts on 19 December 2026

Steps 1 to 5 of [Repeat result 7](#repeat-result-7-deploy-an-adapter-you-trained-yourself) ran again with the scripts of `byow/` as published, from a fresh copy of the repository at commit `4138b496`, in which the 54 offline tests passed. They ran on the virtual machine of result 7 (`Standard_NC40ads_H100_v5`, Spain Central), whose local NVMe disk `vm_setup.sh` formatted again, and in the Foundry project of result 7 under a new model name; the signed-in machine ran Windows with Python 3.13 and the two pinned packages. The commands are those above, with three differences: `ssh` and `scp` got the port of this virtual machine; the commands of each step ran inside a small script that adds timestamps; and step 3 ran in a process of its own so that it continued in the background. Every step gave the output described above.

| Measured in the run | 18 December 2026: the run of result 7 | 19 December 2026: steps 1 to 5 with the published scripts |
|---|---|---|
| `vm_setup.sh` | 76 seconds | 77 seconds |
| `train_lora.py`, the whole script | 442.8 seconds | 259.8 seconds |
| `train_lora.py`, from its start to the end of the first validation pass | 106.6 seconds | 32.8 seconds |
| `train_lora.py`, the first optimizer step | 99.4 seconds | 4.1 seconds |
| `train_lora.py`, optimizer steps 2 to 56: median per step | 3.4 seconds | 3.3 seconds |
| Training loss of optimizer steps 1 and 2 | 0.79851 and 0.67613 | 0.79851 and 0.67672 |
| Validation loss before training, after epoch 1, after epoch 2 | 0.862, 0.415, 0.408 | 0.862, 0.415, 0.410 |
| `merge_lora.py` | 76.6 seconds, no failed check | 76.7 seconds, no failed check |
| Merged model | 25 files, 18 of them shards, 55,586,018,828 bytes | the same |
| `upload.sh`: AzCopy's elapsed time for the merged model | 14.0 seconds | 14.0 seconds |
| `register.py commit`: the version listed after | 17.6 seconds | 17.7 seconds |
| Artifact validation of the registered version | `validated_with_warnings`, configuration finding `GenericArchitectureRules` | the same |
| Deployment request of your model, sent after the registration | after 23 seconds: `Failed`; under a new name after 610 seconds: accepted | after 712 seconds: accepted |
| Your model's deployment: `Succeeded` after the request | 26.4 minutes | 27.9 minutes |
| Your model's deployment: first HTTP 200 after `Succeeded` | 2 seconds | 2 seconds |
| Control, catalog version 7: `Succeeded` after the request | 12.9 minutes | 22.1 minutes |
| 50 validation rows, correct by the automatic score: your model and version 7 | 44 and 39 | 45 and 39 |
| 50 validation rows, answers that end like the training data: your model and version 7 | 50 and 0 | 50 and 0 |
| 50 validation rows, mean answer length in completion tokens: your model and version 7 | 121.1 and 311.2 | 123.1 and 312.3 |

- **Training time.** Both runs used the same data files (same SHA-256), settings, seed and package versions. Almost all of the difference lies before the second optimizer step, in the first validation pass and the first step; steps 2 to 56 took 3.4 and 3.3 seconds per step. The records do not show why. A cause that fits but was not checked: `flash-linear-attention` compiles its Triton kernels when they are first used and keeps them in the home folder (`~/.triton/cache`, which the scripts leave unchanged), on the OS disk, which keeps its content when the virtual machine is deallocated, while `/nvme` is empty after each start. If that is the cause, a first run on a new virtual machine takes about as long as on 18 December.
- **Training is not bit-for-bit repeatable.** Optimizer step 1 had the same loss on both days; from step 2 on the losses differ in the fourth decimal place, and the validation loss after epoch 2 was 0.410, against 0.408 on 18 December. So the merged model of 19 December has slightly different weights from that of 18 December. On the 50 rows, its automatic verdict was the same as on 18 December in 47 rows. The unchanged catalog model, deployed again, gave the same verdict as on 18 December in 48 rows and the same answer, word for word, in 39.
- **Step 4 and step 5.** `examples/chat.py` got an answer from `byow-merged`, served model `qwen--qwen3.8-27b`, 62 completion tokens. `delete_deployments.py` wrote `cleanup PASS`: your model's deployment was gone 248 seconds after the deletion request, the control's after 165 seconds, and the account's list of Managed compute deployments read back empty.
- **Cost at list price.** At most 13.56 USD: the virtual machine 1.99 USD for 13 minutes from the start request to the end of deallocation (9.07 USD per hour, Spain Central), and Managed compute between 4.08 and 11.57 USD for the two deployments (7.91 USD per hour each, East US 2), counted as for result 7: from `Succeeded` to the deletion request, and from the accepted create request until the deployment was gone.
- **Not run again:** step 6, `try_unmerged_adapter.py`.

## Download check script

`download/check_download.py` ran for [result 8](RESULTS.md#an-adapter-trained-in-foundry-can-it-be-downloaded) on 22 December 2026 as it is published here, against the project of the second test, named with `--project-endpoint`. It reads the project's models with `project_models()` of `infra/foundry.py`, sends each credentials request through its `http()` with a token of the Azure CLI's sign-in, and writes `runs/download/download_check.json`.

- **The published result.** [`download/results/download_check.json`](../download/results/download_check.json) is the run's file with 121 replacements: the project endpoint once; the account and the project in 24 model IDs; the storage account in 24 addresses; the container in 24 addresses; and the 4 model ID prefixes that the service gave the 4 trainings, 48 times, now `model_<training 1>` to `model_<training 4>` in the order of the file. An export script applies them and checks that undoing them gives back the run's file. No other value was changed.
- **Before the run.** Two runs earlier that day, with drafts of the script, sent the same 24 requests and got the same answers; the drafts printed and stored the answers in another layout.
### Repeat result 8: check whether an adapter can be downloaded

Under a minute, read-only. "Step N" below means the [Steps](../README.md#steps) of the README.

This repeats [result 8](../README.md#result-8-an-adapter-trained-in-foundry-cannot-be-downloaded) in your project, after step 3. For each model that Foundry training registered there, it asks for read credentials to the model's storage with the three forms of its address and records the answers. It only reads: it creates and changes nothing and starts no compute, and a credential that Foundry returns is neither printed nor saved, only its permissions and expiry.

```powershell
python download/check_download.py --resource-group <name>
```

`--project-endpoint <URL>` checks another project instead, and `--model <model name>` only the models you name. The output of the run of result 8, which named the project of the second test with `--project-endpoint`, with the account values replaced as in the run's record, [`download/results/download_check.json`](../download/results/download_check.json):

```text
<time> Project https://<account>.services.ai.azure.com/api/projects/<project>: 8 model(s), 8 to check
[... the same 5 lines for each of the first 7 models ...]
<time> model_<training 4>-final version 1: weightType LoRA, managedBy FineTuning, systemManaged True
<time>   credentials for the address in its record: refused with HTTP 400 'UserError': 'BlobUri is invalid for the asset in request. assetId azureai://accounts/<account>/projects/<project>/models/model_<training 4>-final/versions/1, blobUri https://<storage account>.blob.core.windows.net/<container>/model_<training 4>/sampler_weights/final'
<time>   credentials for the same address with a trailing slash: refused with HTTP 400 'UserError': 'BlobUri is invalid for the asset in request. assetId azureai://accounts/<account>/projects/<project>/models/model_<training 4>-final/versions/1, blobUri https://<storage account>.blob.core.windows.net/<container>/model_<training 4>/sampler_weights/final/'
<time>   credentials for the container of that address: refused with HTTP 400 'UserError': 'BlobUri is invalid for the asset in request. assetId azureai://accounts/<account>/projects/<project>/models/model_<training 4>-final/versions/1, blobUri https://<storage account>.blob.core.windows.net/<container>'
<time>   model_<training 4>-final: cannot be downloaded: no form of its address got read credentials

RESULT: 0 of 8 model(s) can be downloaded   details: runs/download/download_check.json
```

`model_<training 4>-final` is adapter B. Each model gets the same five lines; the exit code is 0 whether a model can be downloaded or not, and `runs/download/download_check.json` holds every answer.

When this script stops:

| You see | Do |
|---|---|
| `--model <model name>: the project has no model with this name` | copy a name from the list at the end of the message |
| `The project has no model registered by Foundry training` | train an adapter first (step 3), or name a project that has one with `--project-endpoint` |

## How answers are scored

Every reference answer of the sample data ends with `#### <number>!!!`. The automatic score takes the number after `####` when the answer has the marker, otherwise the last number in the answer, and compares it with the reference number.

This score is wrong for a correct answer that ends with another number. Row 5 of the validation file asks how many days one amoeba needs to become 16 amoebae; the reference answer is 8. The base model's answer ends `It will take **8** days for one amoeba to divide into 16 amoebae.` It is correct, and its last number is 16. The base model often closes with such a sentence; the adapter mostly ends with the number.

For the comparison in the README, every row that an automatic check marked wrong for either side was therefore read: 12 rows of 50.

| | Base model | Base model + GSM8K adapter |
|---|---|---|
| Correct by the automatic score | 39 of 50 | 45 of 50 |
| Correct answers the automatic score missed | 5 | 1 |
| Correct after reading | 44 of 50 | 46 of 50 |
| Rows still wrong (row numbers start at 0) | 9, 13, 24, 27, 33, 36; rows 13 and 27 were cut off at the 800-token limit | 9, 11, 13, 24 |

The two sides disagree on 4 rows: the adapter alone is correct on rows 27, 33 and 36, the base model alone on row 11. A two-sided sign test on 3 against 1 gives p = 0.625, so these 50 rows do not show a difference in accuracy. A second automatic check that looks for a final answer (the marker, a boxed number, the last bold number, "the answer is") was used only to choose rows for reading.

To score your own comparison, read `verify-rows-<time>.jsonl`: each line holds the row number, the deployment, the answer, the number the scorer took and the reference number.

## How the numbers in the README were measured

The test topology of each test is shown in [RESULTS.md](RESULTS.md): under [adapter A](RESULTS.md#adapter-a-managed-training-first-test) for the first test and [adapter B](RESULTS.md#adapter-b-programmed-training-second-test) for the second. All clocks are on the test client.

| Number | How it was taken |
|---|---|
| Training settings | read back from the job object: seed 42 (typed into the wizard), `n_epochs` 2, `batch_size` 128 and learning rate multiplier 1 (service defaults; **Number of epochs** and **Learning rate multiplier** were left on Default in the wizard) |
| Training job duration | `finished_at` minus `created_at` of the job object; it includes queueing and preprocessing |
| Training steps and their duration | the job's results file: 6 rows, `train_runtime` of the last row |
| Billed training tokens | the job event "Training tokens billed"; the job object's `trained_tokens` field shows a different, smaller number (163,164) |
| Target and adapter deployment time | from the accepted request to the first read that showed `Succeeded`, as seen by a polling client |
| Order of the two sides | one after the other, base model first, in one session on the same target deployment; the two sides were not interleaved |
| Answer length | `usage.completion_tokens` of each non-streamed answer; the mean over the 50 rows |
| Time to first token | from sending the request to the first streamed token, reasoning or answer; it includes the network and the prompt processing |
| Tokens per second | (completion tokens − 1) ÷ (time of the last chunk − time of the first token); completion tokens include reasoning tokens |
| Prices | the public Azure Retail Prices API, meters `Mngd H100_80GB Gl` and `Qwen38 27b SFT Gl 1M Tokens`, in USD |
| Second test: Programmed Training settings | read from the configuration that the loop saved before its first step: batch size 16, 2 epochs, learning rate 0.0001 with a linear schedule, LoRA rank 32, seed 42, at most 2,048 tokens per row. The 449 rows give 28 batches per epoch, so each epoch trains 448 rows and leaves 1 out |
| Second test: learning rate of both runs | the value logged at every optimizer step: the 6 values in the job's result file and the 56 values in the loop's metrics file all lie on a straight line from 0.0001 at the first step to zero one step after the last |
| Second test: validation loss | computed by the loop: the mean negative log-likelihood per answer token over the 50 validation rows (6,170 answer tokens), in a forward pass that does not update the adapter, before the first step, after 28 steps and after all 56. The Managed Training values are the `eval_loss` column of the result file of the job submitted in the portal, whose adapter is adapter A |
| Second test: token counts and cost | counted by the loop from the batches it sent: 219,652 training tokens in 56 steps and 36,042 tokens in 3 validation passes. The cost is the training tokens at the list price of the meter `Qwen38 27b Train Gl 1M Tokens`. Whether this meter is the one applied, how validation passes are charged and the bill itself were not checked |
| Second test: duration of the training | the loop's wall clock for the 56 steps and the 3 validation passes (363 seconds), and the time from starting the script to its exit (532 seconds), which adds preparing the data, creating the session and closing it |
| Second test: first call after `Succeeded` | a process on the test client sent one chat call about every 30 seconds, the first one 6 seconds after the first read that showed `Succeeded`. 25 calls returned HTTP 404 `The specified endpoint does not exist` (17 on `/openai/v1/chat/completions`, 8 on two other routes tried along the way); the call at 553 seconds returned HTTP 200 |
| Second test: scoring of the base model | the automatic score marked 11 answers wrong. 8 of them were identical in text to answers read in the first test and kept that reading; the other 3 were read: 2 were cut off at the 800-token limit, 1 gives another number than the reference |
| End-to-end run | the scripts' own output, saved per step: the start and exit time of each command, the `Succeeded (<n> min)`, `Succeeded (<n> s)` and `gone (<n> s)` lines and the `verify.py --full` lines; the answer counts come from the rows that `verify.py --full` saved. The portal job's numbers come from its job object, events and result file, the session's from its metrics file |
| Result 5: deployment templates and their settings | `compare_templates.py templates` reads them from the `azure-huggingface` registry of the model catalog with an Azure Resource Manager token of the signed-in user: the registry's discovery record, the model's version record, which names its templates, and each template's record. The setting shown is the template's environment variable `AZ_VLLM_SPECULATIVE_CONFIG`. Learn describes what a template pins and where the portal shows a template's ID, not these records; whether the portal shows the setting was not checked |
| Result 5: what Learn says about speculative decoding | four pages read on 4 December 2026, each last updated on 17 November 2026: the Managed compute overview, the how-to for deploying, the page on production workloads and the adapter deployment overview. None contains "speculative", "MTP" or "multi-token" |
| Result 5: templates in the whole catalog | counted on 3 December 2026 by a script that is not part of this repository, and again on 4 December 2026 with the same 49 templates. It read the same records for the latest version of all 154 models of the registry: 449 templates, 49 of them with the setting, in 22 models; none of the 4 templates that serve LoRA adapters has it. [Speculative decoding across the catalog](RESULTS.md#speculative-decoding-across-the-catalog) lists them per model with the `method` and `num_speculative_tokens` of `AZ_VLLM_SPECULATIVE_CONFIG`; a template's card is the `description` of its record |
| Result 5: time to `Succeeded` and to the first HTTP 200 | from the accepted create request to the first read that showed `Succeeded`, with one read every 20 seconds; then one short chat call, repeated every 15 seconds until it returns HTTP 200, timed from that read to the answer |
| Result 5: tokens per second and time to the first token | per streamed request, as in the two rows above on the first token and on tokens per second. One request at a time: the median of the 9 requests, and per prompt the median of its 3 requests. 8 at once: the median over the answered requests of the 2 rounds, 16 when all are answered. All 54 single requests of the two runs ended at the 600-token limit, 51 of them with reasoning tokens only |
| Result 5: cost per million output tokens | list price per hour ÷ (8 × the median tokens per second per request with 8 at once × 3,600) × 1,000,000. It assumes 8 busy streams at all times and counts reasoning tokens as output |
| Result 5: list prices and the cost of a run | the Azure Retail Prices API, meters `Mngd A100_80GB Gl`, `Mngd H100_80GB Gl` and `Mngd H200_141GB Gl`, in USD per GPU-hour. The cost of a run is each deployment's time × its price, counted once from `Succeeded` to the delete request and once from the accepted create request to the read that no longer found the deployment. The bill was not read |
| Result 5: difference between the two runs | per template, the difference between the two runs' medians as a percentage of run 1's median |
| Result 6: the runs | two runs on 4 December 2026 with the scripts in `levers/`, from the test client in Japan East against the account in East US 2; every deployment was created with the request of result 5 and its own template |
| Result 6: load | per level, 1, 8, 32, 64 or 128 workers each send one streamed request after the other for 60 seconds, up to 600 tokens. Total tokens per second: the output tokens of the answered requests that fall inside the 60 seconds, divided by 60; a request's tokens count in proportion to the part of its span from first to last token that lies inside. Tokens per second of one answer and time to the first token are taken per request as in the rows above, then the median, p90 and longest over the answered requests. A request is answered when it returns HTTP 200 with output tokens |
| Result 6: p90 and p99 | the value at position ⌊q × n⌋ of the n sorted values, counting from 0, without interpolation |
| Result 6: cost per million output tokens | the deployment's list price per hour ÷ (total tokens per second × 3,600) × 1,000,000. Unlike result 5 it uses the measured total of all requests; reasoning tokens count as output |
| Result 6: prefix caching and routing | the tokens served from cache are `usage.prompt_tokens_details.cached_tokens` of each response; a follow-up found its start cached when at least half of its prompt tokens were served from cache. The instance that answered is the response header `azureml-model-session` |
| Result 6: a long prompt while answers stream | the arrival time of every streamed chunk of the 16 answers is recorded. A gap between two chunks counts as during a long prompt when it overlaps the time from sending that prompt to its first token, otherwise as outside; p99 and the longest gap are taken over each kind. The speed of the streaming answers is the median tokens per second of the answers whose stream overlaps such a wait, against the median of the others |
| Result 6: GSM8K with FP8 | the 50 validation questions of this repository, not streamed, up to 800 tokens, scored with the automatic score of [How answers are scored](#how-answers-are-scored); the answers were not read |
| Result 6: cost of the runs | as in result 5: each deployment's time × its list price, once from `Succeeded` to the delete request and once from the accepted create request to the read that no longer found the deployment. The bill was not read |
| Result 6: expected values of KV-cache quantization and AMD's kernels | not measured. The keys and values per token are computed from the model card of Qwen3.8-27B in the catalog, as its version record read on 4 December 2026 gives it: 64 layers, 16 of them gated attention with 4 KV heads of head dimension 256; × 2 for keys and values × the bytes per value. AMD's figure is quoted from its ROCm documentation. Which templates set `AZ_VLLM_KV_CACHE_DTYPE`, `VLLM_ROCM_USE_AITER` and `AZ_VLLM_ATTENTION_BACKEND`, and whether two templates of one model on the same GPUs differ only in one of them, comes from the template records of 4 December 2026 |
| How the cost is calculated: formulas and list prices | the formulas of the Learn page [Manage fine-tuning costs](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/cost-management). The prices come from the Azure Retail Prices API on 14 December 2026, Global meters in USD: `<model> SFT Gl 1M Tokens` and `<model> SFT Dev 1M Tokens`, `<model> RFT Gl Unit`, and for Programmed Training `<model> Prefill Gl 1M Tokens`, `<model> Cd Prefill Gl 1M Tokens`, `<model> Sample Gl 1M Tokens` and `<model> Train Gl 1M Tokens`, where `<model>` is `Qwen38 27b`, `Qwen36 35b`, `Muse Glimmer` or `GPT OSS 120b`; `Mngd <GPU> Gl` per GPU-hour; for the serverless example `Qwen3 32B FT Deployment Hosting Unit`, `Qwen3 32B-IN-FT Tokens` and `Qwen3 32B-Out-FT Tokens`. Each of these meters has one price in every region that lists it, except the three Qwen3-32B meters, which are higher in 2 of 38 regions |
| Data Zone prices | the Azure Retail Prices API on 3 December 2026: the meters `Mngd A100_80GB Dz`, `Mngd H100_80GB Dz`, `Mngd H200_141GB Dz` and `Mngd MI300_192GB Dz`, each with one price in 9 regions of the United States and a higher one in 20 other regions, effective 1 December 2026. Whether a Data Zone deployment can be created in each of those regions was not tested |
| Result 7: training | `byow/train_lora.py` writes the training loss of every step and the validation loss before the first step, after 28 steps and after 56 to `train_log.jsonl` and `train_summary.json`: the mean negative log-likelihood per answer token over the 50 validation rows (6,176 answer tokens), in a forward pass that does not update the adapter. The duration is the script's own clock from its start to its end, model loading and the three validation passes included |
| Result 7: merge check | `byow/merge_lora.py` writes `merge_check.json`: the tensor names, shapes and data types against the base model's, the 943 tensors without an adapter compared with the base model's, the 7 configuration and tokenizer files compared byte for byte, and the validation loss of the merged model computed as in training |
| Result 7: upload and registration | the upload's size and duration are AzCopy's own summary; the registration time runs from the registration request to the first read that listed the version; the validation result is the version's `artifactProfile` as the project returned it |
| Result 7: deployment | as for the other deployments: from the accepted create request to the first read that showed `Succeeded`, one read every 30 seconds, then one short chat call every 20 seconds until HTTP 200. The cause of the failed first attempt comes from the Azure activity log of the resource group, because the deployment's record shows only `Failed` |
| Result 7: comparison and cost | `held_out()` of `infra/verify.py` on the 50 validation rows, as in the adapter sections, against two deployments of the same template; scored automatically, the answers were not read. The cost of the virtual machine is its hours from the start request to the end of deallocation times the list price of `NC40ads H100 v5` in Spain Central from the Azure Retail Prices API, an upper bound; the cost on Managed compute is counted as in result 5 |
| Result 7: unmerged adapter | the LoRA target deployment is timed as the other deployments. Once it had answered, one adapter deployment request, the `PUT` of `adapterDeployments` with API version `2026-09-15-preview` that `infra/foundry.py` sends, named the `LoRA` version and the target; its HTTP status and body are recorded as returned |
| Result 8: requests and answers | `download/check_download.py` as published: one list of the project's models, then, for each model whose record says `managedBy` `FineTuning`, the credentials request with the three forms of its address; status, error code and message as the service returned them. Which training registered each model comes from the records of those trainings, which are not published |
| Result 8: duration | `finished` minus `started` in the result file: the 24 credential requests, after the list |
| Result 8: where the files lie | the storage account and container in the 8 addresses; the storage accounts of the project's subscription, listed with the Azure CLI on 22 December 2026; the storage account in the records of the first test's adapters, which are not published |
| Result 8: the SDK | `azure-ai-finetuningsessions` 1.0.0b1, downloaded from PyPI on 22 December 2026 and not installed: the 12 distinct request paths in its code and the fields of its checkpoint record |
| Result 8: the identity's roles | the Azure CLI's list of the role assignments of the managed identity, read on 22 December 2026 |

The speed test in the README used this prompt, in Chinese: "请用中文写一段约 300 字的说明：企业在 Azure 上用 Managed Compute 部署开源模型时，怎样根据业务量选择 GPU 型号和实例数。" `verify.py --full` sends the same prompt.

## Observations that differ from the documentation or have no known cause

- **The response's `model` field.** The [how-to](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute) says a response returns the adapter deployment's name in `model`. The adapter's responses carried an internal ID of the form `rp-<hash>-1`. `verify.py` therefore checks only that it differs from the base model's value.
- **Jobs submitted through the API in a new project.** In two regions, 3 of 3 jobs submitted through the API in a project that had never run a portal-submitted job succeeded without registering an adapter in the project. Jobs submitted in the portal registered (2 of 2), and API jobs submitted afterwards in the same project registered (3 of 3). The cause is not known.
- **HTTP 404 after `Succeeded`.** Two target deployments created 23 and 33 seconds after a deletion emptied the account reached `Succeeded` and returned HTTP 404 to model calls. They still did at the last call before they were deleted, 18 and 23 minutes after `Succeeded`. One created 8 hours after a deletion answered after 8 seconds. In the second test the target was created in an account that held no deployment, and in which the test had deleted nothing. It also returned HTTP 404 after `Succeeded`, for 553 seconds, and then answered every call. So a 404 right after `Succeeded` can be temporary and does not need a deletion shortly before. Whether the two earlier targets would have answered after a longer wait is not known. The failure was not reproduced on purpose, and nothing between those gaps was tested; the 60-minute wait in `up.py` is a precaution. `up.py` repeats the first call for 10 minutes before it stops; the 553 seconds of the second test came close to that limit. In the end-to-end run the target was created in a new account, and its first call, 68 seconds after `Succeeded`, was answered.
- **A list whose first page is empty.** In the subscription of the end-to-end run, the Azure Resource Manager list of the accounts in the resource group returned an empty first page with a `nextLink`, and the account on the page it named. `infra/foundry.py` read only the first page then, so `training/programmed_training_sft.py` stopped at 3/5 with `No Foundry account created by this repository in resource group`. The scripts now follow `nextLink` to the last page, which an offline test covers; the session of the run started after that fix.
- **A Programmed Training session in the list of training jobs.** In the end-to-end run the session appeared in the project's list of training jobs as `session_<id>` with status `succeeded`, and its Managed compute option named the final checkpoint. Run offline on that saved list, the selection of `up.py` picks the checkpoint without `--adapter-model` as `qwen38-lora-<the last 8 characters of the session ID>`, and with the option only under its label.
- **A slower adapter deployment.** Adapter deployments reached `Succeeded` in 64 seconds (first test, 2 adapters), 78 seconds (second test) and 68 seconds (first adapter of the end-to-end run). The second adapter of the end-to-end run took 338 seconds. The cause is not known.
- **Base-model version of a target.** An adapter deployment request for an adapter trained on model version 3 was accepted on a target that ran version 7. That target never answered model calls, so the effect of such a pairing is unknown. `up.py` creates the target on the version the adapter names and sets `NoAutoUpgrade`.
- **An HTTP 500 and a slow request on one template.** In the template comparison of 3 December 2026, the A100 template returned HTTP 500 `Failed to serve inference request` to 1 of 16 concurrent requests, and one of its 9 single requests streamed at 24.1 tokens per second, half the rate of the other eight. The comparison of 4 December 2026 showed neither. The cause is not known.
- **Long waits for the first token, under load on every template.** In the two template comparisons, 4 of the 99 answered requests on the A100 and H200 templates, which use MTP, waited 3.7 to 17.2 seconds for the first token; the 50 on the H100 template waited at most 0.99 seconds. The load measurement of result 6 found such waits on all three templates: at 8 concurrent requests the longest wait was 19.7 seconds on the A100 template, 10.0 on the H100 template and 16.9 on the H200 template, while the medians stayed between 0.9 and 1.7 seconds. So the waits are not tied to MTP. The cause was not examined. See [Deployment templates and speculative decoding](RESULTS.md#deployment-templates-and-speculative-decoding) and [Load: 1 to 128 concurrent requests](RESULTS.md#load-1-to-128-concurrent-requests).
- **A quota reading that counts a GPU no deployment uses.** Before both template comparisons, the quota reading for `A100_80GB` on Global managed compute showed 1 GPU in use. A listing of every Foundry account of the subscription, taken on 3 December 2026 before the first comparison, found no Managed compute deployment. The cause is not known. The scripts take the free quota as the limit minus this reading.
- **Base model information through the Python SDK (result 7).** Learn's Python example registers own weights with `project.beta.models.create(..., base_model=...)`. In `azure-ai-projects` 2.12.1, the latest version on 18 December 2026, that call sends the base model as a top-level `baseModel` field. A version registered with that request body had no base model in its record (`derivedModelInformation` empty), and its deployment was refused with HTTP 400 `Custom model '<name>' does not have base model information`. A version registered with the request body of `azd ai models create`, which sends `derivedModelInformation.baseModel` and the tag `baseArchitecture`, kept its base model and deployed.
- **A deployment sent seconds after registration (result 7).** Sent 23 seconds after the version was registered, the deployment request was accepted and the deployment read `Failed` 155 seconds later. The deployment record gives no reason; the Azure activity log of the resource group does: `ByowSnapshotMaterializationFailed`, "has no usable reserved hash reference". Learn's troubleshooting table says that integrity processing can still be running after a large model is registered, and to wait and retry. After the failure, all 11 create requests sent under the same deployment name in the next 6.5 minutes returned HTTP 409 `RequestConflict` ("Another operation is in progress"), while the record kept showing `Failed`; a request under a new name was accepted.
- **Validation of Qwen3.8-27B weights (result 7).** The base-model comparison returned `validated_with_warnings`: package, weight structure and tokenizer passed, and the configuration check gave the finding `GenericArchitectureRules`, "No architecture-specific rules exist for this model definition; it was compared with the generic structural rules."
- **An unmerged adapter refused with `Base model not found.` (result 7).** Registered as `LoRA` with `derivedModelInformation.baseModel` naming version 7, the adapter was listed with category `DataOnly` and no base-model comparison. Sent as an adapter deployment to a LoRA target of version 7 that had answered a chat call, it was refused with HTTP 400 `Base model not found.`, although the version's record names its base model. Learn says this preview cannot import adapters of your own; the message does not say so.

## What has not been tested

- `infra/up.py --train-api` against Azure. The other commands of the Steps ran end to end on 24 November 2026; see [The Steps run end to end](RESULTS.md#the-steps-run-end-to-end).
- Linux and macOS; Python versions other than 3.13.
- Regions other than East US 2 for the deployment.
- A user who holds Foundry User on the account only. The tests ran as Owner of the subscription with Foundry User at subscription scope.
- More than 2 adapters on one target, and more than 1 instance of a target with adapters. Concurrent requests on a target with adapters were measured only in result 6: 8 and 32 streams to the base model, to one adapter and to a mix, and 64 streams to the mix.
- Reading the answers of the end-to-end run by hand: its numbers of correct answers are the automatic score only.
- `training/programmed_training_sft.py` in a subscription without the Programmed Training approval, and run by a user who holds Foundry User only. The second test ran as Owner of the subscription with Foundry User and Azure AI Developer on the account.
- The cookbook installation commands of step 3 as the README gives them. They are the commands of the cookbook's quickstart; the cookbook environment of the test client existed before and was not rebuilt from them.
- The cookbook's own deployment route for a Programmed Training checkpoint (`scripts/deploy_to_foundry.py`, target `Fireworks`).
- Managed Training settings other than the defaults, including batch size 16; Programmed Training settings other than those in the table above; data other than the two sample sets.
- Speculative decoding on its own. No two templates of the model differ only in that setting, and the create request has no property for it, so the comparison is between templates.
- The MI300X templates of the model, and its two-GPU templates other than the 2 × H100 and 2 × A100 templates that result 6 used. `compare_templates.py run` on any other model: for another model only `compare_templates.py templates --model` ran; result 6 compared two templates of Qwen3.6-27B with its own scripts.
- `compare_templates.py stop` with a deployment to delete, the hard stop after `--max-minutes`, and the three time limits that end a deployment without a measurement: no run reached them.
- Answers longer than 600 tokens on the compared templates, apart from the two requests of the 90-second check in result 6; whether the answers have the same text with and without speculative decoding. Result 6 measured these templates with up to 128 concurrent requests, and the H100 template with 2 instances.
- The scripts in `levers/` against Azure as they are laid out in this repository. They ran on 4 December 2026 from the runs' own folders; here they read the account from three environment variables and import the library from `infra/`, which only the offline tests exercise.
- In result 6: MTP, KV-cache quantization or chunked prefill switched on and off on one template; more than 2 GPUs per instance or more than 2 instances; 128 concurrent requests on 2 instances; the H200 template in run 2; reading the GSM8K answers of the FP8 comparison.
- Data Zone deployments.
- A test client in the region of the account: the template comparison and the runs of result 6 ran from Japan East against an account in East US 2.
- In result 7, `azd ai models create` itself and registration through `project.beta.models.create`: the run made the three calls that the azd extension makes, split between a signed-in machine and the virtual machine.
- Bring your own weights with another base model, another template of Qwen3.8-27B, more than one instance, Data Zone, or weights copied from Azure Blob Storage through a SAS URL.
- `download/check_download.py --resource-group`: the run of result 8 named its project with `--project-endpoint`.
- In result 8: adapters of other base models, such as gpt-oss-120b; another identity or role than a managed identity with Contributor on the subscription; projects in other tenants; whether Microsoft support can export an adapter on request.
- The scripts in `byow/` on a virtual machine other than `Standard_NC40ads_H100_v5` in Spain Central, and `try_unmerged_adapter.py` as published: on 19 December 2026 steps 1 to 5 ran with the published scripts and the commands of Repeat result 7, step 6 only in the run of result 7, with the author's values written in its script.
