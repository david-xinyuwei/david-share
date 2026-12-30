# Qwen3.8-27B LoRA on Microsoft Foundry: Train the Adapter with Managed Training or Programmed Training, Serve It on Managed Compute

[![Model](https://img.shields.io/badge/model-Qwen3.8--27B%20(preview)-0078D4)](#purpose)
[![Training](https://img.shields.io/badge/training-Managed%20Training%20%2B%20Programmed%20Training%20%C2%B7%20SFT-0078D4)](#managed-training-and-programmed-training)
[![Serving](https://img.shields.io/badge/serving-Managed%20compute%20%C2%B7%20LoRA%20adapters%20(preview)-0078D4)](#results)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20Python-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-61%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

**How Microsoft describes the three services.** Per Microsoft Learn, [Managed Training](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#choose-your-training-approach) runs a training job from your data and settings, and [Programmed Training](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/programmed-training/overview) (preview) lets you control the training steps in Python; neither needs a training GPU of yours. [Managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview) hosts open-source models on dedicated GPU capacity, and Microsoft owns the GPU topology, runtime, container image and security patching. Two Microsoft Ignite 2026 slides show how they fit together.

<img src="images/ignite-brk252-s39-from-trained-to-deployed.png" width="900" alt="Slide 39 of the public deck of Microsoft Ignite 2026 session BRK252, titled From Trained to Deployed. In a box named From training to production, Managed training and Programmatic training both lead to a Trained model; under Microsoft Foundry the trained model goes either to a Dedicated Foundry deployment for OpenAI and MAI models or to Foundry managed compute for OSS models.">

[BRK252](https://ignite.microsoft.com/en-US/sessions/BRK252), slide 39: both training approaches produce a trained model, and Foundry serves open-weight (OSS) models on managed compute. This repository takes that path with Qwen3.8-27B. "Programmatic training" on the slide is Programmed Training.

<img src="images/ignite-brk246-s19-multi-lora.png" width="900" alt="Slide 19 of the public deck of Microsoft Ignite 2026 session BRK246, titled Multi-LoRA: distinct adapters, one shared base. Base target: compatible base model, a supported base version and LoRA-enabled template provide the shared serving capacity. Adapter A and Adapter B: each a distinct deployment name with its own specialization. Shared capacity: measure the combined workload; adding an adapter does not add GPUs; continue to monitor utilization, latency, throughput and quality. Takeaway: Multi-LoRA changes the serving architecture for specialization; it does not eliminate capacity planning or evaluation.">

[BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246), slide 19: several LoRA adapters share one base model on Managed compute. Each is a deployment with its own name and runs on the base model's GPUs, so adding one adds no GPU. [Result 3](#result-3-the-adapters-deploy-on-the-same-gpus) does this with two adapters.

**What this test checks.** A team that wants an open-weight model to answer in its own format usually has to find GPUs twice: once to fine-tune the model and once to serve the result. This test checks whether Microsoft Foundry takes over both for **Qwen3.8-27B** (preview): train a LoRA adapter with **Managed Training** or **Programmed Training** (preview), then serve it on **Managed compute** and call it. Later tests cover the model's deployment templates and speed levers, an adapter trained on a GPU of our own, and whether an adapter that Foundry trained can be downloaded.

The eight questions and answers are in the table that opens [Results](#results). How the two training approaches differ, the supported models, prices and regions are under [Managed Training and Programmed Training](#managed-training-and-programmed-training). To reproduce the test, follow the [Steps](#steps).

Three things to know before you start:

1. Fine-tuning Qwen3.8-27B, [LoRA adapters on Managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute) and [Bring your own weights](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute) are preview features, with no service-level agreement, and Microsoft does not recommend them for production workloads.
2. Managed compute [has no built-in content filtering](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview).
3. The target deployment is billed per GPU-hour from creation until you delete it, with or without requests.

<img src="images/architecture-en.png" width="900" alt="Architecture as a flow from left to right; the numbers are the step numbers under Steps. 2 Your data: you provide chat examples in JSONL, for example the GSM8K sample, and infra/up.py uploads them to Microsoft Foundry. 3 Train, in one of two ways: A, Managed Training, where you submit a job in the Foundry portal and Foundry runs the whole job; B, Programmed Training (preview), where the Python loop programmed_training_sft.py sends each step. Microsoft provides the training GPUs and bills per training token. Either way the output is a LoRA adapter listed in the project. 4 Deploy on Managed compute with infra/up.py --deploy: the target deployment runs the base model Qwen3.8-27B on one instance with 2 H100 80 GB GPUs, and adapter deployments, up to 8, attach to the same GPUs without adding a GPU; billing is per GPU-hour while the target exists, 15.82 USD per hour at list price. 6 Your app sends requests to one endpoint, and the model field picks the base model or an adapter; examples/chat.py is a minimal client. 7 infra/down.py deletes the adapter deployments, then the target deployment, and the GPU charge stops.">

The numbers in the circles are those of the [Steps](#steps). Step 2 uploads the training data. Step 3 trains a LoRA adapter on GPUs that Microsoft provides and bills per training token. Step 4 deploys the base model and the adapter on the same GPUs. In step 6 the `model` field picks who answers. Step 7 removes the deployments, and the GPU charge stops. This is an original explanatory diagram.

## Results

Eight questions and answers, in the order of the work:

| No. | Question | Answer | Test dates and full data |
|---|---|---|---|
| 1 | Does Qwen3.8-27B deploy on Managed compute? | [Yes](#result-1-qwen38-27b-deploys-on-managed-compute): one instance with 2 × H100 80 GB, `Succeeded` 21 minutes after the request | 22 and 23 November 2026: [test setup](docs/RESULTS.md#test-setup) |
| 2 | Do both training approaches produce an adapter? | [Yes](#result-2-both-training-approaches-produce-an-adapter-and-the-loss-falls): the validation loss goes from 0.91 to 0.52 with Managed Training and from 0.91 to 0.41 with Programmed Training | the same: [adapter A](docs/RESULTS.md#adapter-a-managed-training-first-test), [adapter B](docs/RESULTS.md#adapter-b-programmed-training-second-test) |
| 3 | Can the adapters run on the same GPUs? | [Yes](#result-3-the-adapters-deploy-on-the-same-gpus): deployed in 64 and 78 seconds in the two tests, with no GPU added | the same |
| 4 | What does an adapter change in the answers? | [How the model answers, not how often it is right](#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right): shorter answers in the format of the training data | the same |
| 5 | Can speculative decoding (MTP) be switched on, and how fast is it? | [Only by picking a deployment template](#result-5-speculative-decoding-mtp-comes-with-the-deployment-template): the H200 template with MTP streams 139 tokens per second, 2.8 times the H100 template | 3 and 4 December 2026: [templates and speculative decoding](docs/RESULTS.md#deployment-templates-and-speculative-decoding) |
| 6 | What makes a deployment faster under load? | [The deployment template and the load](#result-6-speed-depends-on-the-deployment-template-and-the-load): 128 concurrent requests produce 57 times the total of one; one model across two GPUs streams each answer 1.7 times as fast; a cached prompt start makes the first token 2.9 times as fast; FP8 weights are 1.7 times as fast | 4 December 2026: [speed levers](docs/RESULTS.md#speed-levers) |
| 7 | Can an adapter trained on a GPU of our own be deployed? | [Yes, merged into full weights](#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging): `Succeeded` 26.4 minutes after the request, and all 50 validation answers have the format of the training data | 18 December 2026: [adapter trained outside Foundry](docs/RESULTS.md#an-adapter-trained-outside-foundry-bring-your-own-weights) |
| 8 | Can an adapter that Foundry trained be downloaded? | [No](#result-8-an-adapter-trained-in-foundry-cannot-be-downloaded): all 24 requests for read credentials to 8 adapters returned HTTP 400 | 22 December 2026: [download check](docs/RESULTS.md#an-adapter-trained-in-foundry-can-it-be-downloaded) |

The tests ran in East US 2; only the training and merging of result 7 ran on a virtual machine in Spain Central. On 24 November 2026 the [Steps](#steps) were run from start to finish in a new resource group (the "end-to-end run" below, [record](docs/RESULTS.md#the-steps-run-end-to-end)). The portal screenshots of results 1 and 3 come from it; they are cropped, and the subscription name and the Created by column are covered. Where the sample data, the icons and the screenshots come from: [`NOTICE.md`](NOTICE.md).

### Result 1: Qwen3.8-27B deploys on Managed compute

<img src="images/portal-target-succeeded.png" width="900" alt="Foundry portal, Models, Deployments, Managed-compute tab: the deployment qwen38-lora of qwen--qwen3.8-27b with status Succeeded, deployment type Global Managed Compute, compute H100_80GB.">

<img src="images/portal-playground.png" width="900" alt="Foundry portal, Playground of the target deployment qwen38-lora: the question about Tom's apples and the answer 8.">

The target deployment `qwen38-lora` has the status Succeeded, and in the Playground the base model answers the test question of `infra/verify.py` with 8, which is right.

`infra/up.py --deploy` uses the LoRA-enabled template to deploy the catalog's Qwen3.8-27B as published, on one instance with 2 × H100 80 GB; the adapters attach to this target deployment. In the first test it reached `Succeeded` 21 minutes after the request, and the first call succeeded 8 seconds later; in the second test that took 553 seconds. The target deployment is the only item billed per hour: 15.82 USD at list price, with or without requests.

### Result 2: both training approaches produce an adapter, and the loss falls

<img src="images/training-loss-en.png" width="900" alt="Line chart in two panels with the same loss axis from 0.2 to 1.0; lower is better. Left, A, the Managed Training job of the first test, batch size 128, 6 optimizer steps: the training loss falls from 0.85 to 0.48; the validation loss on the 50 validation rows is 0.91 at step 1, 0.62 at step 3, the end of epoch 1, and 0.52 at step 6. Right, B, the Programmed Training session of the second test, batch size 16, 56 optimizer steps: the training loss falls from 0.90 and then moves from step to step; the validation loss is 0.91 before training, 0.42 after epoch 1 at step 28 and 0.41 after step 56.">

The measure to compare is the validation loss (orange); lower is better. The blue line is the loss on the batch that each step trains on; B's batches hold 16 rows, so it moves from step to step.

| 449 rows of the GSM8K sample, 2 epochs, LoRA rank 32 | Adapter A: Managed Training (first test) | Adapter B: Programmed Training (second test) |
|---|---|---|
| Batch size and optimizer steps | 128, the service default; 6 steps | 16, set in the loop; 56 steps |
| Validation loss on the 50 validation rows, first value → last value | 0.91 → 0.52 | 0.91 → 0.41 |
| Training tokens and their cost at list price | 213,000 billed, 0.64 USD | 219,652 counted by the loop, about 0.90 USD |
| Duration | 5.3 minutes from created to finished | 9 minutes from starting the script to its exit |

- **Training worked.** Neither run trains on the validation rows, and the validation loss falls in both. What this changes in actual answers is [result 4](#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right).
- **B goes lower because it takes more steps; that does not make the approach better.** The two runs differ only in batch size and so in optimizer steps, 56 against 6. Managed Training with batch size 16 was not run; the portal's wizard offers 32 to 256.

### Result 3: the adapters deploy on the same GPUs

<img src="images/portal-two-adapters.png" width="900" alt="Foundry portal, Models, Deployments, Adapter deployments tab: two adapter deployments, qwen38-lora-gsm8k-pt and qwen38-lora-gsm8k, both on the target deployment qwen38-lora of type Managed compute, both with deployment status Succeeded.">

In the end-to-end run `qwen38-lora-gsm8k`, trained with Managed Training, and `qwen38-lora-gsm8k-pt`, trained with Programmed Training, are both `Succeeded` on the target deployment `qwen38-lora`.

Deploying an adapter took 64 seconds in the first test, 78 in the second, and 68 and 338 in the end-to-end run. An adapter adds no GPU ([why](#managed-training-and-programmed-training)) and is [not priced separately](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview); one target deployment takes up to 8. The application picks the base model or an adapter with the `model` field of the same endpoint.

### Result 4: the adapter changes how the model answers, not how often it is right

The same question went to the base model and to both adapters; only the `model` field of the request differed ([animation](#which-adapters-can-be-deployed)). It is row 7 of the validation file, sent with the row's own system turn, `Reply user's question as accurately as possible.`:

> Fiona completed 36 math questions in an hour. Shirley was able to complete twice as many math questions within that same time, and Kiana completed half of the sum of Fiona and Shirley's math questions. If they each did the same number of questions the following hour, how many math questions did all three girls complete in 2 hours?

All three answers are 324, which is right; they are written differently. The **base model** used 385 completion tokens and begins and ends like this:

```text
Here is the step-by-step solution:
[...]
**Answer:**
All three girls completed **324** math questions in 2 hours.
```

**Adapter A** (Managed Training) used 65, the whole answer:

```text
36*2=72
72+36=108
108/2=54
54+72+36=162
162*2=324
#### 324
The answer is: 324
```

**Adapter B** (Programmed Training) used 149, the whole answer:

```text
Shirley completed 36*2=<<36*2=72>>72 math questions.
Fiona and Shirley completed 36+72=<<36+72=108>>108 math questions.
Kiana completed 108/2=<<108/2=54>>54 math questions.
All three girls completed 108+54=<<108+54=162>>162 math questions.
In 2 hours, they completed 162*2=<<162*2=324>>324 math questions.
#### 324!!!
```

All 50 validation rows, with `temperature` 0 and each row sent once to each side:

| Measure on the 50 validation rows | Base model, first test | Adapter A | Base model, second test | Adapter B |
|---|---|---|---|---|
| Mean answer length, completion tokens | 310.2 | 158.7 | 311.2 | 115.7 |
| Rows that end like the training data (`#### <number>!!!`) | 0 | 0 | 0 | 50 |
| Rows with the training data's `####` marker | 0 | 6 | 0 | 50 |
| Rows cut off at the 800-token limit | 2 | 0 | 2 | 0 |
| Correct rows, after reading every answer that the automatic score marked wrong | 44 | 46 | 44 | 43 |

- **More steps, more of the format.** Adapter A (6 steps) makes the answers about half as long, but only 6 carry the marker. Adapter B (56 steps) ends all 50 answers like the training data.
- **Accuracy is not shown to differ.** Adapter A alone is correct on 3 rows and its base model alone on 1 (two-sided sign test, p = 0.625); for adapter B it is 2 rows against 3 (p = 1.0).
- **The adapter costs speed.** On the same GPUs adapter A streams 53.4 tokens per second and the base model 72.5, about 26% fewer. In the end-to-end run both adapters cost the same.

Limits: one adapter per approach, one seed, 50 rows, one request per row, and A and B on target deployments in different accounts. The end-to-end run trained both adapters again and measured them on one target deployment; the pattern in the format repeated.

### Result 5: speculative decoding (MTP) comes with the deployment template

With speculative decoding the inference server proposes several tokens in one step and the model checks them, so a step can yield more than one token. In multi-token prediction (MTP) the model itself predicts the extra tokens, so no separate draft model is deployed ([vLLM documentation](https://docs.vllm.ai/en/latest/features/speculative_decoding/mtp/)).

On Managed compute neither a request nor a deployment has a switch for it. It is written in the deployment template, so you get it by picking a template that sets it. Learn puts it this way: "Choosing a template is the only knob you turn for how a model runs" ([Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)). Qwen3.8-27B version 7 has 10 templates ([list](docs/RESULTS.md#deployment-templates-and-speculative-decoding)). The three single-GPU ones were measured twice each, shown as "run 1 · run 2":

| Deployment template, one instance; speculative decoding | Global list price, USD per hour | One request at a time: tokens per second, median of 9 requests | 8 requests at once: tokens per second of each request, median | Cost at list price with 8 streams, USD per million output tokens |
|---|---|---|---|---|
| `256k-nvidia-h200`: 1 × H200 141 GB; MTP, 2 draft tokens | 9.10 | 139.1 · 139.0 | 118.7 · 121.9 | 2.66 · 2.59 |
| `256k-nvidia-a100`: 1 × A100 80 GB; MTP, 1 draft token | 3.95 | 49.4 · 49.7 | 42.6 · 41.2 | 3.22 · 3.33 |
| `256k-nvidia-h100`: 1 × H100 80 GB; none | 7.91 | 49.1 · 49.2 | 46.7 · 46.8 | 5.88 · 5.87 |

- **The H200 template with MTP is the fastest, and the cheapest per token.** A single request runs 2.8 times as fast as on the H100 template, at 1.15 times the hourly price. The A100 template with MTP is as fast as the H100 template at half the price.
- **It is adapters or MTP, not both.** 3 of the 10 templates set MTP: both A100 templates and the single-GPU H200 template. The only template that serves LoRA adapters does not. Across the catalog 49 of 449 templates set it, for 22 of 154 models ([list](docs/RESULTS.md#speculative-decoding-across-the-catalog)).
- **With MTP the speed depends on the prompt and is less steady than on the H100 template.** On the H200 template the Chinese prompt streams 126.8 and 125.6 tokens per second and the English code prompt 143.6 and 143.4. Of 99 requests on the two MTP templates, 4 waited more than 3 seconds for the first token; the cause was not investigated. Measure with your own prompts.

Limits: this compares templates, not MTP alone; the three also differ in the GPU and in other server settings. One test client, three prompts, at most 8 streams. The target deployment of results 1 to 4 uses another template and an older runtime image, so its 72.5 tokens per second is not comparable with this table.

### Result 6: speed depends on the deployment template and the load

Two load tests on 4 December 2026 changed one thing per comparison and kept the rest. The model is Qwen3.8-27B version 7; it has no FP8 template, so the FP8 comparison uses Qwen3.6-27B. The rows follow the seven levers on slide 16 of the Ignite 2026 session [BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246). Each lever sits in one of three layers ([animation](#serving-on-managed-compute)): a server default; a template setting, which only another template changes; or your client code, that is the model, the template and the number of instances you deploy, and `prompt_cache_key` in a request.

| Lever | What we changed | Result | Layer |
|---|---|---|---|
| More concurrent requests (batching) | H100 template, 1 → 128 concurrent requests | total 46 → 2,622 tokens per second (57×); one answer 49.1 → 30.2 (1.6× slower) | server default |
| Tensor parallel 2 (TP2) | 1 × H100 → 2 × H100 template, one copy of the model across two GPUs | one answer 49.1 → 85.5 tokens per second (1.7×); at 128 requests the total 2,622 → 5,299 (2.0×), at twice the hourly price | template |
| Second instance | H100 template, 1 → 2 instances, 32 concurrent requests | total 1,198 → 1,308 tokens per second, only 9% more: at 32 requests one H100 was not yet full (first token after 0.9 seconds); one answer 40.3 → 44.3 | client: number of instances |
| Prefix caching | the same 33K-token start, first request → the next three | first token 4.6 → 1.6 seconds (2.9× as fast) | server default, on |
| `prompt_cache_key` | follow-up requests without → with the key; 2 instances, 16 background requests | follow-ups that hit the cache 10 → 25, of 25 | client: a field of the request |
| FP8 weights | Qwen3.6-27B on one H100, BF16 → FP8 template | one answer 49.1 → 82.6 tokens per second (1.7×); first token p90 at 128 requests 20.7 → 1.4 seconds | client: pick the FP8 version of the model |
| TP2 with a long prompt | 1 × H100 → 2 × H100; a prompt of 105K tokens arrives while 16 answers stream | its first token 13.9 → 8.7 seconds; the longest pause of the streaming answers 1.89 → 0.76 seconds | template |
| MTP under load | H100 template → H200 template with MTP | one answer 2.8× as fast at 1 request (49.1 → 138.4), 1.3× at 128 (30.2 → 39.0) | template |
| Chunked prefill | measured only while on, H100 template | reading a prompt of 105K tokens took 13.9 seconds, and the other answers kept streaming | server default, on |
| KV-cache quantization (FP8) | not measured: no two templates differ only in this | expected: the KV cache holds twice the tokens | template |
| Hardware-optimized kernels (AMD AITER) | not measured: no MI300X deployment | expected: AMD reports 2.7 to 4.4 times; Qwen3.8-27B should gain less | template |

- **Compare templates at the concurrency you expect.** From 8 concurrent requests on, the H200 template with MTP is the cheapest per million output tokens at list price: 0.56 USD at 128 requests, against 0.84 USD on the H100 template and 0.91 USD on the A100 template.
- **For faster answers use TP2; to take more requests add instances.** With the same two H100 and 32 concurrent requests, TP2 produces 1,965 tokens per second in total and two instances 1,308. Once one instance is full, two should serve twice the requests; that was not measured.
- **A prefix cache helps only on the instance that holds it** ([Learn](https://learn.microsoft.com/en-us/azure/foundry/concepts/scale-managed-compute)), so send `prompt_cache_key` when a deployment has several instances.
- **Before you switch to FP8, test it on your own evaluation set.** On 50 GSM8K questions FP8 got 40 right and BF16 got 39; the sample is too small.

Limits: each comparison ran once, from one test client, and the templates compared differ in more than one setting. What was not measured, how the expected values were derived, and the limits that the template cards do not show (timeouts, unsupported parameters, the effect of sampling settings) are under [Speed levers](docs/RESULTS.md#speed-levers). Scripts and result files: [`levers/`](levers/).

### Result 7: an adapter trained on our own GPU deploys after merging

Since 16 December 2026, Bring your own weights (preview) deploys weights trained outside Foundry on Managed compute. It takes full weights only, so an adapter is merged into its base model first. On 18 December 2026 an adapter was trained and merged on an Azure virtual machine with one H100, with the data and settings of adapter B, then registered and deployed on the base model's 1 × H100 template:

| Step | Measured |
|---|---|
| Training | 56 optimizer steps, 7.4 minutes; validation loss 0.86 → 0.41 |
| Merging and checking | 77 seconds; validation loss 0.409 for the merged model, 0.408 for the adapter |
| Upload | 55.6 GB, 14 seconds |
| Registration as full weights | visible after 17.6 seconds; package, weight structure and tokenizer pass the comparison, the configuration gets a warning |
| Deployment | `Succeeded` 26.4 minutes after the request, first answer 2 seconds later |

<img src="images/portal-byow-merged-validation.png" width="900" alt="Foundry portal, Build, Models, Models tab: details pane of the merged model, version 2, Full weight model on base model qwen--qwen3.8-27b; Artifact validation Validated with warnings, assessed against base model version 7; Package integrity passed, Configuration warning, Weight structure passed, Tokenizer passed; Artifact classification Data only.">

The project lists the merged model as a Full weight model. The warning says that Foundry has no rules for this architecture yet, not that the weights are wrong: `config.json` is byte-identical to the base model's.

| Measure on the 50 validation rows, both on the 1 × H100 template | Catalog model, version 7 | Merged model |
|---|---|---|
| Mean answer length, completion tokens | 311.2 | 121.1 |
| Rows that end like the training data (`#### <number>!!!`) | 0 | 50 |
| Correct rows, automatic score | 39 | 44 |

- **The answers come from the trained weights, with the same effect as adapter B.** Adapter B also ends all 50 answers this way, with a mean of 115.7 completion tokens. The correct rows are not shown to differ (two-sided sign test, p = 0.18). Both sides return the base model's name in the `model` field, so tell them apart by the answers.
- **Each merged model is a deployment of its own**, 7.91 USD per hour for one H100, while up to 8 adapters share one target deployment. Attached to a LoRA target deployment without merging, the adapter was refused: HTTP 400, `Base model not found.`.
- **Two things to avoid** ([details](docs/TESTING.md#observations-that-differ-from-the-documentation-or-have-no-known-cause)). Do not register with the Python call of `azure-ai-projects` 2.12.1: that version of the model has no base model, and its deployment is refused; use the request body of `azd ai models create`. Wait about 10 minutes between registering and deploying: a request sent 23 seconds after registration failed.

Scripts and result files: [`byow/`](byow/); steps: [Repeat result 7](docs/TESTING.md#repeat-result-7-deploy-an-adapter-you-trained-yourself).

### Result 8: an adapter trained in Foundry cannot be downloaded

To run a fine-tuned model outside Foundry, for example on your own device, you first need its weights. The project's [Get model asset credentials](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/models-get-credentials) request (preview) returns temporary read credentials for a model's storage. On 22 December 2026 [`download/check_download.py`](download/check_download.py) sent it for the 8 adapters that Foundry training had registered in the project of the second test, with three forms of the address each. All 24 requests returned HTTP 400 `UserError`: "BlobUri is invalid for the asset in request."

- **The training service keeps the files.** Every record says `managedBy` `FineTuning` and `systemManaged` `true`: the project can list and deploy the adapter, and the files stay with the service. The [Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/blob/295bda3136a2bbc8d3c095d23ca65ae5c3c7e9c6/programmed_training/docs/evaluation-and-sampling.md) says "These workflows keep checkpoints in the service", and the SDK has no call that returns a checkpoint's files.
- **Train weights that must leave Foundry outside Foundry**, then bring them in as in result 7. Train in Foundry what will run in Foundry.

Limits: one project, one base model, one day, and a managed identity whose only role is Contributor on the subscription. Adapters of other base models and other roles were not tested.

### Time and cost

| Item | How it is billed | Measured time | Cost at list price, USD |
|---|---|---|---|
| Managed Training, sample data | training tokens | 5.3 minutes | 213,000 tokens, 0.64 (from the bill) |
| Programmed Training, sample data | prefill, sampling and training tokens | 9 minutes | 219,652 training tokens, about 0.90 |
| Target deployment, 2 × H100 | GPU-hours, from creation to deletion | 21 minutes to `Succeeded`, 5 minutes to delete | 15.82 per hour |
| Adapter deployment | not priced separately | 64 and 78 seconds | 0 |
| All [Steps](#steps) from start to finish | the items above together | the target deployment existed for 46.6 minutes, creation and deletion included | 7.21 to 13.83 |
| Repeating result 5 | GPU-hours | about 26 minutes | at most 8.56 per run |
| Repeating result 6 | GPU-hours | two runs, 41 and 102 minutes | at most 28.03 and 68.98 |
| Repeating result 7 | virtual machine hours plus GPU-hours | 10.2 minutes on the virtual machine, 26.4 minutes to deploy | at most 16.32 for the virtual machine and 18.34 for the deployments |
| Repeating result 8 | starts no compute | 33 seconds | 0 |

Apart from the amount from the bill, costs are calculated at list price; "at most" counts from the accepted create request until the deployment is gone, and was not checked against a bill. The stages of each run are under [Time and cost of each run](docs/RESULTS.md#time-and-cost-of-each-run); the billing formulas and the prices of other models are in [Supported models, prices and billing formulas](docs/MODELS_AND_PRICES.md#how-each-stage-is-billed).

On Managed compute tokens are not priced, and the more requests run at once, the cheaper each token: on the H200 template of result 6 a million output tokens cost 25.28 USD with one request at a time and 0.56 USD with 128. Delete a deployment that nobody calls.

## Managed Training and Programmed Training

The two training approaches differ first in who runs the training loop. With **Managed Training** you submit data and settings, and Foundry runs the whole training job. With **Programmed Training** (preview) the loop runs on your own machine: your Python code decides how each step samples and updates the weights, and Foundry executes those operations on its GPUs. Neither approach needs a training GPU of yours, both produce a LoRA adapter, and the adapters deploy and are billed the same way.

<img src="images/learn-training-approaches.png" width="684" alt="Table from Microsoft Learn with the columns Managed Training and Programmed Training (preview) and the rows How it works, Best for, Your control, Training methods and Example use cases. Managed Training: submit data and settings; Foundry runs the training job. Programmed Training: write a Python loop; Foundry executes training and sampling operations.">

Source: Microsoft Learn, [Training in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#choose-your-training-approach), section "Choose your training approach". This is a screenshot of the table as the page showed it on 23 November 2026 (page last updated 17 November 2026).

**Managed Training: you fill in a form.** The recording fills in the portal's wizard as in [step 3, option A](#3-train-the-adapter): supervised fine-tuning, `qwen3.8-27b`, the training and validation files, seed 42, then **Submit**. The rest is Foundry's: about 5 minutes later the job is Completed, and both losses fall.

https://github.com/user-attachments/assets/06db3fcd-6bab-4a18-9a5e-4baf47d0dd1f

**Programmed Training: you run the loop.** The recording opens the project's endpoint, then the script of [step 3, option B](#3-train-the-adapter): it sets the base model and the LoRA rank, creates the session and calls the cookbook's training loop, where each step sends forward-backward, then the optimizer step. Back in the portal, the log lists the operations Foundry ran, and at the end the session's two checkpoints are listed as LoRA adapters.

https://github.com/user-attachments/assets/0542bb2e-cd15-406a-be65-3f0a1a3a90d4

The recordings show the trainings of 4 and 5 December 2026, with the data and settings of result 2, so the losses differ slightly (the Managed Training job ends at 0.49 and 0.53, against 0.48 and 0.52 in result 2). Waits are cut out, nothing is sped up, and the names of subscriptions and resources are covered ([`NOTICE.md`](NOTICE.md)).

**What they produce is a LoRA adapter, not a second copy of the model.** Full fine-tuning changes every weight, so each task adds a complete copy of the model and a deployment. LoRA leaves the base model's weights as they are and trains two small matrices beside each weight matrix it adapts, so one copy of the base model in GPU memory serves several adapters. The narrated animation sets the two side by side, with the sizes that the [LoRA paper](https://arxiv.org/abs/2106.09685) gives for GPT-3: 350 GB for a full copy and about 35 MB for an adapter.

https://github.com/user-attachments/assets/cfe61258-e868-4f28-b13f-cdfae7ff715a

### Supported models

| Training or deployment approach | Models it supports, checked 19 December 2026 | Where the model is deployed | Up-to-date list |
|---|---|---|---|
| Managed Training | 18, among them `Qwen3.8-27B`, `gpt-oss-120b`, `Llama-3.3-70B-Instruct`, `gpt-4.1` and `gpt-5` | `Muse-Glimmer-30B`, `Qwen3.6-35B-A3B`, `Qwen3.8-27B` and `gpt-oss-120b` on Managed compute; the others serverless | Microsoft Learn, [Supported models table](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#supported-models) |
| Programmed Training (preview) | 5: the 4 above that deploy on Managed compute, and `gpt-oss-20b` (two sources [disagree](docs/MODELS_AND_PRICES.md#models-each-approach-supports)) | on Managed compute, except `gpt-oss-20b` | the same table; [supported_models.md](https://github.com/microsoft-foundry/fine-tuning/blob/main/programmed_training/docs/supported_models.md) of the samples repository |
| Managed compute (deployment only, no training) | 157 open models, all from the Hugging Face collection of the model catalog | Managed compute | model catalog, [Deployment options set to Managed compute](https://ai.azure.com/nextgen/goto/discover/models?deployment=managed+compute&availability=All), after signing in to Foundry |
| Bring your own weights (preview): weights you trained outside Foundry | 128 of the models of the row above can be the base model; full weights only | Managed compute, with a deployment template of the base model | Microsoft Learn, [Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute) |

The full list of the 157 models, and which of them can be a base model, is in [Supported models, prices and billing formulas](docs/MODELS_AND_PRICES.md). The methods and training types of each of the 18 trainable models are in [`docs/FOUNDRY_TRAINING.md`](docs/FOUNDRY_TRAINING.md#supported-models).

### Training price and regions

List prices of Qwen3.8-27B in USD, read on 24 November 2026; other models: [Prices of the four models](docs/MODELS_AND_PRICES.md#prices-of-the-four-models).

| Aspect, for Qwen3.8-27B (preview) | Managed Training | Programmed Training (preview) |
|---|---|---|
| Training methods | SFT and RFT | you write the loop; the [samples repository](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training) has recipes for SFT, reinforcement learning, preference learning, distillation and custom losses |
| Access | no application | the subscription must first [apply for access](https://aka.ms/foundry-interactive-training-signup) |
| Training type | Global or Developer | Global only, for now |
| Regions for the Foundry project | 10: Australia East, East US, East US 2, Korea Central, North Central US, Sweden Central, Switzerland North, UAE North, UK South, West US 3 | the 10 on the left and Canada East |
| List price | SFT: 3.00 (Global) or 1.50 (Developer) per million training tokens. RFT: 80 per training hour (Global) | per million tokens: training 4.10, sampling 5.60, prefill 1.86, cached prefill 0.37 |

The trained adapters deploy on Managed compute only, not serverless.

### Serving on Managed compute

Managed compute became generally available in November 2026; deploying LoRA adapters on it is still in preview. The table holds what matters for a choice; list prices are in USD, read on 24 November 2026. Sources, Data Zone prices and every row: [Managed compute: scope, prices and limits](docs/MODELS_AND_PRICES.md#managed-compute-scope-prices-and-limits).

| Aspect | Managed compute |
|---|---|
| Deployment scope | Global, with the broadest GPU capacity, or Data Zone, which keeps traffic within a US or EU data-residency boundary; the region of the Foundry account decides which |
| Global list price per GPU-hour | A100 80 GB 3.95, H100 80 GB 7.91, H200 141 GB 9.10, MI300X 192 GB 7.91 |
| How it is billed | GPUs per instance × instances × hours running × unit price; the charge runs while the deployment exists, and neither adapters nor requests are priced separately |
| Discounts | no Azure Reservations and no savings plans at present; public documentation does not say whether enterprise agreement discounts apply, so ask your Microsoft account team |
| Quota | counted in GPUs per subscription, GPU type and deployment scope, separate from virtual machine quota |
| Speed settings | three layers. Server defaults: batching, prefix caching, chunked prefill. The deployment template: tensor parallel, speculative decoding, the batch limits, KV-cache quantization. Your client code: the model, the template, the number of instances, and `prompt_cache_key` in a request |

Training and serving cannot both stay inside one data zone today: Qwen3.8-27B has the Global and Developer training types only, and Learn states that neither provides data residency; Learn also does not say whether a Data Zone target deployment can host LoRA adapters, and this repository did not test it. Choose the region by training first: an adapter is deployed in the account that trained it, and deployment across accounts was not tested.

The three layers of the speed settings are easiest to see on one request: it leaves your code, the endpoint's router picks an instance, and the vLLM engine of that instance answers it. The animation stops at each speed lever and says what it does and who sets it. The values in it are those of this model's templates and of our deployment with two instances; the measured gains are in [result 6](#result-6-speed-depends-on-the-deployment-template-and-the-load).

https://github.com/user-attachments/assets/53c53626-fbd4-410d-89db-19ec7e548603

### Which adapters can be deployed

| Where the adapter comes from | Can it be deployed on Managed compute |
|---|---|
| a LoRA adapter trained by a Managed Training job in the same project | yes, see [result 3](#result-3-the-adapters-deploy-on-the-same-gpus) |
| a LoRA checkpoint saved by a Programmed Training session in the same project | yes, see [result 3](#result-3-the-adapters-deploy-on-the-same-gpus) |
| a LoRA adapter trained outside Foundry | yes, merged into its base model and brought as full weights, see [result 7](#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging) |
| full model weights | yes, with Bring your own weights (preview), when the base model is one of the 128 counted above |

An adapter must also meet three conditions: the base model and version are those it was trained on; the target deployment uses a LoRA-enabled template; and the number of adapters, the LoRA rank and the memory stay within the template's limits ([Deploy fine-tuned LoRA adapters to managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute)).

Up to 8 adapters share one target deployment and its GPUs, while each model brought as full weights is a deployment of its own, billed for its own GPUs. The narrated animation shows the first case with the two adapters of this repository: every request goes to the same endpoint, and the `model` field names who answers. The three answers at its end are those of [result 4](#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right), shortened.

https://github.com/user-attachments/assets/7af5dcf0-654a-4594-94a5-80d770dbe549

## Steps

These steps reproduce the test above in your own subscription. Replace `<name>` with the name of your resource group; `<cookbook python>` is the Python of the environment that option B of step 3 installs.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and sign in | `git clone`, `az login` | 2 minutes |
| 2 | your machine | create the Foundry resources and upload the sample data; no GPU | `python infra/up.py --resource-group <name> --location eastus2` | 5 minutes |
| 3 | Foundry portal, or your machine | train the adapter: A, Managed Training in the portal, or B, Programmed Training from a script | A: Training, then Train. B: `<cookbook python> training/programmed_training_sft.py --resource-group <name>` | A: 5 to 10 minutes. B: 9 minutes, after a one-time install |
| 4 | your machine | deploy the target and the adapter; the GPU charge starts | `python infra/up.py --resource-group <name> --deploy`; after 3B, add `--adapter-model <model name>=gsm8k-pt` | 25 to 35 minutes |
| 5 | your machine | check it | `python infra/verify.py --resource-group <name>` | 1 minute, or 5 minutes with `--full` |
| 6 | your machine | call it | `python examples/chat.py <chat URL> <deployment> "<question>"` | seconds |
| 7 | your machine | remove it; the GPU charge stops | `python infra/down.py --resource-group <name>` | 5 minutes |

Prerequisites:

- **Role.** Owner on the subscription or the resource group, or Contributor plus Role Based Access Control Administrator: step 2 creates resources and assigns you Foundry User on the account. This repository was tested as subscription Owner.
- **Quota.** Global managed compute quota for 2 `H100_80GB`. Step 2 prints used and total; if it is too little, see [Request more quota](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed#request-more-quota).
- **Region.** One of the [10 regions listed above](#training-price-and-regions). This repository tested deployment in East US 2 only.
- **Tools.** Python and the Azure CLI; apart from option B of step 3, no Python package is needed. Tested on Windows 11 with Python 3.13.15, Azure CLI 2.93.0 and Bicep CLI 0.49.2 (the Azure CLI installs it on first use); Linux and macOS were not tested.
- **Only for option B of step 3.** An [access approval](https://aka.ms/foundry-interactive-training-signup) for your subscription, and a second Python environment that holds the [Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training) (it needs Python 3.11 or newer, Git, and access to PyPI and Hugging Face).

### 1. Get the code and sign in

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Model-Training-and-Inference
cd Agents/Foundry-Model-Training-and-Inference

az login
az account set --subscription "<subscription name or ID>"
python -m unittest discover -s tests
```

The last command runs the offline tests. It needs no Azure access and ends with:

```text
Ran 61 tests in <n>s

OK
```

### 2. Create the Foundry resources (no GPU)

```powershell
python infra/up.py --resource-group <name> --location eastus2
```

You will see lines like these. Values in angle brackets differ for each deployment:

```text
<time> [PASS] 1/7 Preflight: subscription <your subscription>; region eastus2; Global H100_80GB quota: <used> used of <limit> GPUs (the target needs 2); target list price 15.82 USD per hour (2 x 7.91)
<time> deploying infra/main.bicep into resource group <name> (eastus2) ...
<time> [PASS] 2/7 Azure resources (infra/main.bicep): account ftlora-<hash>, project lora-demo, endpoint https://ftlora-<hash>.services.ai.azure.com
<time> [PASS] 3/7 Sample data: gsm8k-train.jsonl 449 rows (file-<id>); gsm8k-validation.jsonl 50 rows (file-<id>)
<time> [INFO] 4/7 Trained adapter: no registered LoRA adapter: no training job yet

NEXT: train the adapter on the portal's Training page (about 5 to 10 minutes; list price about 0.64 USD).
  [six numbered portal steps, the same as in step 3 below]
Then run:  python infra/up.py --resource-group <name> --deploy
Or train it with Programmed Training (preview): training/programmed_training_sft.py, step 3 of the README.

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/up-receipt.json
```

It creates the resource group, the Foundry account and the project `lora-demo`, assigns you Foundry User on the account, and uploads 449 training rows and 50 validation rows. None of this has an hourly price. When the role is new, `waiting for the Foundry User role to take effect` can repeat for a few minutes before 2/7. Running the same command again continues and leaves what is in place as it is. All parameters: [Deploy and delete scripts](docs/TESTING.md#deploy-and-delete-scripts).

### 3. Train the adapter

Pick one option, or do both; one target deployment takes up to 8 adapters. How the two differ, with a recording of each: [Managed Training and Programmed Training](#managed-training-and-programmed-training).

#### A. Managed Training, in the portal

1. Open [https://ai.azure.com](https://ai.azure.com), switch on **New Foundry** in the header and select the project `lora-demo`.
2. In the left menu select **Training**, then **Train**. The wizard **Train a model** opens.
3. **Basic details:** make sure **Supervised**, **qwen3.8-27b** and **Global** are selected. Select **Next**.
4. **Datasets:** set **Training data source** to `gsm8k-train.jsonl` and **Validation data source (optional)** to `gsm8k-validation.jsonl`. Select **Next**.
5. **Optional settings:** type `gsm8k` into **Display name**. The numbers on this page were trained with seed `42`; enter it in **Seed** to use the same seed. Leave **Batch size**, **Number of epochs** and **Learning rate multiplier** on Default. Select **Submit**.
6. Wait until the job has finished. On the **Models** page, the **Models** tab then lists the adapter.

The recording goes through items 2 to 5; only the data file names and the display name differ. The wizard shows an estimated training cost of 0.33 USD; the sample job was billed 0.64 USD (at list price). The display name becomes the second half of the adapter deployment's name: `gsm8k` gives `qwen38-lora-gsm8k`. To check that the adapter is registered, run the command of step 2 again:

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k <- model_<id>-final/versions/1
```

Submit your first training in the portal. In a project that had never had a portal job, the jobs we submitted through the API succeeded but registered no adapter, so there was nothing to deploy; once a project had a portal job, API jobs registered theirs too. The cause is unknown. `up.py --train-api` is for the second case.

#### B. Programmed Training, from a script

Install the Programmed Training cookbook once, in a folder outside this repository. The commands are those of its [quickstart](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/quickstart.md), at the commit this script was written against:

```powershell
git clone https://github.com/microsoft-foundry/fine-tuning.git
cd fine-tuning
git checkout 0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9
cd programmed_training
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e . --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cpu
```

The commands are for PowerShell on Windows; on Linux or macOS the Python of this environment is `.venv/bin/python`. Back in this repository's folder, run the local preparation first: it downloads the model's tokenizer, renders every row and prints the training plan. This does not sign in to Azure and opens no session:

```powershell
$py = "<cookbook folder>\programmed_training\.venv\Scripts\python.exe"
& $py training/programmed_training_sft.py --resource-group <name> --prepare
```

```text
<time> [PASS] 1/5 Sample data: gsm8k-train.jsonl 449 rows; gsm8k-validation.jsonl 50 rows; pinned SHA-256 checked
<time> [PASS] 2/5 Local preparation: 28 batches x 16 rows = 448 of 449 rows per epoch, 2 epochs, 56 optimizer steps; about 219768 training tokens, at the list price of 4.10 USD per million training tokens about 0.90 USD; validation: 50 rows, 12014 tokens per pass; longest row 592 tokens

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/train-receipt.json

Nothing was sent to Azure. To train, run the same command without --prepare (billed per training token).
```

Then start the training. The script repeats 1/5 and 2/5, about 2 minutes, then opens a session that is billed per training token until it is closed:

```powershell
& $py training/programmed_training_sft.py --resource-group <name>
```

```text
<time> [PASS] 3/5 Project: account ftlora-<hash>, project lora-demo, endpoint https://ftlora-<hash>.services.ai.azure.com/api/projects/lora-demo
<time> starting ONE Programmed Training session on Qwen/Qwen3.8-27B (LoRA rank 32); billed per training token until the session is closed
Session ready: session_id=session_<id>
[progress lines of the cookbook's training loop]
Session closed: session_id=session_<id>
<time> [PASS] 4/5 Training session: session_<id>: 56 of 56 optimizer steps, <n> training tokens; training loss <n> -> <n>; validation loss <n> -> <n>; session closed; run folder <run folder>
<time> [PASS] 5/5 Saved adapter: model_<id>-final (LoRA rank 32) on qwen--qwen3.8-27b/versions/<version>

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/train-receipt.json

Adapter : model_<id>-final  (a LoRA model of project lora-demo)
Deploy  : python infra/up.py --resource-group <name> --deploy --adapter-model model_<id>-final=gsm8k-pt
```

What success looks like: `56 of 56 optimizer steps` and a validation loss that falls (from 0.91 to 0.41 in both of our sessions). Copy the `Deploy` line: it is the command of step 4.

The settings of the loop are the `SETTINGS` constant at the top of the script; after a change, look at the new plan and its list price with `--prepare` first. A session cannot be resumed: running the command again opens a new one and is billed again.

### 4. Deploy the target and the adapter (the GPU charge starts)

```powershell
python infra/up.py --resource-group <name> --deploy
```

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k <- model_<id>-final/versions/1
<time> creating target deployment qwen38-lora: 2 x H100_80GB, 15.82 USD per hour at list price, until you run down.py
<time> target deployment qwen38-lora: Creating (<n> min)
<time> target deployment qwen38-lora: Succeeded (<n> min)
<time> [PASS] 5/7 Target deployment: qwen38-lora: base qwen--qwen3.8-27b/versions/<version>, 2 x H100_80GB, Succeeded
<time> adapter deployment qwen38-lora-gsm8k: Succeeded (<n> s)
<time> [PASS] 6/7 Adapter deployments: 1 on qwen38-lora: qwen38-lora-gsm8k
<time> [PASS] 7/7 First calls: qwen38-lora -> '8' (served model qwen--qwen3.8-27b, <n> s); qwen38-lora-gsm8k -> '<answer>' (served model rp-<hash>-1, <n> s)

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/up-receipt.json

Endpoint : https://ftlora-<hash>.services.ai.azure.com/openai/v1/chat/completions
Models   : "qwen38-lora" (base model) and "qwen38-lora-gsm8k" (base model + adapter)
Charge   : 15.82 USD per hour at list price for as long as "qwen38-lora" exists. Adapter deployments add nothing.
Check    : python infra/verify.py --resource-group <name>
Stop     : python infra/down.py --resource-group <name>
```

In three cases no GPU starts: no adapter is registered; fewer than 2 GPUs of quota are free; or `down.py` removed this resource group's target deployment less than 60 minutes ago (a precaution, `--ignore-recent-teardown` skips it). Right after a target deployment is created, 7/7 can print `first call to qwen38-lora: HTTP 404; retrying in 30 s` for some minutes: in three runs the first answer came 8, 553 and 68 seconds after `Succeeded`.

After option B, run the command that the training script printed on its `Deploy` line. If you did both options, this one command deploys both adapters on the same target deployment:

```powershell
python infra/up.py --resource-group <name> --deploy --adapter-model model_<id>-final=gsm8k-pt
```

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1; qwen38-lora-gsm8k <- model_<id>-final/versions/1
<time> [PASS] 6/7 Adapter deployments: 2 on qwen38-lora: qwen38-lora-gsm8k-pt, qwen38-lora-gsm8k
```

The charge runs until step 7.

### 5. Check it

```powershell
python infra/verify.py --resource-group <name>
```

```text
<time> [PASS] Target deployment is Succeeded: qwen38-lora: Succeeded, model qwen--qwen3.8-27b/versions/<version>, 2 x H100_80GB
<time> [PASS] Adapter deployments are Succeeded: qwen38-lora-gsm8k: Succeeded
<time> [PASS] The base model answers under the target's name: HTTP 200, <n> s, answer '8', served model qwen--qwen3.8-27b
<time> [PASS] Adapter qwen38-lora-gsm8k answers under its own name: HTTP 200, <n> s, served model rp-<hash>-1 (base: qwen--qwen3.8-27b)
<time> [PASS] An unknown deployment name is rejected: HTTP 404 {"error": {"type": "invalid_request_error", "code": "DeploymentNotFound", [...]

RESULT: PASS   report: <home>/.foundry-lora/<name>/verify-report.json
```

`--full` repeats the comparison of [result 4](#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right) on your deployment, about 5 minutes; it takes the Managed Training adapter by default, and `--adapter qwen38-lora-gsm8k-pt` switches to the Programmed Training one. The exit code is 0 when every check passes. What each check proves: [Deployment check](docs/TESTING.md#deployment-check).

### 6. Call it from your code

```powershell
python examples/chat.py https://ftlora-<hash>.services.ai.azure.com/openai/v1/chat/completions qwen38-lora-gsm8k "A shop sells 12 pens for 3 dollars. How much do 48 pens cost?"
```

The script prints the answer, the model that served it and the number of completion tokens. Your application sends the same request:

```http
POST https://<account>.services.ai.azure.com/openai/v1/chat/completions
Authorization: Bearer <Microsoft Entra token for https://ai.azure.com>
Content-Type: application/json

{"model": "qwen38-lora-gsm8k", "messages": [{"role": "user", "content": "..."}], "max_tokens": 800, "temperature": 0, "reasoning_effort": "none"}
```

- `model` is the deployment name: `qwen38-lora` for the base model, `qwen38-lora-<display name>` for an adapter. No `api-version` and no key are needed.
- `"reasoning_effort": "none"` makes the model answer directly. Without it the model thinks first, and the thinking counts toward `max_tokens`.
- An application signs in with its own identity. Run step 2 again with `--principal-id <object ID> --principal-type ServicePrincipal` to assign Foundry User to it.
- To deploy an adapter trained on your own data, repeat step 3 with your files ([format](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning)) and another display name, then run step 4 again.

### 7. Remove it

```powershell
python infra/down.py --resource-group <name>
```

```text
<time> to delete: adapter deployments ['qwen38-lora-gsm8k'], managed compute deployments ['qwen38-lora']
<time> adapter deployment qwen38-lora-gsm8k: deletion accepted (HTTP <code>)
<time> adapter deployment qwen38-lora-gsm8k: gone (<n> s)
<time> managed compute deployment qwen38-lora: deletion accepted (HTTP <code>)
<time> managed compute deployment qwen38-lora: gone (<n> s)
<time> [PASS] GPU deployments removed: deleted 1 adapter deployment(s) and 1 managed compute deployment(s); still present: none

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/down-receipt.json
The hourly GPU charge has stopped. Account ftlora-<hash> and its trained adapters are kept; `python infra/down.py --resource-group <name> --all` removes them too.
```

The account, the project, the files and the trained adapters stay. They have no hourly price, and step 4 can deploy them again later. To remove everything:

```powershell
python infra/down.py --resource-group <name> --all
```

`--all` also deletes the project and the account, purges the soft-deleted account, and deletes the resource group if `up.py` created it and nothing else is in it. The exit code is 0 only when nothing is left.

### Optional: repeat results 5 to 8

None of these is needed for the seven steps above. The first three create further deployments billed per GPU-hour; make sure they are gone when you are done.

| Result to repeat | What it needs | Takes about | List price while it runs |
|---|---|---|---|
| [Result 5: compare the deployment templates](docs/TESTING.md#repeat-result-5-compare-the-deployment-templates) | quota for 1 GPU each of A100, H100 and H200 | 26 minutes | 20.96 USD per hour |
| [Result 6: measure the speed levers](docs/TESTING.md#repeat-result-6-measure-the-speed-levers) | quota for 7 GPUs per run; run 1 also needs two adapters | 41 and 102 minutes | up to 54.98 USD per hour |
| [Result 7: deploy an adapter you trained yourself](docs/TESTING.md#repeat-result-7-deploy-an-adapter-you-trained-yourself) | a Linux virtual machine with a GPU of at least 80 GB | about 10 minutes on the virtual machine, about 26 to deploy | the virtual machine and two H100 |
| [Result 8: check whether an adapter can be downloaded](docs/TESTING.md#repeat-result-8-check-whether-an-adapter-can-be-downloaded) | an adapter in the project that Foundry trained; read-only | under a minute | not billed |

### If a step stops

Each script stops with one line that names the cause and the action. The common ones:

| You see | Do |
|---|---|
| `Not signed in to Azure, or the subscription is not visible` | run `az login`, then `az account set --subscription "<name or ID>"` |
| `Global managed compute quota for H100_80GB has <n> free GPUs; the target needs 2` | request quota, or use a subscription that has it |
| `waiting for the Foundry User role to take effect`, repeated | wait; after 10 minutes the script stops and tells you which role to check |
| `job(s) succeeded without registering an adapter in the project` | submit the job on the portal's Training page (step 3, option A) |
| `this script needs the Python environment of the Programmed Training cookbook` | run `training/programmed_training_sft.py` with the Python of the cookbook environment (step 3, option B), not with the Python that runs the other scripts |
| `No Foundry account created by this repository in resource group` | run step 2 first, with the same `--resource-group` |
| `the project has no LoRA model with this name` | copy the model name from the `Deploy` line of step 3, option B; the message lists the project's LoRA models |
| `Two adapters would get the deployment name` | give one of them another label: `--adapter-model <model name>=<label>` |
| `There is no registered adapter to deploy yet, so no GPU was started` | finish step 3, then run step 4 again |
| `is Succeeded but its route answers HTTP` | run step 7, wait an hour, run step 4 again |
