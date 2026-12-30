# Results: test setup, method and full tables

[中文](RESULTS_CN.md) · back to the [README](../README.md)

This page holds the setup, the method, the full tables and the limits behind the eight results under [Results](../README.md#results) in the README. How each number was taken, and the commands that repeat the checks, are in [TESTING.md](TESTING.md).

## Test setup

Two tests in East US 2, each in its own Foundry account with its own target deployment: Qwen3.8-27B model version 3 with the LoRA template on Global managed compute, one instance with 2 × H100 80 GB. Both used the GSM8K sample of this repository (449 training rows, 50 validation rows) and LoRA rank 32.

- **First test, 22 and 23 November 2026: adapter A, Managed Training.** A supervised fine-tuning job with the default training settings and seed 42, submitted in the portal; its adapter is adapter A. The same data and settings were also submitted through the API; that job is timed under [Time and cost of each run](#time-and-cost-of-each-run), and its adapter was not deployed. A second adapter, trained with the same settings on `Text-Bug-Detection`, another sample set of [`microsoft-foundry/fine-tuning`](https://github.com/microsoft-foundry/fine-tuning), was deployed on the same target deployment and was not compared. The comparison and the speed test below are those of adapter A.
- **Second test, 23 November 2026: adapter B, Programmed Training.** A training loop on the test client, in another account whose subscription has Programmed Training access.
- **End-to-end run, 24 November 2026: the Steps of the README.** Both trainings again, in a new resource group and a new account in East US 2, with both adapters on one target deployment; see [The Steps run end to end](#the-steps-run-end-to-end).
- **Template comparison, 3 and 4 December 2026: result 5.** Two runs of `infra/compare_templates.py` in the Foundry account of the first test, with three single-GPU deployment templates of model version 7 and no adapter; see [Deployment templates and speculative decoding](#deployment-templates-and-speculative-decoding).
- **Speed levers, 4 December 2026: result 6.** Two runs of the scripts in [`levers/`](../levers/), in the same account: load, prefix caching, two instances and adapters in run 1; tensor parallel 2, a long prompt, FP8 weights, sampling settings and the 90-second timeout in run 2; see [Speed levers](#speed-levers).
- **Bring your own weights, 18 December 2026: result 7.** An adapter trained with the scripts in [`byow/`](../byow/) on an Azure virtual machine with one H100, merged into the base model, registered as full weights in a project in East US 2 and deployed on Global managed compute with the base model's 1 × H100 template; see [An adapter trained outside Foundry](#an-adapter-trained-outside-foundry-bring-your-own-weights).
- **Download check, 22 December 2026: result 8.** [`download/check_download.py`](../download/check_download.py) asked for read credentials to the storage of every model that Foundry training had registered in the project of the second test: 8 adapters from Managed Training and Programmed Training; see [An adapter trained in Foundry: can it be downloaded](#an-adapter-trained-in-foundry-can-it-be-downloaded).

## Adapter A: Managed Training, first test

**Question.** Does the adapter deployment's name reach a different model than the target deployment's name, and what does an adapter trained on 449 rows change?

<img src="../images/test-topology-en.png" width="900" alt="Test topology. Test client: a Windows laptop outside Azure with Python 3.13 and a Microsoft Entra token from Azure CLI; 4 requests at a time for the 50-row comparison, 1 streamed request at a time for the speed test. It calls the account endpoint of a Foundry account in East US 2 over HTTPS. The endpoint forwards to the target deployment: Qwen3.8-27B model version 3 with the LoRA template on Global managed compute, 1 instance with 2 H100 80 GB GPUs, serving the base model and the GSM8K adapter of LoRA rank 32. The region where the GPUs run was not established by these tests. All clocks are on the test client.">

**Method.** The input is the 50 rows of `chat_validation.jsonl`, the same pinned file that `up.py` uploads. Each row's system and user turns were sent unchanged, and the reference answer was held back. Every row went once to the base model (`model` = the target deployment's name) and once to the GSM8K adapter (`model` = the adapter deployment's name): 100 calls, 4 at a time, with `temperature` 0, `reasoning_effort` `"none"` and `max_tokens` 800. The `model` field was the only difference between the two sides. Answers were scored on the test client in two ways: automatically, by comparing the last number in the answer with the reference answer, and by reading every row that an automatic check marked wrong for either side (12 rows). The speed test sent the same prompt 3 times per side, one streamed request at a time, with reasoning left at its default and `max_tokens` 600.

| Measured on the 50 validation rows | Base model (target deployment's name) | Base model + GSM8K adapter (adapter deployment's name) |
|---|---|---|
| Rows answered with HTTP 200 | 50 of 50 | 50 of 50 |
| Answers identical to the other side's | 0 of 50 | 0 of 50 |
| Mean answer length, completion tokens | 310.2 | 158.7 |
| Answers cut off at the 800-token limit | 2 of 50 | 0 of 50 |
| Answers that contain the training data's `####` marker | 0 of 50 | 6 of 50 |
| Answers that end like the training data (`#### <number>!!!`) | 0 of 50 | 0 of 50 |
| Correct, automatic score (last number in the answer) | 39 of 50 | 45 of 50 |
| Correct, after reading the 12 flagged rows | 44 of 50 | 46 of 50 |

| Streaming speed: the same prompt 3 times per side, one request at a time | Base model | Base model + GSM8K adapter |
|---|---|---|
| Tokens per second after the first token (reasoning and answer tokens) | 72.5 / 72.1 / 72.6 | 53.4 / 53.4 / 53.4 |
| Seconds to the first streamed token (reasoning or answer) | 2.16 / 1.15 / 1.28 | 1.63 / 1.38 / 1.30 |

What the numbers mean:

- **The adapter is active.** No answer is identical between the two sides, the adapter's answers are about half as long (158.7 against 310.2 completion tokens), and only the adapter uses the `####` marker. The response's `model` field differs too: the base model reports `qwen--qwen3.8-27b`, the adapter an internal ID of the form `rp-<hash>-1`, not the deployment name.
- **Accuracy is not shown to differ.** After reading the flagged rows, the base model has 44 correct answers and the adapter 46. The adapter alone is correct on 3 rows and the base model alone on 1; a two-sided sign test on those 4 rows gives p = 0.625. The automatic score of 39 against 45 overstates the gap: it takes the last number in the text, and 5 correct base-model answers end with a sentence that contains another number, as in the row-7 example under [result 4](../README.md#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right) in the README ("in 2 hours").
- **The format is learned in part.** The sample job takes 6 optimizer steps (449 rows, 2 epochs, batch size 128). The adapter picked up the short style, used the marker in 6 of 50 answers and never produced the complete ending.
- **The adapter costs speed.** On this prompt the same GPUs generated 53.4 tokens per second with the adapter against 72.5 for the base model, about 26% fewer. The first token arrived after 1.15 to 2.16 seconds on both sides.

Limits: one adapter, one training seed, 50 rows, one request per row, one target deployment, one client; the two sides were measured one after the other (base model first), not interleaved. The speed test is a single-user measurement, not a capacity test; its token counts include reasoning tokens, and one of the six answers consisted of reasoning only. Scoring details are in [`TESTING.md`](TESTING.md).

## Adapter B: Programmed Training, second test

**Question.** Does an adapter trained with Programmed Training deploy on Managed compute like one from a Managed Training job, and what changes in the answers when the same 449 rows train the adapter for 56 optimizer steps instead of 6?

<img src="../images/test-topology-pt-en.png" width="900" alt="Second test. Test client: a Windows laptop outside Azure with Python 3.13, the Foundry fine-tuning cookbook and a Microsoft Entra token from Azure CLI; it runs the training loop (449 rows, batch size 16, 2 epochs) and the 50-row comparison with 4 requests at a time. Over HTTPS it reaches a second Foundry account and project in East US 2, which hold the Programmed Training session for Qwen/Qwen3.8-27B, the saved checkpoint as a model in the project (LoRA rank 32, base model version 3) and the account endpoint. The endpoint forwards to the target deployment: Qwen3.8-27B model version 3 with the LoRA template on Global managed compute, 1 instance with 2 H100 80 GB GPUs, serving the base model and the Programmed Training adapter. In order: train (56 batches of 16 rows; validation loss 0.91 before and 0.41 after), save the final checkpoint, deploy (target deployment Succeeded after 21 minutes, first HTTP 200 after 553 more seconds; adapter deployment Succeeded after 78 seconds), compare (the 50 validation rows go to the base model, then to the adapter). The region where the GPUs run was not established by these tests.">

**Method.** The second test ran in another Foundry account in East US 2, in a subscription that has Programmed Training access. Training followed the supervised chat-data recipe of the Foundry fine-tuning cookbook ([`programmed_training/docs/custom-data.md`](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/custom-data.md)). A Python loop on the test client read the same two pinned GSM8K files, rendered each row with the cookbook's renderer for this model (`qwen3_8_low_reasoning`) and sent the batches to a training session for `Qwen/Qwen3.8-27B`. That loop is published as [`training/programmed_training_sft.py`](../training/programmed_training_sft.py): the functions that prepare the data and run the session are the ones that ran here. Settings: LoRA rank 32, 2 epochs, batch size 16, a learning rate that starts at 0.0001 and falls linearly to zero, seed 42, loss on the assistant's answer only. Before the first step, after the first epoch and at the end, the loop computed the loss on the 50 validation rows without updating the adapter. It saved the final checkpoint, which the project then listed as a LoRA model (rank 32) on base-model version 3. The model's ID has the same form as the ID of a Managed Training adapter: `azureai://accounts/<account>/projects/<project>/models/<model name>/versions/1`.

Deployment took two requests: a target deployment (`PUT .../managedComputeDeployments/<name>`) with the same template, model version and GPUs as in the first test, then one adapter deployment (`PUT .../adapterDeployments/<name>`) that names the saved model by that ID. In this test a separate script sent the two requests; `infra/up.py --deploy --adapter-model` in [step 4](../README.md#4-deploy-the-target-and-the-adapter-the-gpu-charge-starts) sends the same two. The cookbook has a deployment script of its own, `scripts/deploy_to_foundry.py`, described in [`docs/deployment-and-inference.md`](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/deployment-and-inference.md). At that commit its only target is `Fireworks`, a provisioned deployment that needs a separate preview access; it has no Managed compute target, and this test did not use it.

The comparison repeated the method of the [adapter A section](#adapter-a-managed-training-first-test) on the same 50 rows with the same request settings: 100 calls, 4 at a time, base model first. The automatic score marked 11 answers of the base model wrong: 8 of them were, character for character, answers already read in the first test and kept that reading, and the other 3 were read. It marked 7 answers of the adapter wrong; each ends with `#### <number>!!!`, so the number compared is the adapter's final answer.

| Training on the 449 rows for 2 epochs | Managed Training job (first test) | Programmed Training session (second test) |
|---|---|---|
| Batch size | 128, the service default | 16, set in the loop |
| Optimizer steps | 6 | 56 |
| Learning rate | starts at 0.0001, falls linearly to zero | starts at 0.0001, falls linearly to zero |
| Validation loss on the 50 validation rows, first value reported | 0.91 | 0.91 |
| Validation loss on the 50 validation rows, last value reported | 0.52 | 0.41 |
| Training tokens | 213,000 billed | 219,652 counted by the loop |
| Cost of those tokens at list price, USD | 0.64 | 0.90, an estimate |
| Duration | 5.3 minutes from created to finished | 6 minutes for the loop, 9 minutes from starting the script to its exit |

| Measured on the 50 validation rows | Base model (second test) | Base model + Programmed Training adapter (second test) | For comparison: base model + Managed Training adapter (first test, from the table above) |
|---|---|---|---|
| Rows answered with HTTP 200 | 50 of 50 | 50 of 50 | 50 of 50 |
| Answers identical to the base model's in the same test | not applicable | 0 of 50 | 0 of 50 |
| Mean answer length, completion tokens | 311.2 | 115.7 | 158.7 |
| Answers cut off at the 800-token limit | 2 of 50 | 0 of 50 | 0 of 50 |
| Answers that contain the training data's `####` marker | 0 of 50 | 50 of 50 | 6 of 50 |
| Answers that end like the training data (`#### <number>!!!`) | 0 of 50 | 50 of 50 | 0 of 50 |
| Correct, automatic score (last number in the answer) | 39 of 50 | 43 of 50 | 45 of 50 |
| Correct, after reading the flagged rows | 44 of 50 | 43 of 50 | 46 of 50 |

Row 7 with the answers of the base model and of both adapters is shown under [result 4](../README.md#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right) in the README. The beginning and end of the base model's answer, a little longer than quoted there:

```text
Here is the step-by-step solution:

**Step 1: Calculate the number of questions each girl completed in the first hour.**

*   **Fiona:** Completed 36 questions.
*   **Shirley:** Completed twice as many as Fiona.
    $$36 \times 2 = 72 \text{ questions}$$
[...]
**Answer:**
All three girls completed **324** math questions in 2 hours.
```

What the numbers mean:

- **The adapter deploys and is called like a Managed Training adapter.** The adapter deployment reached `Succeeded` in 78 seconds, and its first call returned HTTP 200. The response's `model` field again carried an internal ID of the form `rp-<hash>-1`.
- **This adapter reproduces the training format in every answer.** All 50 answers end with `#### <number>!!!`. The Managed Training adapter used the marker in 6 of 50 answers and never produced the complete ending. The answers average 115.7 completion tokens, a little over one third of the base model's 311.2.
- **Accuracy is not shown to differ.** The base model has 44 correct answers and the adapter 43. The adapter alone is correct on 2 rows and the base model alone on 3; a two-sided sign test on those 5 rows gives p = 1.0. The automatic score of 39 against 43 undercounts the base model for the reason given in the previous section: 5 of its correct answers end with a sentence that contains another number.
- **The validation loss fell further than in the sample job.** It went from 0.91 to 0.42 after the first epoch and to 0.41 after the second; the 6-step job ended at 0.52. Both start at 0.91, as the same base model on the same 50 rows should if the two services compute the loss in the same way; that was not checked beyond this agreement.
- **The difference between the two adapters is not a verdict on the two approaches.** The two runs share the data, the base model and its version, 2 epochs, LoRA rank 32 and the learning-rate schedule. They differ in batch size, 16 against 128, and so in optimizer steps, 56 against 6. What a Managed Training job does inside (optimizer settings, prompt rendering) is not visible from outside, and Managed Training with batch size 16 was not run.

Limits: one session, one seed, 50 rows, one request per row, base model first and not interleaved. The Managed Training adapter was measured on another target deployment in another account, not side by side with this one; at `temperature` 0 the base model's own answers differed between the two tests on 8 of 50 rows. The speed test was not repeated for this adapter; the Programmed Training adapter of the end-to-end run was measured, [below](#the-steps-run-end-to-end). The cost figures of the second test are estimates from token counts and list prices; its bill was not read.

## The Steps run end to end

**Question.** Do the commands under [Steps](../README.md#steps) work as written in a new resource group, from the first `up.py` to `down.py --all`, with an adapter from each training approach on one target deployment?

**Method.** On 24 November 2026 steps 2 to 7 of the README ran in that order from a fresh clone, in a new resource group in East US 2 in the subscription of the second test, with the default names of the scripts. Step 3 was done both ways: option A in the portal with the display name `gsm8k` and seed 42, option B with `training/programmed_training_sft.py`. Step 4 ran twice: first with `--adapter-model` before the portal job had finished, then again after it, which kept the target deployment and added the second adapter. `verify.py --full` ran once for each adapter, so the base model answered the 50 rows twice. Both adapters were trained anew in this run; they are not adapters A and B. The portal steps were done by browser automation in a separate Microsoft Edge profile, with the clicks and fields that option A describes.

| Step | Command | Result | Took |
|---|---|---|---|
| 2 | `up.py --resource-group <name> --location eastus2` | PASS; Global H100 quota: 0 of 8 GPUs in use; no wait for the role assignment | 2.8 minutes |
| 3, option B | `programmed_training_sft.py --prepare`, then the same command without `--prepare` | PASS; one session, all 56 optimizer steps, 219,652 training tokens, training loss 0.90 → 0.33, validation loss 0.91 before training and 0.41 after each of the 2 epochs | 2.5 minutes, then 8.9 minutes; the loop itself 6.7 minutes |
| 3, option A | the portal steps of option A | succeeded; the job registered its adapter; 6 optimizer steps; validation loss 0.91 → 0.62 → 0.53; 213,000 training tokens billed | 7.1 minutes from created to finished |
| 4 | `up.py --deploy --adapter-model <model>=gsm8k-pt`, before option A had finished | PASS; target deployment `Succeeded` 22.3 minutes after the request; adapter deployment 68 seconds; the first calls returned HTTP 200, no HTTP 404 | 24.9 minutes |
| 4, again | the same command after option A | PASS; target deployment kept; the second adapter deployment took 338 seconds; 2 adapters on the target | 7.0 minutes |
| 5 | `verify.py`, after each run of step 4 | PASS, every check | 15 and 14 seconds |
| 5 | `verify.py --full`, then `verify.py --full --adapter qwen38-lora-gsm8k-pt` | PASS, every check | 3.5 and 3.3 minutes |
| 6 | `examples/chat.py <chat URL> qwen38-lora-gsm8k "A shop sells 12 pens ..."` | a worked solution that ends in 12 dollars, 247 completion tokens | seconds |
| 7 | `down.py` | PASS; 2 adapter deployments and the target deployment deleted | 5.5 minutes |
| 7 | `down.py --all` | PASS; project and account deleted, account purged, resource group deleted | 2.9 minutes |

After the run, a read-back outside the scripts found no resource group, no soft-deleted account, and 0 of 8 GPUs of Global H100 quota in use.

| Measured on the 50 validation rows, both adapters on one target deployment | Base model, first pass | `qwen38-lora-gsm8k`, Managed Training | Base model, second pass | `qwen38-lora-gsm8k-pt`, Programmed Training |
|---|---|---|---|---|
| Rows answered with HTTP 200 | 50 of 50 | 50 of 50 | 50 of 50 | 50 of 50 |
| Answers identical to the base model's in the same pass | not applicable | 0 of 50 | not applicable | 0 of 50 |
| Mean answer length, completion tokens | 310.8 | 149.7 | 311.3 | 117.1 |
| Answers cut off at the 800-token limit | 2 of 50 | 0 of 50 | 2 of 50 | 0 of 50 |
| Answers that contain the training data's `####` marker | 0 of 50 | 6 of 50 | 0 of 50 | 50 of 50 |
| Answers that end like the training data (`#### <number>!!!`) | 0 of 50 | 0 of 50 | 0 of 50 | 50 of 50 |
| Correct, automatic score (last number in the answer); not read by hand | 39 of 50 | 44 of 50 | 39 of 50 | 42 of 50 |
| Streaming speed, tokens per second, runs 1 · 2 · 3 | 71.9 · 72.0 · 71.6 | 53.2 · 53.2 · 53.1 | 71.9 · 71.8 · 71.9 | 53.1 · 53.2 · 53.1 |
| Time to first token, seconds, runs 1 · 2 · 3 | 1.1 · 1.05 · 1.23 | 1.25 · 1.22 · 1.25 | 1.34 · 1.14 · 1.22 | 1.24 · 1.23 · 1.2 |

What the numbers mean:

- **The steps work as written.** Every run of a script under `infra/` and `training/` ended with `RESULT: PASS`, `examples/chat.py` answered, and nothing was left after `down.py --all`. One fix was needed during the run, described below.
- **Both training approaches feed the same GPUs.** The adapter of the portal job and the adapter of the script answered under their own names on one target deployment; the screenshot under [result 3](../README.md#result-3-the-adapters-deploy-on-the-same-gpus) of the README is from this run.
- **The pattern of result 4 repeats on one target deployment.** The Managed Training adapter shortened the answers to 149.7 completion tokens and used the marker in 6 of them; the Programmed Training adapter shortened them to 117.1 and ended all 50 like the training data. The first two tests measured 158.7 and 115.7. Both adapters streamed 53.1 to 53.2 tokens per second against 71.6 to 72.0 for the base model, about 26% fewer, as adapter A did in the first test.
- **No HTTP 404 after `Succeeded`.** The first call, sent 68 seconds after `Succeeded` once the adapter deployment had finished, returned HTTP 200; in the second test the first success came after 553 seconds.
- **The second adapter deployment took 338 seconds**, against 64 to 78 seconds for every other adapter deployment of these tests. The cause is not known.
- **The base model varies at `temperature` 0 on one target deployment as well.** Its two passes, about 4 minutes apart, gave different text on 13 of 50 rows; its automatic score was 39 both times.

**Fixed during the run.** In this subscription the Azure Resource Manager list of the accounts in the resource group came back as an empty first page with a `nextLink`, and the account on the next page. `infra/foundry.py` read only the first page, so the first start of `training/programmed_training_sft.py` stopped at 3/5 with `No Foundry account created by this repository in resource group`; `verify.py` and `down.py` use the same lookup. The scripts now follow `nextLink` to the last page, an offline test covers it, and the training session and every later step ran with the fix; step 2 and the local preparation had passed before it.

**Cost at list price: 7.21 to 13.83 USD.** Training: 0.64 USD for option A (213,000 billed tokens) and about 0.90 USD for option B (219,652 training tokens). The target deployment at 15.82 USD per hour: 5.67 USD for the 21.5 minutes from `Succeeded` to the deletion request, or 12.29 USD for the 46.6 minutes from the creation request until it was gone. Whether the time before `Succeeded` is billed, and the bill itself, were not checked.

Limits: one run, one seed, 50 rows, one request per row; in each pass the base model went first, not interleaved; the answers were not read by hand; `up.py --train-api` and the cookbook installation commands were not part of the run.

## Deployment templates and speculative decoding

**Question.** Can speculative decoding, such as multi-token prediction (MTP), be switched on for a Managed compute deployment, and how fast is a deployment with it?

**Where the setting is.** A Managed compute deployment is created from a model and a deployment template. Learn's overview lists what a template pins (the serving runtime, the accelerator family and count, the context length and runtime-specific tuning) and says: "Choosing a template is the only knob you turn for how a model runs" ([Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)). The Learn pages on Managed compute read on 4 December 2026 do not mention speculative decoding. The template's record in the `azure-huggingface` registry of the model catalog does, in two places. For the A100 template of Qwen3.8-27B, read on 3 December 2026, the description has the row "Speculative decoding: Multi-token prediction with up to 1 draft token per step", and the server's environment variable `AZ_VLLM_SPECULATIVE_CONFIG` holds `{"method":"mtp","num_speculative_tokens":1}`. The H100 template has neither. The request that creates a deployment, as documented in [Deploy open-source models with managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed), has the properties `model`, `deploymentTemplate`, `acceleratorType` and `versionUpgradeOption`, and none for speculative decoding. `infra/compare_templates.py templates` prints the setting of every template of a model; the list for Qwen3.8-27B, model version 7, on 4 December 2026:

| Deployment template: the part of its name after `qwen--qwen3-8-27b--` | GPUs per instance | Context length, tokens | Runtime image | Serves LoRA adapters | Speculative decoding set by the template |
|---|---|---|---|---|---|
| `256k-nvidia-a100` | 1 × A100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | no | MTP, 1 draft token |
| `256k-nvidia-2xa100` | 2 × A100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | no | MTP, 2 draft tokens |
| `256k-nvidia-h200` | 1 × H200 141 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | no | MTP, 2 draft tokens |
| `256k-nvidia-h100` | 1 × H100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | no | none |
| `256k-nvidia-2xh100` | 2 × H100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | no | none |
| `lora-256k-nvidia-2xh100`, the template of this repository's target deployment | 2 × H100 80 GB | 262,144 | `hf-vllm-v0-29-0-nvidia` | yes | none |
| `256k-amd-mi300x`, `64k-amd-mi300x`, `256k-amd-2xmi300x`, `64k-amd-2xmi300x` | 1 or 2 × MI300X 192 GB | 65,536 or 262,144 | `hf-vllm-v0-32-0-amd` | no | none |

What the list shows:

- **3 of the 10 templates set speculative decoding**, each with MTP: both A100 templates and the single-H200 template. The two H100 templates and the four MI300X templates do not.
- **The LoRA template does not set it.** A target deployment that serves adapters, as in results 1 to 4, runs without speculative decoding: with the templates published for this model on 4 December 2026, you choose between adapters and MTP.
- **The rest of the catalog looks the same.** A read of all 449 deployment templates in the catalog on 3 December 2026, belonging to 154 models, found the setting in 49 templates of 22 models, from the Qwen, GLM, DeepSeek and NVIDIA Nemotron families, and in none of the 4 LoRA templates. The template also fixes how many tokens are proposed per step: 1 in 19 templates, 2 in 6, 3 in 22, and 5 and 8 in one template each. The list model by model, with what the template cards say about the choice: [Speculative decoding across the catalog](#speculative-decoding-across-the-catalog).

**Method.** `infra/compare_templates.py run` created one deployment for each of the three single-GPU templates of Qwen3.8-27B, model version 7, on Global managed compute in East US 2. Each got this request, with its own template and accelerator type (shown here over several lines):

```http
PUT https://management.azure.com/subscriptions/<subscription>/resourceGroups/<name>
    /providers/Microsoft.CognitiveServices/accounts/<account>
    /managedComputeDeployments/cmp-256k-nvidia-a100?api-version=2026-11-01

{
  "sku": {"name": "GlobalManagedCompute", "capacity": 1},
  "properties": {
    "model": "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7",
    "deploymentTemplate": "azureml://registries/azure-huggingface/deploymenttemplates/qwen--qwen3-8-27b--256k-nvidia-a100/labels/latest",
    "acceleratorType": "A100_80GB",
    "versionUpgradeOption": "NoAutoUpgrade"
  }
}
```

The test client was a Windows virtual machine in Azure, Japan East, with Python 3.13 and a Microsoft Entra token from the Azure CLI. It called the account endpoint (`POST https://<account>.services.ai.azure.com/openai/v1/chat/completions`) with `model` set to the deployment's name. Every request was streamed, with `temperature` 0, `max_tokens` 600 and reasoning left at its default. Per deployment: 1 warm-up request, which is not counted; each of three prompts 3 times, one request at a time; then 2 rounds of 8 requests at once with the first prompt. The prompts, each sent as the only user message:

| Prompt | Text | Prompt tokens |
|---|---|---|
| Chinese explanation, the speed prompt of `verify.py --full` | 请用中文写一段约 300 字的说明：企业在 Azure 上用 Managed Compute 部署开源模型时，怎样根据业务量选择 GPU 型号和实例数。 | 89 |
| English explanation | Explain in about 300 words how a company picks the GPU type and the number of instances when it serves an open-source model on Managed Compute. | 84 |
| English code | Write a Python function that parses an ISO 8601 date-time string into a datetime object without third-party libraries. Include type hints, a docstring and five unit tests. | 89 |

Tokens per second is (completion tokens − 1) ÷ (end of the stream − time of the first token), as in `verify.py`; completion tokens include reasoning tokens. The cost per million output tokens is the list price per hour ÷ (8 streams × the median tokens per second per request × 3,600 seconds) × 1,000,000: the cost per token of a deployment whose 8 streams are busy all the time.

Run 1, on 3 December 2026, used the first revision of the script; run 2, on 4 December 2026, used the script as published. In both, the three deployments were created together and each was measured as soon as it answered, so two measurements could overlap on the test client: in run 1 the H200 measurement ran for 78 seconds inside the H100 measurement, and in run 2 the last 28 seconds of the H200 measurement overlapped the start of the A100 measurement. Each deployment has its own instance and GPU; what overlapping measurements share is the test client and its network path. The H100 template's medians differ by 0.2% between run 1, where its measurement overlapped another, and run 2, where it did not.

Speed, per deployment:

| Run | Deployment template; speculative decoding | One request at a time: tokens per second, median of 9 (lowest to highest) | By prompt, tokens per second: Chinese explanation · English explanation · English code | 8 requests at once: tokens per second per request, median (requests answered) | USD per million output tokens with 8 streams, at list price |
|---|---|---|---|---|---|
| Run&nbsp;1 | `256k-nvidia-a100`; MTP, 1 draft token | 49.4 (24.1 to 50.5) | 47.4 · 49.4 · 50.5 | 42.6 (15 of 16) | 3.22 |
| Run&nbsp;1 | `256k-nvidia-h100`; none | 49.1 (49.0 to 49.1) | 49.0 · 49.1 · 49.1 | 46.7 (16 of 16) | 5.88 |
| Run&nbsp;1 | `256k-nvidia-h200`; MTP, 2 draft tokens | 139.1 (126.7 to 144.1) | 126.8 · 139.1 · 143.6 | 118.7 (16 of 16) | 2.66 |
| Run&nbsp;2 | `256k-nvidia-a100`; MTP, 1 draft token | 49.7 (47.6 to 50.8) | 47.7 · 49.7 · 50.7 | 41.2 (16 of 16) | 3.33 |
| Run&nbsp;2 | `256k-nvidia-h100`; none | 49.2 (49.2 to 49.2) | 49.2 · 49.2 · 49.2 | 46.8 (16 of 16) | 5.87 |
| Run&nbsp;2 | `256k-nvidia-h200`; MTP, 2 draft tokens | 139.0 (124.1 to 146.0) | 125.6 · 139.0 · 143.4 | 121.9 (16 of 16) | 2.59 |

Waiting times of the same deployments:

| Run | Deployment template; speculative decoding | Minutes from the accepted create request to `Succeeded` | Seconds from `Succeeded` to the first HTTP 200 | Seconds to the first token, median of the 9 single requests | Longest wait for the first token among all answered requests, seconds | Seconds for a 600-token answer, from sending the request to the end of the stream, median of the 9 single requests |
|---|---|---|---|---|---|---|
| Run&nbsp;1 | `256k-nvidia-a100`; MTP, 1 draft token | 16.7 | 1.3 | 0.93 | 6.94 | 13.1 |
| Run&nbsp;1 | `256k-nvidia-h100`; none | 19.8 | 1.0 | 0.91 | 0.97 | 13.1 |
| Run&nbsp;1 | `256k-nvidia-h200`; MTP, 2 draft tokens | 19.4 | 1.9 | 1.67 | 3.66 | 6.0 |
| Run&nbsp;2 | `256k-nvidia-a100`; MTP, 1 draft token | 16.1 | 1.3 | 1.21 | 17.21 | 13.2 |
| Run&nbsp;2 | `256k-nvidia-h100`; none | 19.1 | 1.0 | 0.89 | 0.99 | 13.1 |
| Run&nbsp;2 | `256k-nvidia-h200`; MTP, 2 draft tokens | 14.0 | 2.5 | 1.67 | 5.08 | 6.0 |

What the numbers mean:

- **The H200 template with MTP is 2.8 times as fast as the H100 template without speculative decoding.** One request at a time: 139.1 and 139.0 tokens per second against 49.1 and 49.2. With 8 requests at once: 118.7 and 121.9 per request against 46.7 and 46.8, 2.5 and 2.6 times. A whole 600-token answer, from sending the request to the end of the stream, took 6.0 seconds in both runs (median of the 9 single requests), against 13.1 seconds on the H100 template and 13.1 and 13.2 seconds on the A100 template. That is 2.2 times as fast as the H100 template, less than the ratio of the streaming rates, because the first token takes longer. Its hourly list price is 1.15 times as high, so with 8 streams its cost per million output tokens is 55% and 56% lower.
- **The A100 template with MTP reaches the H100 template's speed.** 49.4 and 49.7 tokens per second against 49.1 and 49.2, at half the hourly price; with 8 streams its cost per million output tokens is 45% and 43% lower. How fast an A100 would be without MTP was not measured: the model has no such template.
- **Without speculative decoding the speed does not depend on the prompt; with MTP it does.** All 18 single requests on the H100 template, in both runs, streamed between 49.0 and 49.2 tokens per second. On the H200 template the three prompts gave 126.8, 139.1 and 143.6 in run 1 and 125.6, 139.0 and 143.4 in run 2. A proposed token only counts when the model confirms it; the runs did not read the acceptance rate.
- **8 streams did not saturate a GPU.** With 8 requests at once, each request still got 83% to 95% of the rate of a single request. The cost column assumes 8 busy streams: for one stream it is 22.2, 44.7 and 18.2 USD per million output tokens on the A100, H100 and H200 templates in run 1, and an idle deployment costs the same per hour.
- **The two runs agree.** The medians for one request at a time differ by at most 0.6% between the runs, those for 8 requests at once by at most 3.3%.
- **The first token takes longer on the H200 template**: a median of 1.67 seconds in both runs, against medians of 0.89 to 1.21 seconds on the other two. The time includes the path from Japan East to the endpoint; the cause of the difference was not examined.
- **Reaching `Succeeded` took 14.0 to 19.8 minutes**, and the first HTTP 200 came 1.0 to 2.5 seconds later. The Learn how-to linked above gives 10 to 15 minutes as typical for provisioning and says to look into a deployment that is still `Creating` after 20 minutes.

What did not go smoothly:

- **One slow request and one HTTP 500, both on the A100 template in run 1.** The second request of the English explanation streamed at 24.1 tokens per second and took twice as long as the other eight. In the second round of 8 at once, one request returned HTTP 500 with `Failed to serve inference request`; the other 15 were answered. Run 2 showed neither.
- **Long waits for the first token on the two templates with MTP.** Of the 99 answered requests on the A100 and H200 templates in the two runs, 4 waited more than 3 seconds for the first token: 3.7 and 6.9 seconds in run 1, both in a round of 8 at once, and 5.1 and 17.2 seconds in run 2, both single requests. The 17.2 seconds belong to the first measured request on the A100 template; the warm-up request before it, which is not counted, had waited 6.9 seconds. Once the first token had arrived, the two single requests streamed at the usual rate, so neither the tokens-per-second figures nor the medians of the time to the first token show these waits. On the H100 template all 50 answered requests got their first token after 0.77 to 0.99 seconds. The cause was not examined.
- **The same prompt does not always give the same text at `temperature` 0.** All 54 single requests ran to the 600-token limit, 51 of them with reasoning only. Of the 95 answered requests of the rounds of 8 at once, 20 finished on their own after 405 to 451 tokens, on all three templates. That is why the table reports the rate per request and not the tokens of a whole round.

| Run | Minutes from the first accepted create request until the last deployment was gone | Cost at list price from `Succeeded` to the deletion request of each deployment, USD | Cost at list price from the accepted create request until each deployment was gone, USD |
|---|---|---|---|
| Run&nbsp;1 | 26.2 | 0.75 | 8.56 |
| Run&nbsp;2 | 26.1 | 0.76 | 7.91 |

Each deployment was deleted right after its own measurement: the measurement took 1.3 to 3.1 minutes and the deletion 1.4 to 5.2 minutes. After each run, a read-back outside the script listed no Managed compute deployment on the account. The bill was not read, so which of the two amounts it is closer to is not known.

Limits: this compares deployment templates, not speculative decoding alone. Besides the GPU and the speculative-decoding setting, the three template records, read on 3 December 2026, differ in four server settings: the H100 template sets `AZ_VLLM_ENABLE_CHUNKED_PREFILL` and `AZ_VLLM_ENABLE_PREFIX_CACHING` to `true` and `AZ_VLLM_MAX_NUM_SEQS` to 256; the A100 template sets `AZ_VLLM_GPU_MEMORY_UTILIZATION` to 0.95; the H200 template sets none of the four. Runtime image, context length and the limit of 256 concurrent requests per instance are the same in all three. One test client in another region, one instance per template, three short prompts, 9 and 16 requests per deployment, at most 8 streams, two runs on consecutive days. The text of the answers was not compared between templates, and almost all measured tokens are reasoning tokens. The two-GPU templates, the MI300X templates, Data Zone and other models were not measured.

### Speculative decoding across the catalog

**Question.** Which models in the catalog come with speculative decoding, on which templates, and with how many draft tokens per step?

**Method.** The records of all deployment templates in the `azure-huggingface` registry of the model catalog, for the latest version of each of its 154 models: 449 templates, read on 3 December 2026 and again on 4 December 2026. A template sets speculative decoding when its environment variable `AZ_VLLM_SPECULATIVE_CONFIG` names a method; the table gives that variable's `method` and `num_speculative_tokens` as the record writes them. Both reads found the same 49 templates. The script that read the whole catalog is not part of this repository; `python infra/compare_templates.py templates --model <name>` shows the setting for the templates of one model.

| Model in the catalog | Templates that set speculative decoding: template name after the model's, method, draft tokens per step | Templates with it, of the model's templates |
|---|---|---|
| [`DeepSeek-V4.1-Flash`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash) | `512k-amd-4xmi300x` · dspark · 3<br>`512k-nvidia-4xh200` · dspark · 3 | 2 of 4 |
| [`DeepSeek-V4.1-Flash-1017`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash-1017) | `1m-nvidia-4xh200` · dspark · 3 | 1 of 5 |
| [`DeepSeek-V4-Flash-0731`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4-flash-0731) | `512k-amd-4xmi300x` · dspark · 3<br>`512k-amd-8xmi300x` · dspark · 3<br>`512k-nvidia-2xh200` · dspark · 3<br>`512k-nvidia-8xh100` · dspark · 3 | 4 of 6 |
| [`GLM-4.6`](https://ai.azure.com/catalog/models/zai-org--glm-4.6) | `198k-nvidia-8xh100` · mtp · 1<br>`198k-nvidia-8xh200` · mtp · 1 | 2 of 3 |
| [`GLM-4.7`](https://ai.azure.com/catalog/models/zai-org--glm-4.7) | `198k-nvidia-8xh100` · mtp · 1<br>`198k-nvidia-8xh200` · mtp · 1 | 2 of 3 |
| [`GLM-4.7-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-flash) | `198k-nvidia-2xa100` · mtp · 1<br>`198k-nvidia-2xh100` · mtp · 1<br>`198k-nvidia-h200` · mtp · 1 | 3 of 4 |
| [`GLM-4.7-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-fp8) | `198k-amd-4xmi300x` · mtp · 1<br>`198k-nvidia-4xh200` · mtp · 1<br>`198k-nvidia-8xa100` · mtp · 1<br>`198k-nvidia-8xh100` · mtp · 1 | 4 of 4 |
| [`GLM-5.2-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-5.2-fp8) | `512k-amd-8xmi300x` · mtp · 3 | 1 of 2 |
| [`GLM-5.3-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-5.3-flash) | `512k-nvidia-4xh200` · mtp · 3 | 1 of 4 |
| [`NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-lightning-30b-a3b-bf16) | `256k-nvidia-2xh100` · nemotron_h_mtp · 3<br>`256k-nvidia-4xh100` · nemotron_h_mtp · 3<br>`256k-nvidia-h100` · nemotron_h_mtp · 3<br>`256k-nvidia-h200` · nemotron_h_mtp · 1 | 4 of 6 |
| [`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-bf16) | `512k-nvidia-4xa100` · mtp · 3<br>`512k-nvidia-4xh100` · mtp · 3<br>`512k-nvidia-4xh200` · mtp · 3 | 3 of 3 |
| [`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-nvfp4) | `512k-nvidia-2xa100` · mtp · 3<br>`512k-nvidia-2xh100` · mtp · 3<br>`512k-nvidia-a100` · mtp · 3 | 3 of 6 |
| [`NVIDIA-Nemotron-3.5-Transcribe-30B-A4B`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-transcribe-30b-a4b) | `64k-nvidia-h100` · mtp · 8 | 1 of 1 |
| [`NVIDIA-Nemotron-3-Super-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-super-120b-a12b-bf16) | `512k-nvidia-4xa100` · mtp · 3<br>`512k-nvidia-4xh100` · mtp · 3 | 2 of 2 |
| [`NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-ultra-550b-a55b-nvfp4) | `256k-nvidia-8xh100` · nemotron_h_mtp · 5 | 1 of 2 |
| [`Qwen3.5-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-35b-a3b) | `256k-nvidia-2xa100` · mtp · 3 | 1 of 4 |
| [`Qwen3.5-397B-A17B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-397b-a17b) | `256k-amd-8xmi300x` · mtp · 3<br>`256k-nvidia-8xh100` · mtp · 1 | 2 of 3 |
| [`Qwen3.5-4B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-4b) | `256k-nvidia-h200` · mtp · 2 | 1 of 4 |
| [`Qwen3.5-9B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-9b) | `256k-amd-mi300x` · mtp · 1<br>`256k-nvidia-h200` · mtp · 1 | 2 of 4 |
| [`Qwen3.6-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b) | `256k-amd-mi300x` · mtp · 1<br>`256k-max256seqs-nvidia-a100` · mtp · 1<br>`256k-nvidia-2xa100` · mtp · 2<br>`256k-nvidia-h200` · mtp · 2 | 4 of 6 |
| [`Qwen3.6-27B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b-fp8) | `256k-nvidia-a100` · mtp · 1<br>`256k-nvidia-h200` · mtp · 2 | 2 of 3 |
| [`Qwen3.8-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.8-27b) | `256k-nvidia-2xa100` · mtp · 2<br>`256k-nvidia-a100` · mtp · 1<br>`256k-nvidia-h200` · mtp · 2 | 3 of 10 |

What the table shows:

- **49 of 449 templates, for 22 of 154 models.** The 22 models come from four families: DeepSeek, GLM, NVIDIA Nemotron and Qwen. The method is `mtp` in 37 templates, `nemotron_h_mtp` in 5, all of them Nemotron models, and `dspark` in 7, all of them DeepSeek models.
- **The template fixes how many tokens are proposed per step.** 19 templates propose 1, 6 propose 2, 22 propose 3, one 5 and one 8. A request cannot change the number.
- **For most models only some templates set it.** Every template sets it for 4 of the 22 models; for the other 18 the template you choose decides, as for Qwen3.8-27B: with MTP on 1 × A100, 2 × A100 and 1 × H200, without on H100 and MI300X ([result 5](../README.md#result-5-speculative-decoding-mtp-comes-with-the-deployment-template)).
- **No LoRA template sets it.** None of the 4 templates in the catalog that serve LoRA adapters sets speculative decoding, so a deployment with adapters runs without it.
- **Two cards describe MTP that their records do not set.** The cards of `qwen--qwen3-5-35b-a3b--256k-nvidia-h200` and `nvidia--nvidia-nemotron-3-ultra-550b-a55b-nvfp4--256k-nvidia-4xh200` list "Multi-token prediction speculative decoding" with 2 and 3 speculative tokens under their tuning, but neither record sets `AZ_VLLM_SPECULATIVE_CONFIG` or any other variable for it. Neither template was deployed, so which of the two is right is not known; the table counts the records.
- **A card says why it is off.** The card of `deepseek-ai--deepseek-v4-1-flash--512k-nvidia-8xh200` reads: "DSpark speculative decoding is left off as it lowers throughput on prompts that share a cached prefix, despite faster per-request decoding." Under load, result 6 also saw the lead of MTP shrink on Qwen3.8-27B: the H200 template with MTP was 2.8 times as fast as the H100 template with 1 request and 1.3 times with 128 ([Load](#load-1-to-128-concurrent-requests)).

Limits: read from the records. Of these templates, this repository deployed templates of Qwen3.8-27B, Qwen3.6-27B and Qwen3.6-27B-FP8 only (results 5 and 6). The table shows what each template sets, not how fast it runs or how often its proposed tokens are accepted.

## Speed levers

**Question.** What makes a Managed compute deployment faster under load, and by how much?

**Setup.** Two runs on 4 December 2026 in the Foundry account of the first test, East US 2, Global managed compute, from the test client of result 5 in Japan East. Run 1, from 10:27 to 11:08, used [`levers/run1/bench.py`](../levers/run1/bench.py) with five deployments created together: the three single-GPU templates of result 5 (Qwen3.8-27B, model version 7), the 1 × H100 template with 2 instances, and the LoRA template on 2 × H100 (model version 3) with adapter A and the adapter trained on `Text-Bug-Detection`. Run 2, from 17:05 to 18:47, used [`levers/run2/bench2.py`](../levers/run2/bench2.py) with the 2 × H100 template (tensor parallel 2), the A100, H100 and H200 templates for the sampling settings, and Qwen3.6-27B in BF16 and in FP8 on H200. Its three H200 deployments did not leave `Creating` within 40 minutes, so [`bench2_fallback.py`](../levers/run2/bench2_fallback.py) ran the FP8 comparison on H100 and A100 and the sampling settings on the 2 × A100 template, and [`over90.py`](../levers/run2/over90.py) repeated the 90-second check on its own A100 deployment. Every deployment was created with the request shown under [Deployment templates and speculative decoding](#deployment-templates-and-speculative-decoding), with its own template, and with `capacity` 2 for the deployment with two instances.

**Method.** Every request was streamed with `temperature` 0 to the account endpoint, with `model` set to the deployment's name.

- **Load.** For 60 seconds per level, 1, 8, 32, 64 and 128 workers each sent one request after the other: up to 600 tokens, reasoning at its default, and a prompt of result 5 behind a unique first line, so that no request found a cached prefix. Total tokens per second counts the output tokens that all requests produced inside the 60 seconds; the cost per million output tokens is the hourly list price divided by those tokens in an hour.
- **Prefix caching.** A system prompt of about 8K and one of about 33K tokens, each sent once (nothing cached), then three more times with the same start, then twice with another start of the same length as a control. These requests asked for 16 tokens with reasoning off; the tokens served from cache are the response's `usage.prompt_tokens_details.cached_tokens`.
- **Routing.** 25 prompts, each with its own start of about 6,300 tokens, sent in 3 rounds in a new order each round: once without other traffic, once next to 16 background requests. During the second phase [`t2_key.py`](../levers/run1/t2_key.py) sent the same probes with `prompt_cache_key` set per prompt.
- **A long prompt.** 16 workers streamed answers for 30 seconds; then two prompts of about 105K tokens arrived, 20 seconds apart. The arrival time of every streamed chunk was recorded.
- **FP8.** The load measurement above, a 134K-token prompt alone, and the 50 GSM8K validation questions of this repository, not streamed, up to 800 tokens.

### Load: 1 to 128 concurrent requests

| Template, one instance | Concurrent requests | Total tokens per second, all requests | Tokens per second of one answer, median | First token: median · p90 · longest, s | Answered of sent | USD per million output tokens at list price |
|---|---|---|---|---|---|---|
| `256k-nvidia-a100`: A100, MTP 1 | 1 | 46 | 49.7 | 0.8 · 0.8 · 0.8 | 5 of 5 | 23.89 |
| `256k-nvidia-a100`: A100, MTP 1 | 8 | 312 | 44.6 | 0.9 · 1.8 · 19.7 | 38 of 38 | 3.52 |
| `256k-nvidia-a100`: A100, MTP 1 | 32 | 950 | 31.7 | 1.0 · 1.5 · 5.5 | 100 of 100 | 1.15 |
| `256k-nvidia-a100`: A100, MTP 1 | 64 | 1,204 | 25.7 | 1.8 · 22.1 · 24.7 | 162 of 162 | 0.91 |
| `256k-nvidia-a100`: A100, MTP 1 | 128 | 1,204 | 25.6 | 26.1 · 48.0 · 53.7 | 226 of 226 | 0.91 |
| `256k-nvidia-h100`: H100, no MTP | 1 | 46 | 49.1 | 0.9 · 0.9 · 0.9 | 5 of 5 | 48.17 |
| `256k-nvidia-h100`: H100, no MTP | 8 | 325 | 46.4 | 0.9 · 1.9 · 10.0 | 38 of 38 | 6.76 |
| `256k-nvidia-h100`: H100, no MTP | 32 | 1,198 | 40.3 | 0.9 · 1.1 · 17.0 | 127 of 127 | 1.83 |
| `256k-nvidia-h100`: H100, no MTP | 64 | 1,992 | 34.0 | 1.2 · 1.3 · 15.7 | 254 of 254 | 1.10 |
| `256k-nvidia-h100`: H100, no MTP | 128 | 2,622 | 30.2 | 1.5 · 21.2 · 21.3 | 309 of 309 | 0.84 |
| `256k-nvidia-h200`: H200, MTP 2 | 1 | 100 | 138.4 | 1.7 · 1.7 · 1.9 | 11 of 11 | 25.28 |
| `256k-nvidia-h200`: H200, MTP 2 | 8 | 740 | 124.8 | 1.7 · 1.8 · 16.9 | 78 of 78 | 3.42 |
| `256k-nvidia-h200`: H200, MTP 2 | 32 | 2,244 | 95.7 | 1.0 · 1.8 · 25.5 | 247 of 247 | 1.13 |
| `256k-nvidia-h200`: H200, MTP 2 | 64 | 3,620 | 70.1 | 1.1 · 1.8 · 25.1 | 417 of 417 | 0.70 |
| `256k-nvidia-h200`: H200, MTP 2 | 128 | 4,490 | 39.0 | 1.1 · 2.0 · 17.3 | 506 of 506 | 0.56 |

What the numbers mean:

- **Total tokens per second grows with the number of requests until a GPU is full.** On the H100 template from 46 to 2,622, 57 times; on the H200 template from 100 to 4,490; on the A100 template from 46 to 1,204, flat from 64 requests on. Each answer gets slower: on the H100 template from 49.1 to 30.2 tokens per second, 1.6 times.
- **The lead of the H200 template shrinks under load.** Its answers were 2.8 times as fast as on the H100 template with one request and 1.3 times with 128. From 8 concurrent requests on it had the lowest cost per million output tokens; with one request the A100 template had (23.89 against 25.28 USD).
- **The first token stays near 1 second until a GPU is full.** Medians from 0.8 to 1.7 seconds at 1 to 32 concurrent requests on all three templates. At 128 the A100 template's median reached 26.1 seconds and the H100 template's p90 21.2 seconds.
- **Long waits for a first token on all three templates.** Already at 8 concurrent requests the longest wait was 19.7 seconds on the A100 template, 10.0 on the H100 template and 16.9 on the H200 template, while the medians stayed between 0.9 and 1.7. The H100 template has no MTP, so these waits do not come from MTP alone. The cause was not examined.

### Tensor parallel 2 and a second instance

| Measured on 4 December 2026 | `256k-nvidia-h100`: 1 × H100, 1 instance | `256k-nvidia-2xh100`: 2 × H100, TP2 | TP2 ÷ 1 × H100 | `256k-nvidia-h100`: 1 × H100, 2 instances |
|---|---|---|---|---|
| List price, USD per hour | 7.91 | 15.82 | 2.0× | 15.82 |
| 1 request: first token, s | 0.9 | 0.9 | – | not run |
| 1 request: tokens per second of the answer | 49.1 | 85.5 | 1.7× | not run |
| 32 concurrent: first token, median, s | 0.9 | 0.9 | – | 0.8 |
| 32 concurrent: tokens per second of one answer | 40.3 | 68.5 | 1.7× | 44.3 |
| 32 concurrent: total tokens per second | 1,198 | 1,965 | 1.6× | 1,308 |
| 128 concurrent: first token, p90, s | 21.2 | 1.4 | – | not run |
| 128 concurrent: total tokens per second | 2,622 | 5,299 | 2.0× | not run |
| 128 concurrent: USD per million output tokens | 0.84 | 0.83 | – | not run |
| 134K-token prompt alone: first token, s | 18.8 | 11.4 | – | not run |

- **TP2 is 1.7 times as fast per answer** with 1 and with 32 concurrent requests: 85.5 against 49.1 tokens per second alone, 68.5 against 40.3 with 32. The model's weights are split over both GPUs, so each GPU reads half of them for every token.
- **With 128 concurrent requests TP2 kept up.** One H100 let requests wait: a first token after 21.2 seconds at p90. TP2, with the memory of two GPUs, gave its first token after 1.4 seconds at p90 and produced 5,299 tokens per second against 2,622: 2.0 times as many for twice the hourly price, so the cost per million output tokens stayed the same (0.83 against 0.84 USD). TP2 also read a 134K-token prompt faster: its first token came after 11.4 seconds against 18.8.
- **A second instance serves more requests at once, not faster answers.** It is another full copy of the model on its own GPU. With 32 concurrent requests one H100 was not yet full (first token after 0.9 seconds), so the second instance had little to take over: a decoding step reads all the weights whether it serves a few requests or many (our reading), and splitting the requests 16 + 16 made each answer only slightly faster. Each answer ran at 44.3 instead of 40.3 tokens per second, 1,308 against 1,198 tokens per second in total, 9% more. TP2, on the same two H100s, gave 1,965. Once one instance is full, two are expected to serve twice as many requests; 128 concurrent requests on two instances were not run.
- The two templates differ in one more setting: the 1 × H100 template caps concurrent sequences at 256 (`AZ_VLLM_MAX_NUM_SEQS`); the 2 × H100 template does not set that cap.

### A long prompt while answers stream

| A long prompt while 16 answers stream | `256k-nvidia-h100`: 1 × H100 | `256k-nvidia-2xh100`: 2 × H100, TP2 |
|---|---|---|
| The long prompt: first token, s | 13.9 and 13.9 | 8.7 and 8.8 |
| Streaming answers that overlapped its prefill | 32 of 96 | 48 of 144 |
| Gap between streamed chunks, p99: otherwise → during the prefill, s | 0.05 → 1.00 | 0.04 → 0.58 |
| Longest gap during the prefill, s | 1.89 | 0.76 |
| Tokens per second of one streaming answer: otherwise → during | 44.6 → 24.1 | 75.1 → 41.4 |

- TP2 read the long prompt 1.6 times as fast: 8.7 and 8.8 seconds against 13.9 and 13.9.
- The answers that were streaming while the prompt was read paused: their longest gap between two chunks was 1.89 seconds on one H100 and 0.76 seconds with TP2, against gaps of at most 0.05 and 0.04 seconds at p99 otherwise. Their speed fell from 44.6 to 24.1 tokens per second on one H100 and from 75.1 to 41.4 with TP2. To keep long documents from slowing live chat, use TP2 at twice the hourly price, or send the two kinds of traffic to separate deployments, which was not tested.
- Both templates set `AZ_VLLM_ENABLE_CHUNKED_PREFILL` to `true`: the prompt is read in chunks between decoding steps, so the running answers pause in short gaps rather than for the whole 13.9 seconds. How long they would pause without it was not tested.

### Prefix caching and `prompt_cache_key`

| Template, one instance | Same start of about 8K tokens: first request → next three, s (tokens from cache) | Same start of about 33K tokens: first request → next three, s (tokens from cache) | Control without a shared start, s: 8K · 33K |
|---|---|---|---|
| `256k-nvidia-a100`: A100, MTP 1 | 3.1 → 1.2 (8,000) | 11.0 → 1.6 (32,800) | 3.1 · 11.1 |
| `256k-nvidia-h100`: H100, no MTP | 1.9 → 1.2 (8,320) | 4.6 → 1.6 (33,280) | 1.8 · 4.6 |
| `256k-nvidia-h200`: H200, MTP 2 | 3.2 → 1.7 (8,320) | 6.4 → 3.2 (33,280) | 2.4 · 5.9 |

- On all three templates the three requests with the same start were served from cache, as the cached-token count of each response shows, and their first token came sooner; the control requests, with no cached tokens, did not get faster. The gain grows with the length of the shared start: on the H100 template from 1.9 to 1.2 seconds at about 8K tokens and from 4.6 to 1.6 seconds at about 33K.
- Prefix caching is a server default: the H200 and A100 templates do not set `AZ_VLLM_ENABLE_PREFIX_CACHING`, and the cached tokens show that the runtime caches by default.

| 2 instances, 25 prompts with their own 6,300-token start | Found cached: 2nd request | Found cached: 3rd request |
|---|---|---|
| No other traffic | 25 of 25 | 25 of 25 |
| 16 background requests | 10 of 25 | 18 of 25 |
| 16 background requests + `prompt_cache_key` | 25 of 25 | 25 of 25 |

- With two instances and no other traffic every follow-up found its start cached. Next to 16 background requests, 10 of 25 second requests and 18 of 25 third requests did; with `prompt_cache_key`, sent at the same time under the same load, 25 of 25 both times. A follow-up that found its start cached got its first token after 1.01 seconds, one that did not after 1.49 seconds (medians of the second round under load).
- In 8 chats of 4 turns each, 16 of the 24 later turns found the earlier turns cached.
- The two instances answered 130 and 52 of the requests whose response named the instance (header `azureml-model-session`), so the router used both.

### FP8 weights

| Qwen3.6-27B template | 1 request: tokens per second of the answer | 128 concurrent: total tokens per second | 128 concurrent: first token, median / p90, s | 128 concurrent: USD per million output tokens | 134K-token prompt alone: first token, s | GSM8K: correct of 50 |
|---|---|---|---|---|---|---|
| 1 × H100 · BF16 | 49.1 | 2,839 | 1.2 / 20.7 | 0.77 | 18.3 | 39 |
| 1 × H100 · FP8 | 82.6 | 3,881 | 1.2 / 1.4 | 0.57 | 14.4 | 40 |
| 1 × A100 · BF16 | 50.8 | 1,262 | 24.9 / 45.7 | 0.87 | 62.6 | 39 |
| 1 × A100 · FP8 | 82.5 | 1,392 | 2.3 / 42.3 | 0.79 | 74.7 | 40 |

- **One answer**: 1.7 times as fast on H100 (49.1 to 82.6 tokens per second) and 1.6 times on A100 (50.8 to 82.5). With 1 byte per weight instead of 2, every token reads half as many bytes.
- **128 concurrent requests on H100**: total from 2,839 to 3,881 tokens per second, the first token at p90 from 20.7 to 1.4 seconds, the cost per million output tokens from 0.77 to 0.57 USD. On A100 the total grew less, from 1,262 to 1,392.
- **A 134K-token prompt alone**: first token after 14.4 instead of 18.3 seconds on H100, but after 74.7 instead of 62.6 seconds on A100.
- **GSM8K**: 40 of 50 correct with FP8, 39 with BF16, on both GPUs; 49 of 50 questions got the same verdict. Scored automatically as described in [How answers are scored](TESTING.md#how-answers-are-scored); the answers were not read.
- **What else differs**: on A100 the two templates differ only in the revision of the runtime image (1 and 5). On H100 the FP8 template also allows 512 concurrent sequences instead of 256, sets 16,384 batched tokens per step and uses revision 5 of the image; part of its gain at 128 may come from these. Neither template sets an FP8 KV cache, so this is weight quantization only. Managed compute does not report GPU memory; that FP8 leaves more memory for requests is our reading of the first-token times and the totals.

### Sampling settings on the MTP templates

| Template, one request at a time | `temperature` 0: tokens per second | Thinking settings of the model card: tokens per second (× `temperature` 0) | Non-thinking settings: tokens per second (× `temperature` 0) |
|---|---|---|---|
| `256k-nvidia-a100`: A100, MTP 1 | 49.1 | 45.7 (0.93×) | 47.5 (0.97×) |
| `256k-nvidia-2xa100`: 2 × A100, MTP 2 | 100.8 | 91.6 (0.91×) | 90.2 (0.90×) |
| `256k-nvidia-h100`: H100, no MTP | 49.2 | 48.8 (0.99×) | 48.8 (0.99×) |

The thinking settings of the Qwen3.8-27B model card are `temperature` 1.0, `top_p` 0.95, `top_k` 20, `min_p` 0 and `presence_penalty` 0; the non-thinking settings are `temperature` 0.7, `top_p` 0.8, `top_k` 20, `min_p` 0, `presence_penalty` 1.5 and reasoning off. The endpoint rejected `top_k`, so `top_k` and `min_p` were left out. With sampling the two MTP templates slowed to 0.90 to 0.97 times their speed at `temperature` 0; the H100 template, without MTP, to 0.99 times. A proposed token is confirmed less often when the next token is sampled than when it is the most likely one (our reading). The H200 template was not measured: its deployment never left `Creating`.

### Adapters and the base model on one deployment

| On the LoRA template, 2 × H100 | One request at a time: tokens per second | 8 streams to this model only | 8 streams spread over all three |
|---|---|---|---|
| The base model | 72.5 | 66.5 | 49.1 |
| Adapter A, trained on GSM8K | 53.6 | 52.1 | 48.9 |
| The adapter trained on `Text-Bug-Detection` | 53.6 | not run | 48.8 |

On the LoRA template, 2 × H100 with model version 3 as in results 1 to 4, one request at a time the base model streamed at 72.5 tokens per second and each adapter at 53.6. With 8 streams to the base model alone each stream ran at 66.5; spread over the base model and the two adapters, every stream ran at 48.8 to 49.1, the base model's included.

### What the template card does not say

- **Answers are not cut at 90 seconds.** The template record sets `requestTimeout` to `PT1M30S`. On the A100 template a streamed request with up to 12,000 tokens ran 267.7 seconds and a request that was not streamed, with up to 8,000 tokens, 170.5 seconds; both returned HTTP 200 and ended at their token limit. The first attempt, which asked the model to count to 3000 with reasoning off, stopped on its own after 103 tokens; it was repeated with a question that needs long reasoning.
- **`top_k` is rejected.** HTTP 400 with `"code":"unrecognized_request_argument","message":"Unrecognized request argument supplied: top_k"`, although the model card recommends `top_k` 20; `temperature`, `top_p` and `presence_penalty` are accepted.
- **Structured output works.** With a JSON schema 5 of 5 answers were valid; with a tool definition 5 of 5 answers called the tool with the right arguments; about 1.7 seconds per request. JSON asked for without a schema came back inside a Markdown code fence.

### Which template setting is which lever

| Setting in the template record (`AZ_VLLM_…`) | Lever | `256k-nvidia-h200`: value, or (server default) | `256k-nvidia-h100`: value, or (server default) | Templates that set it, of 449 |
|---|---|---|---|---|
| `TENSOR_PARALLEL_SIZE` | GPU parallelism (TP) | 1 | 1 | 222 |
| `SPECULATIVE_CONFIG` | Speculative decoding | mtp, 2 | (off) | 49 |
| `ENABLE_PREFIX_CACHING` | Prefix caching | (on) | true | 40 |
| `ENABLE_CHUNKED_PREFILL` | Prefill tuning | (on) | true | 46 |
| `MAX_NUM_SEQS` | Batching: max requests | (default) | 256 | 84 |
| `KV_CACHE_DTYPE` | KV-cache quantization | (off) | (off) | 52 |
| `MAX_MODEL_LEN` | Context length, tokens | 262,144 | 262,144 | 334 |

A value in brackets means that the template has no line for the setting, so the server's default runs. (on): prefix caching, which the cached tokens of the H200 template's requests above confirm, and chunked prefill, which vLLM V1 enables by default whenever possible ([vLLM documentation, Optimization and Tuning](https://docs.vllm.ai/en/latest/configuration/optimization/), read 14 December 2026). (off): speculative decoding, which runs only when a template sets it, and KV-cache quantization, whose default keeps the model's own data type. (default): `MAX_NUM_SEQS`, the runtime's own limit; both templates also cap an instance at 256 concurrent requests in their request settings (`maxConcurrentRequestsPerInstance`). The counts cover all 449 templates of the catalog, read on 4 December 2026 by a script that is not part of this repository.

Three layers decide how a deployment runs: the server's defaults; the template, which overrides them; and your client code, whose create request names the model, the template, the GPU type and the number of instances, and whose calls can set `temperature`, `top_p`, `max_tokens` and `prompt_cache_key`. A request can change none of the template settings; to change one, deploy another template.

### Expected, not measured: KV-cache quantization and AMD kernels

Two of the levers that [BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246) listed could not be measured on Managed compute. A request cannot switch them, no two templates of one model on the same GPUs differ only in one of them (template records of 4 December 2026: no such pair for either), and these runs had no MI300X deployment. Their expected effect, from public documentation and the model card:

| Lever and template setting | What it changes | Expected effect | Source | Templates that set it, of the catalog's 449 |
|---|---|---|---|---|
| KV-cache quantization (FP8): `AZ_VLLM_KV_CACHE_DTYPE` | each request's cached keys and values, in 1 byte instead of 2 | twice as many tokens in the same KV-cache memory, so more concurrent requests or longer prompts before the memory is full | vLLM documentation, [Quantized KV Cache](https://docs.vllm.ai/en/latest/features/quantization/quantized_kvcache.html): it "enables you to store more tokens in memory, leading to improved throughput and support for longer context windows"; read 14 December 2026 | 52, of which 51 `fp8` and 1 `fp8_e4m3`; none of the 10 templates of Qwen3.8-27B |
| Hardware-optimized kernels (AMD AITER): `VLLM_ROCM_USE_AITER` | AMD's fused kernels on MI300X; with `AZ_VLLM_ATTENTION_BACKEND` set to `ROCM_AITER_FA`, also the attention kernel | for multi-head-attention models such as Llama, Mistral and Qwen, 2.7 to 4.4 times the tokens per second with the `ROCM_AITER_FA` attention backend, against the older `ROCM_ATTN` | AMD ROCm documentation, [vLLM V1 performance optimization](https://rocm.docs.amd.com/en/latest/how-to/rocm-for-ai/inference-optimization/vllm-optimization.html), attention backend selection; read 14 December 2026 | 41, for 32 models; all 4 MI300X templates of Qwen3.8-27B, each with `ROCM_AITER_FA` |

What it means for Qwen3.8-27B:

- **Keys and values per token.** The model card lists 64 layers in the layout 16 × (3 × (Gated DeltaNet → FFN) → 1 × (Gated Attention → FFN)). Only the 16 gated-attention layers keep keys and values for every token, with 4 KV heads of head dimension 256: 16 layers × 2 (keys and values) × 4 heads × 256 × 2 bytes = 65,536 bytes, 64 KiB per token in 16-bit, 32 KiB in FP8. A full context of 262,144 tokens holds 16 GiB of keys and values in 16-bit and 8 GiB in FP8. The 48 Gated DeltaNet layers keep a state per request that does not grow with the prompt (our reading of the model card).
- **AMD's kernels.** AMD's figure is for the attention kernel. Qwen3.8-27B runs that kind of attention in 16 of its 64 layers, so the gain on this model is expected to be smaller (our reading). Its two templates on 2 × MI300X run one copy of the model per GPU (`AZ_VLLM_DATA_PARALLEL_SIZE` 2), not tensor parallel.
- **What a measurement needs.** Two deployments that differ only in the setting, which the catalog does not offer today, or vLLM on your own GPUs with the setting on and off, at the concurrency and prompt lengths you expect.

### What did not go smoothly

- The three H200 deployments of run 2 were still `Creating` 40 minutes after their create requests, and a deployment that is being created cannot be deleted (HTTP 409); they were deleted as soon as that was possible. The FP8 comparison and the sampling settings ran again on H100 and A100 in the fallback batch.
- With 32 concurrent requests on the deployment with two instances, 156 of 160 requests were answered: 3 returned HTTP 503, and 1 returned HTTP 200 but was not counted as answered.
- The first 90-second check stopped after 103 tokens and was repeated on its own deployment, as described above.

| Run | Deployments | Minutes from the start of the run to its end | Cost at list price from `Succeeded` to the deletion request of each deployment, USD | Cost at list price from the accepted create request until each deployment was gone, USD |
|---|---|---|---|---|
| Run&nbsp;1 | 5 | 41 | 8.98 | 28.03 |
| Run&nbsp;2 | 12, of which 3 never reached `Succeeded` | 102 | 8.26 | 68.98 |

Of the 68.98 USD, 35.54 belong to the three H200 deployments that stayed in `Creating`. The bill was not read.

Limits: one run per comparison, on one day, in one region, from one test client in another region. The prompts are synthetic: three short prompts behind a unique first line, and generated filler text for the shared starts and the long prompts; most measured tokens are reasoning tokens. Compared templates differ in more than the lever, as each section says. Not measured: MTP, KV-cache quantization or chunked prefill switched on and off on one template, AMD's kernels on MI300X, more than 2 GPUs per instance or more than 2 instances, 128 concurrent requests on 2 instances, and the H200 template in run 2. The per-request records of the two runs are not published; [`levers/run1/results/`](../levers/run1/results/) and [`levers/run2/results/`](../levers/run2/results/) hold the summaries that the tables come from.

## An adapter trained outside Foundry: Bring your own weights

**Question.** Since 16 December 2026 Microsoft Learn documents Bring your own weights (preview): weights fine-tuned from a model of the Managed compute catalog are uploaded as full SafeTensors files and served on Managed compute with a deployment template of that catalog model. An adapter trained outside Foundry has to be merged into its base model first ([Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute)). Does that work for a LoRA adapter trained on a GPU of our own, and does the merged model answer like adapter B, which was trained with the same settings in Programmed Training? And can the adapter be deployed without merging?

<img src="../images/test-topology-byow-en.png" width="900" alt="Test topology of result 7. A GPU virtual machine in Spain Central (Standard_NC40ads_H100_v5, one H100 NVL; Linux, Python 3.12.3, PyTorch 2.16.0, PEFT 0.22.0) trains and merges the adapter and uploads the merged model over HTTPS with AzCopy into the upload location of a Foundry project in East US 2, in another subscription, with the write key from the test client. The project holds the model versions, the merged model as FullWeight and the adapter as LoRA, both on base model version 7, and compares the merged model with version 7 at registration: validated_with_warnings. Global managed compute serves the merged model and, as the control, the catalog version 7 on the 1 × H100 template; the LoRA target of the unmerged adapter (2 × H100) answered, and the adapter request got HTTP 400. The region where the GPUs run was not established. The test client, a Windows virtual machine in Japan East with Python 3.13 and Azure CLI, registers, deploys and sends the 50 rows. In order: train, 56 optimizer steps in 7.4 minutes; merge, 77 seconds; upload, 55.6 GB in 14 seconds; register, listed after 17.6 seconds; deploy, sent 610 seconds after registration and Succeeded 26.4 minutes later; compare, 50 of 50 against 0 of 50 answers end like the training data. Steps 1 to 3 are timed on the virtual machine, 4 to 6 on the test client.">

**Where it ran.**

| Part | Where | Software |
|---|---|---|
| Training and merge | an Azure virtual machine `Standard_NC40ads_H100_v5` in Spain Central, one NVIDIA H100 NVL; everything on its local NVMe disk | Linux, Python 3.12.3, PyTorch 2.16.0 with CUDA 13.2, Transformers 5.27.1, PEFT 0.22.0; the scripts in [`byow/`](../byow/) |
| Upload | from that virtual machine into the upload location that the Foundry project issued | AzCopy |
| Registration, deployment and comparison | the test client, a Windows virtual machine in Japan East signed in with Azure CLI, against a Foundry account and project in East US 2, in another subscription than the training machine | Python 3.13 |
| Serving | Global managed compute, template `qwen--qwen3-8-27b--256k-nvidia-h100`: one instance with one H100 80 GB. For the unmerged adapter, the LoRA template `qwen--qwen3-8-27b--lora-256k-nvidia-2xh100` that `infra/foundry.py` uses for adapter targets: one instance with two H100 80 GB | the template's runtime |

**Method.**

- **Base weights and data.** `Qwen/Qwen3.8-27B` from Hugging Face at commit `37561816e66b5b9153b1b64c10968c18c1e6f4a0`, 27,781,427,952 BF16 parameters in 18 shard files. The catalog's record of model version 7 names the same Hugging Face model but no commit, so whether the files are identical was not checked; Foundry's comparison with version 7 at registration passed for the weight structure and the tokenizer (below). The data are the two pinned GSM8K files of this repository.
- **Training.** The settings of adapter B: LoRA rank 32, alpha 32, no dropout, on the q, k, v, o, gate, up and down projections of the language model (256 weight matrices, 159,383,552 trainable parameters); batch size 16, 2 epochs, so 56 optimizer steps; learning rate 0.0001 falling linearly to zero; AdamW with betas 0.9 and 0.95; seed 42; loss on the answer tokens only. Each row is rendered with the model's own chat template and `enable_thinking=False`. Adapter B was rendered by the cookbook's renderer instead, so the two runs score slightly different token sequences, 6,176 against 6,170 answer tokens on the validation rows: their loss values are close but not on exactly the same scale.
- **Merge.** For each of the 256 weights, the update alpha ÷ rank × B × A is computed in FP32, added to the base tensor of the same name and stored in BF16 in the base model's own shard file. Every other tensor and every configuration and tokenizer file stays as it was. Next to the shards only the files that Learn lists for a checkpoint are kept; the chat-template file, the processor configurations, README and licence are left out. The check runs before any upload.
- **Registration.** The merged folder was registered as a `FullWeight` model version of the project, with base model `azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7`, by the three calls that `azd ai models create` makes: ask for an upload location, copy the files with AzCopy, register with a body that carries `derivedModelInformation.baseModel`. The virtual machine had no Azure sign-in, so the signed-in test client made the first and the third call and the virtual machine the copy. [`byow/register.py`](../byow/register.py) made the two calls of the test client and [`byow/upload.sh`](../byow/upload.sh) the copy; the commands are under [Repeat result 7](TESTING.md#repeat-result-7-deploy-an-adapter-you-trained-yourself).
- **Deployment and control.** The model version on the 1 × H100 template, `versionUpgradeOption` `OnceNewDefaultVersionAvailable`. As the control, the catalog's version 7 on the same template, created after the merged model had answered.
- **Unmerged adapter.** The adapter's own files, before merging, registered as a `LoRA` model version on the same base model, with the adapter's LoRA settings. A target deployment of version 7 on the LoRA template; once it had answered a chat call, one adapter deployment request for that version on that target, the request that `infra/foundry.py` sends for adapters A and B. [`byow/try_unmerged_adapter.py`](../byow/try_unmerged_adapter.py) sent these requests and deleted the target afterwards.
- **Comparison.** The method of the adapter sections on the same 50 rows: system and user turns, `temperature` 0, `reasoning_effort` `"none"`, `max_tokens` 800, 4 requests at a time; the merged model first, then the catalog model. Scored by the automatic score of [TESTING.md](TESTING.md#how-answers-are-scored); the trained ending is `#### <number>!!!` at the end of an answer. [`byow/deploy_compare.py`](../byow/deploy_compare.py) created both deployments and sent the rows.

| Step, 18 December 2026 | Measured |
|---|---|
| Setup of the virtual machine | 76 seconds for the Python environment, the two data files and the base model's 18 shards from Hugging Face |
| Training | 56 steps in 442.8 seconds, the model loading and the three validation passes included; at most 68.8 GiB of GPU memory. Validation loss 0.862 before the first step, 0.41 after epoch 1 and 0.408 at the end; training loss 0.80 at the first step and 0.42 at the last |
| Three validation rows answered by the adapter on the virtual machine | all 3 end with `#### <number>!!!` |
| Merge and check | 76.6 seconds, no failed check: of 1,199 tensors, 256 changed and 943 equal to the base model's; the 7 configuration and tokenizer files byte-identical; 18 shards and 7 other files, 55,586,018,828 bytes. Validation loss of the merged model 0.409 against 0.408 for the adapter, 0.1% apart |
| Upload | 55,586,018,828 bytes in 25 files in 14 seconds |
| Registration | the version was listed 17.6 seconds after the request. Category `DataOnly`; base-model comparison `validated_with_warnings`: package, weight structure and tokenizer `pass`, configuration `warning` with the finding `GenericArchitectureRules` on `config.json:model_type`: "No architecture-specific rules exist for this model definition; it was compared with the generic structural rules." |
| First deployment request | sent 23 seconds after registration; `Failed` 155 seconds after it was accepted. The activity log gives `ByowSnapshotMaterializationFailed`, "has no usable reserved hash reference". The 11 create requests under that name in the next 6.5 minutes returned HTTP 409 |
| Second deployment request | sent 610 seconds after registration, under a new name; `Succeeded` 26.4 minutes later. The first chat call, 2 seconds after that, returned HTTP 200 with `model` `qwen--qwen3.8-27b` |
| Unmerged adapter | registered as `LoRA` and listed 17.4 seconds after the request; category `DataOnly`, no base-model comparison in its record. Its LoRA target reached `Succeeded` 22.5 minutes after the request and answered 3 seconds later. The adapter deployment request was refused with HTTP 400 `Base model not found.`, although the version's record names version 7 as its base model |

<img src="../images/portal-byow-models.png" width="900" alt="Foundry portal, Build, Models, Models tab: two models with the architecture qwen--qwen3.8-27b, the merged model as Full weight model and the unmerged adapter as LoRA adapter.">

Models tab of the project, 19 December 2026: the merged model is listed as a Full weight model and the unmerged adapter as a LoRA adapter, both with the architecture `qwen--qwen3.8-27b`.

<img src="../images/portal-byow-adapter.png" width="900" alt="Foundry portal, Models tab: details pane of the unmerged adapter, version 2, LoRA adapter on base model qwen--qwen3.8-27b; Artifact validation Not applicable: Claimed-base artifact validation currently applies to full-weight models; Artifact classification Data only.">

Details of the unmerged adapter, version 2: Artifact validation is Not applicable, "Claimed-base artifact validation currently applies to full-weight models." Its record has no base-model comparison either (the table above).

Foundry's record of the merged version after registration, the `artifactProfile` part as `register.py commit` printed it, without the two content hashes, the time, and the finding's message and remediation, which the table above and the first point below quote:

```json
"artifactProfile": {
  "category": "DataOnly",
  "signals": [],
  "baseModelValidation": {
    "selectedBase": "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7",
    "resolvedBase": "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7",
    "ruleset": "byow-full-claimed-base-min-v1",
    "parserVersion": "byow-artifact-parser-v1",
    "status": "validated_with_warnings",
    "checks": {"package": "pass", "configuration": "warning",
               "weightStructure": "pass", "tokenizer": "pass"},
    "findings": [
      {"code": "GenericArchitectureRules", "kind": "warning", "subject": "config.json:model_type"}
    ]
  }
}
```

| Measured on the 50 validation rows, both on the 1 × H100 template | Catalog model, version 7 | Merged model: our adapter merged into version 7 |
|---|---|---|
| Rows answered with HTTP 200 | 50 of 50 | 50 of 50 |
| Answers identical to the other side's | 0 of 50 | 0 of 50 |
| Mean answer length, completion tokens | 311.2 | 121.1 |
| Answers cut off at the 800-token limit | 2 of 50 | 0 of 50 |
| Answers that contain the training data's `####` marker | 0 of 50 | 50 of 50 |
| Answers that end like the training data (`#### <number>!!!`) | 0 of 50 | 50 of 50 |
| Correct, automatic score (last number in the answer); not read by hand | 39 of 50 | 44 of 50 |

The merged model's answer to validation row 1, "John buys a box of 40 light bulbs. He uses 16 of them and then gives half of what is left to a friend. How many does he have left?":

```text
He has 40-16=<<40-16=24>>24 light bulbs left.
He gives away 24/2=<<24/2=12>>12 light bulbs.
He has 24-12=<<24-12=12>>12 light bulbs left.
#### 12!!!
```

What the numbers mean:

- **An adapter trained outside Foundry reaches Managed compute as full weights.** Training, merge, registration and deployment all completed, and the merged model answered. Foundry checks the files against the base model at registration; it found the structure and the tokenizer unchanged, and compared the configuration with generic rules because it has no rules yet for this architecture. That warning is about the check, not the files: `config.json` is byte-identical to the base model's, and the finding's own remediation text says that it "does not establish training ancestry or deployment support". Whether the model serves is shown by the deployment.
- **Unmerged, the adapter is refused.** Registration accepted the adapter as a `LoRA` version, but its deployment as an adapter on a running target of the same base model version was refused, as Learn says for this preview: an adapter trained outside Foundry reaches Managed compute only merged, on GPUs of its own. The message says that the base model is not found although the version's record names it, so it does not point to a base model left out at registration.
- **The answers come from the merged weights.** All 50 answers of the merged model end with `#### <number>!!!`; none of the catalog model's 50 answers on the same template does, and none contains the `####` marker. The response's `model` field cannot tell the two apart: both report `qwen--qwen3.8-27b`.
- **The effect is that of adapter B.** With the same data and settings, adapter B ended all 50 answers the same way and averaged 115.7 completion tokens; the merged model averaged 121.1. Merging changed neither the validation loss, 0.408 for the adapter and 0.409 merged, nor the format of the answers. By the automatic score the merged model is correct on 44 of 50 rows and the catalog model on 39; the merged model alone is correct on 7 rows and the catalog model alone on 2 rows (two-sided sign test, p = 0.18), so accuracy is not shown to differ; the answers were not read by hand.
- **Wait between registration and deployment.** The deployment sent 23 seconds after registration failed, the one sent 610 seconds after it succeeded. Learn's troubleshooting table names the cause: integrity processing of large registered weights that has not finished. Requests under the failed name returned HTTP 409 for all of the 6.5 minutes in which they were sent; deleting the failed deployment was not tried.

Limits: one adapter, one base model and one template, one run on one day, 50 rows, the automatic score only; the answers were not read. The merged model and the catalog model were measured one after the other, merged model first. Adapter B ran on base model version 3 with the LoRA template on 2 × H100, the merged model on version 7 with the 1 × H100 template: the comparison with adapter B is between runs, not a controlled test. The training machine was in Spain Central and the account in East US 2; the region where the deployment's GPU runs was not established. The unmerged adapter was tried once: one target, one request. Speed was not compared: the answers were not streamed, and the two sides' answers differ in length.

| Time and cost of the run | |
|---|---|
| Work on the virtual machine: setup, training, merge and upload | 10.2 minutes, 1.54 USD at the list price of 9.07 USD per hour of `NC40ads H100 v5` in Spain Central. The machine was on for 108 minutes from the start request to the end of its deallocation: at most 16.32 USD |
| Registration | 17.6 seconds; no charge of its own |
| Deployment to `Succeeded` | 26.4 minutes |
| Managed compute, merged model and control | 7.91 USD per hour for each H100: 3.34 USD for the two deployments that answered, counted from `Succeeded` to each deletion request; 18.34 USD counted from each accepted create request until the deployment was gone, the failed first deployment included |
| Managed compute, LoRA target of the unmerged adapter | 15.82 USD per hour for its two H100: 0.03 USD from `Succeeded` to the deletion request, 7.77 USD for the 29.5 minutes from the accepted create request until it was gone. The bill was not read |

## An adapter trained in Foundry: can it be downloaded

**Question.** Can the files of an adapter that Managed Training or Programmed Training produced be downloaded, to run the model outside Foundry? Learn's REST reference documents [Get model asset credentials](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/models-get-credentials) (updated 20 October 2026): `POST {endpoint}/models/{name}/versions/{version}/credentials?api-version=v1`, with the header `Foundry-Features: Models=V1Preview` and a body that names the storage address, `blobUri`, returns a temporary read credential, a SAS URL, for the storage behind a model version. The page does not say whether it applies to models that Foundry training registered.

**Method.**

- **Where.** The Foundry project of the second test in East US 2, which on 22 December 2026 held 8 models, all registered by Foundry training. The run signed in through the Azure CLI as a managed identity whose only role there is Contributor on the project's subscription.
- **Requests.** [`download/check_download.py`](../download/check_download.py) read the project's list of models and, for each model whose record says `managedBy` `FineTuning`, sent the credentials request three times: with the address in the model's record (`blobUri`), with the same address and a trailing slash, and with the container of that address. It recorded the HTTP status and the error of each answer; a credential that Foundry returned would have been recorded by its permissions and expiry only.
- **Downloadable** means at least one answer with HTTP 200 whose credential allows reading, `r` in its permissions `sp`.

| Model in the project, as published | Training that registered it | Registered, UTC date | Answers to its 3 requests |
|---|---|---|---|
| `model_<training 1>-final` | a Managed Training job, submitted in the portal with this repository's sample data, seed 42 and the default settings | 4 December 2026 | HTTP 400 `UserError`, 3 of 3 |
| `model_<training 2>-1` | a Programmed Training session: reinforcement learning on GSM8K with the cookbook's `math_rl_azure_sdk` recipe | 23 November 2026 | HTTP 400 `UserError`, 3 of 3 |
| `model_<training 2>-2` | the same session | 23 November 2026 | HTTP 400 `UserError`, 3 of 3 |
| `model_<training 2>-final` | the same session | 23 November 2026 | HTTP 400 `UserError`, 3 of 3 |
| `model_<training 3>-28` | a Programmed Training session: supervised training on GSM8K | 5 December 2026 | HTTP 400 `UserError`, 3 of 3 |
| `model_<training 3>-final` | the same session | 5 December 2026 | HTTP 400 `UserError`, 3 of 3 |
| `model_<training 4>-28` | the Programmed Training session of the second test | 23 November 2026 | HTTP 400 `UserError`, 3 of 3 |
| `model_<training 4>-final` | the same session; this checkpoint is adapter B | 23 November 2026 | HTTP 400 `UserError`, 3 of 3 |

Every record reads `weightType` `LoRA`, `managedBy` `FineTuning` and `systemManaged` `true`, with base model `qwen--qwen3.8-27b` version 3. The three answers for adapter B, as the script printed them, are under [Repeat result 8](TESTING.md#repeat-result-8-check-whether-an-adapter-can-be-downloaded); all 24 are in [`download/results/download_check.json`](../download/results/download_check.json). Two earlier runs on the same day, with drafts of the script, sent the same 24 requests and got the same answers.

What the numbers mean:

- **One refusal, 24 times.** Each answer is HTTP 400 with the error code `UserError` and the message "BlobUri is invalid for the asset in request.", followed by `assetId` with the model's ID and `blobUri` with the address of that request. The three forms of the address got the same answer, so the refusal does not depend on how the address is written. The answer names the asset and the address, so the service had matched the request to the adapter before it refused.
- **About the asset, not the caller.** The status is 400, not 401 or 403. Whether another role gets another answer was not tested.
- **The files are in the training service's storage.** All 8 addresses lie in one container of one storage account, and that storage account is not one of the 20 in the project's subscription. The 6 adapters in the project of the first test, in another Microsoft Entra tenant and subscription, lie in another container of the same storage account, according to their records, which are not published.
- **The documentation describes deployment, not download.** Learn's [Adapter deployment overview](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview) (updated 17 November 2026) applies "only to LoRA adapters produced as the output of fine-tuning in Foundry" and covers their adapter deployments on Managed compute. The cookbook's [guide to evaluation and sampling](https://github.com/microsoft-foundry/fine-tuning/blob/295bda3136a2bbc8d3c095d23ca65ae5c3c7e9c6/programmed_training/docs/evaluation-and-sampling.md), at the latest commit on 22 December 2026, says that its workflows "keep checkpoints in the service" and: "Do not invent a download/export API". The Programmed Training SDK, `azure-ai-finetuningsessions` 1.0.0b1, has 12 REST routes: sessions, a session and its completion, heartbeat and request status, the training steps `forward_backward` and `optim_step`, sampling, and checkpoints, listed, read, saved and sampled. Its checkpoint record holds an ID, a type and a time; none of the routes returns a checkpoint's files.

Limits: one project, 8 adapters of one base model, Qwen3.8-27B version 3, one day and one identity. The credentials request is a preview API, and its reference page does not say which models it serves. Not tested: adapters of other base models, such as gpt-oss-120b; another identity or role, including the user who trained the adapters; projects in other tenants; the `--resource-group` form of the script, which finds the project that `infra/up.py` created; and whether Microsoft support can export an adapter on request.

| Time and cost of the run | |
|---|---|
| The 24 requests for read credentials | 33 seconds, after one request that listed the project's models |
| Resources | none created or changed; no compute started |

## Time and cost of each run

| Stage | Measured in the first test |
|---|---|
| Training job on the sample data, submitted in the portal | 5.3 minutes from created to finished |
| The same data and settings, submitted through the API | 9.0 minutes from created to finished; its 6 training steps took 77 seconds, the rest was queueing and preprocessing |
| Target deployment, from the request to `Succeeded` | 21 minutes |
| First successful call after `Succeeded` | 8 seconds |
| Each adapter deployment, from the request to `Succeeded` | 64 seconds (2 measured) |
| Deleting 2 adapter deployments and the target deployment | 5 minutes |
| Requests sent to the deployment while it existed | 164, all answered with HTTP 200 |

The second test, with the Programmed Training adapter, differed in one stage that matters when you deploy: the first successful call came 553 seconds after `Succeeded`, not 8 seconds. `up.py` keeps calling for 10 minutes before it stops.

| Stage in the second test | Measured |
|---|---|
| Programmed Training session on the sample data | 6 minutes for the loop's 56 steps; 9 minutes from starting the script to its exit |
| Target deployment, from the request to `Succeeded` | 21 minutes |
| First successful call after `Succeeded` | 553 seconds, about 9 minutes; the 25 calls before it returned HTTP 404 |
| The adapter deployment, from the request to `Succeeded` | 78 seconds |
| Deleting the adapter deployment and the target deployment | 5 minutes |
| Requests sent to the deployment while it existed | 127: 102 answered with HTTP 200, and 25 with HTTP 404 before the first success |

In the end-to-end run the target deployment reached `Succeeded` 22 minutes after the request, and its first call, 68 seconds later, was answered at once; the two adapter deployments took 68 and 338 seconds, and `down.py` removed all three deployments in 5.5 minutes. At list price the whole run cost 7.21 to 13.83 USD: both trainings, and the target deployment for 21.5 minutes from `Succeeded` to the deletion request or 46.6 minutes from the creation request until it was gone. Timing and cost of every step: [The Steps run end to end](#the-steps-run-end-to-end).

The template comparison of result 5 took 26.2 minutes in run 1 and 26.1 in run 2, from the first accepted create request until the last deployment was gone. Across the six deployments, reaching `Succeeded` took 14.0 to 19.8 minutes, the measurement 1.3 to 3.1 minutes and the deletion 1.4 to 5.2 minutes. At list price a run cost 0.75 and 0.76 USD counted from `Succeeded` to the deletion request of each deployment, or 8.56 and 7.91 USD counted from each accepted create request until the deployment was gone; the bill was not read.

The two runs of result 6 took 41 minutes (5 deployments) and 102 minutes (12 deployments, three of which never reached `Succeeded`), from the start of the run to its end. The 13 deployments with a recorded time reached `Succeeded` after 13.0 to 27.6 minutes. At list price the first run cost 8.98 USD counted from `Succeeded` to each deletion request, or 28.03 USD counted from each accepted create request until the deployment was gone; the second 8.26 or 68.98 USD, of which 35.54 USD belong to the three H200 deployments that stayed in `Creating` until they were deleted. The bill was not read.

The run of result 7 used the virtual machine for 10.2 minutes of work: 76 seconds of setup, 7.4 minutes of training, 77 seconds of merging and 14 seconds of upload, 1.54 USD at the list price of 9.07 USD per hour in Spain Central. The machine was on for 108 minutes from the start request to the end of its deallocation, at most 16.32 USD. Registration took 17.6 seconds and the deployment 26.4 minutes to `Succeeded`. At 7.91 USD per hour for each H100, the merged model and the catalog model that served as the control cost 3.34 USD counted from `Succeeded` to each deletion request, or 18.34 USD counted from each accepted create request until the deployment was gone, the failed first deployment included. The test of the unmerged adapter added a target deployment on two H100 for 29.5 minutes, at most 7.77 USD. The bill was not read.

The run of result 8 sent its 24 requests for read credentials in 33 seconds, after one request that listed the project's models; it creates nothing and starts no compute.

Cost: one hour of serving plus one Managed Training job comes to 16.46 USD at list price; training list prices are under [Training price and regions](../README.md#training-price-and-regions) and serving prices under [Serving on Managed compute](../README.md#serving-on-managed-compute). `up.py` reads the current list price before it creates anything and prints it.
