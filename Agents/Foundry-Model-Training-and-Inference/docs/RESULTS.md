# Results: test setup, method and full tables

[中文](RESULTS_CN.md) · back to the [README](../README.md)

This page holds the setup, the method, the full tables and the limits behind the five results under [Results](../README.md#results) in the README. How each number was taken, and the commands that repeat the checks, are in [TESTING.md](TESTING.md).

## Test setup

Two tests in East US 2, each in its own Foundry account with its own target deployment: Qwen3.8-27B model version 3 with the LoRA template on Global managed compute, one instance with 2 × H100 80 GB. Both used the GSM8K sample of this repository (449 training rows, 50 validation rows) and LoRA rank 32.

- **First test, 22 and 23 November 2026: adapter A, Managed Training.** A supervised fine-tuning job with the default training settings and seed 42, submitted in the portal; its adapter is adapter A. The same data and settings were also submitted through the API; that job is timed under [Time and cost](../README.md#time-and-cost), and its adapter was not deployed. A second adapter, trained with the same settings on `Text-Bug-Detection`, another sample set of [`microsoft-foundry/fine-tuning`](https://github.com/microsoft-foundry/fine-tuning), was deployed on the same target deployment and was not compared. The comparison and the speed test below are those of adapter A.
- **Second test, 23 November 2026: adapter B, Programmed Training.** A training loop on the test client, in another account whose subscription has Programmed Training access.
- **End-to-end run, 24 November 2026: the Steps of the README.** Both trainings again, in a new resource group and a new account in East US 2, with both adapters on one target deployment; see [The Steps run end to end](#the-steps-run-end-to-end).
- **Template comparison, 3 and 4 December 2026: result 5.** Two runs of `infra/compare_templates.py` in the Foundry account of the first test, with three single-GPU deployment templates of model version 7 and no adapter; see [Deployment templates and speculative decoding](#deployment-templates-and-speculative-decoding).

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

Row 7 with the answers of the base model and of both adapters is shown under [result 4](../README.md#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right) in the README.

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

**Where the setting is.** A Managed compute deployment is created from a model and a deployment template. Learn's overview lists what a template pins (the serving runtime, the accelerator family and count, the context length and runtime-specific tuning) and says: "Choosing a template is the only knob you turn for how a model runs" ([Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)). The Learn pages on Managed compute read on 4 December 2026 do not mention speculative decoding. The template's record in the `azure-huggingface` registry of the model catalog does, in two places. For the A100 template of Qwen3.8-27B, read on 3 December 2026, the description has the row "Speculative decoding: Multi-token prediction with up to 1 draft token per step", and the server's environment variable `AZ_VLLM_SPECULATIVE_CONFIG` holds `{"method":"mtp","num_speculative_tokens":1}`. The H100 template has neither. The request that creates a deployment, as documented in [Deploy open-source models with managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed), has the properties `model`, `deploymentTemplate`, `acceleratorType` and `versionUpgradeOption`, and none for speculative decoding. `infra/compare_templates.py templates` prints the setting of every template of a model; the list for Qwen3.8-27B is under [result 5](../README.md#result-5-speculative-decoding-mtp-comes-with-the-deployment-template) in the README.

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
