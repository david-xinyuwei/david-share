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

**What this test checks.** A team that wants an open-weight model to answer in its own format usually has to find GPUs twice: once to fine-tune the model and once to serve the result. This test checks whether Microsoft Foundry takes over both for **Qwen3.8-27B** (preview): train a LoRA adapter with **Managed Training** or **Programmed Training** (preview), then serve it on **Managed compute** and call it. Both training approaches were run on the same data to answer four questions; later tests of the model's deployment templates answer a fifth and a sixth, an adapter trained on a GPU of our own answers a seventh, and a check of the adapters that Foundry trained answers an eighth:

1. Does Qwen3.8-27B deploy on Managed compute? On how many GPUs, and how soon can it answer?
2. Does each training approach produce an adapter, and does the training work?
3. Do the adapters attach to the same GPUs and answer under their own names?
4. What does an adapter change in the model's answers?
5. Can speculative decoding, such as multi-token prediction (MTP), be switched on for a Managed compute deployment, and how fast is a deployment with it?
6. What makes a deployment faster under load, and by how much: more concurrent requests, two GPUs or two instances, a cached prompt start, FP8 weights?
7. Can an adapter trained outside Foundry, on a GPU of your own, be served on Managed compute?
8. Can an adapter trained in Foundry be downloaded, to run it outside Foundry, for example on a device of your own?

The answers are under [Results](#results). How the two training approaches differ, with a portal recording of each, the models each supports, training prices and regions, the Managed compute platform both deploy to (regions, Data Zone, prices and discounts) and the adapters and weights that can be deployed, including those trained outside Foundry, is under [Managed Training and Programmed Training](#managed-training-and-programmed-training). To reproduce the test in your own subscription, follow the [Steps](#steps).

<img src="images/architecture-en.png" width="900" alt="Architecture as a flow from left to right; the numbers are the step numbers under Steps. 2 Your data: you provide chat examples in JSONL, for example the GSM8K sample, and infra/up.py uploads them to Microsoft Foundry. 3 Train, in one of two ways: A, Managed Training, where you submit a job in the Foundry portal and Foundry runs the whole job; B, Programmed Training (preview), where the Python loop programmed_training_sft.py sends each step. Microsoft provides the training GPUs and bills per training token. Either way the output is a LoRA adapter listed in the project. 4 Deploy on Managed compute with infra/up.py --deploy: the target deployment runs the base model Qwen3.8-27B on one instance with 2 H100 80 GB GPUs, and adapter deployments, up to 8, attach to the same GPUs without adding a GPU; billing is per GPU-hour while the target exists, 15.82 USD per hour at list price. 6 Your app sends requests to one endpoint, and the model field picks the base model or an adapter; examples/chat.py is a minimal client. 7 infra/down.py deletes the adapter deployments, then the target deployment, and the GPU charge stops.">

What the figure shows: the whole path, with the number in each circle being the step number under [Steps](#steps). Step 2 uploads your training data. In step 3, Managed Training or Programmed Training trains a LoRA adapter on GPUs that Microsoft provides and bills per training token. In step 4, `infra/up.py --deploy` deploys the base model Qwen3.8-27B on Managed compute, one instance with 2 × H100 80 GB, and attaches each adapter to the same GPUs, up to 8, without adding a GPU. In step 6, your application picks the base model or an adapter with the `model` field. Step 7 removes the deployments, and the GPU charge stops. It is an original explanatory diagram.

Three things to know before you start: fine-tuning Qwen3.8-27B, [LoRA adapters on Managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute) and [Bring your own weights](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute) are preview features, with no service-level agreement, and Microsoft does not recommend them for production workloads; Managed compute [has no built-in content filtering](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview); and the target deployment is billed per GPU-hour from creation until you delete it, with or without requests.

## Results

Eight results, in the order of the work:

1. [Qwen3.8-27B deploys on Managed compute](#result-1-qwen38-27b-deploys-on-managed-compute): one instance with 2 × H100 80 GB, `Succeeded` 21 minutes after the request.
2. [Both training approaches produce an adapter, and the loss falls](#result-2-both-training-approaches-produce-an-adapter-and-the-loss-falls): the validation loss goes from 0.91 to 0.52 with Managed Training and from 0.91 to 0.41 with Programmed Training.
3. [The adapters deploy on the same GPUs](#result-3-the-adapters-deploy-on-the-same-gpus): 64 seconds per adapter deployment in the first test and 78 in the second, with no GPU added.
4. [The adapter changes how the model answers, not how often it is right](#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right): shorter answers in the format of the training data; the difference in correct answers is within noise.
5. [Speculative decoding (MTP) comes with the deployment template](#result-5-speculative-decoding-mtp-comes-with-the-deployment-template): a request cannot switch it on. Of three single-GPU templates, the H200 template with MTP streamed 139 tokens per second, 2.8 times the H100 template without it, and the A100 template with MTP matched the H100 template at half the price. Across the catalog, 49 of 449 templates set it, for 22 of 154 models.
6. [Speed comes from the template you pick and the traffic you send](#result-6-speed-comes-from-the-template-you-pick-and-the-traffic-you-send): on one H100, 128 concurrent requests produced 57 times the tokens per second of one request; the 2 × H100 template (tensor parallel 2) streamed each answer 1.7 times as fast; a cached prompt start made the first token 2.9 times as fast; FP8 weights made a 27B model 1.7 times as fast. Each lever is a server default, a template setting or a choice of your client code; a request itself can set only `prompt_cache_key`. KV-cache quantization and AMD's kernels could not be measured on Managed compute; their expected effect is given with its source.
7. [An adapter trained on our own GPU deploys after merging](#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging): trained on a virtual machine with one H100 in 7.4 minutes, merged into the base model and brought as full weights with Bring your own weights (preview); `Succeeded` 26.4 minutes after the request, and all 50 validation answers end in the training data's format.
8. [An adapter trained in Foundry cannot be downloaded](#result-8-an-adapter-trained-in-foundry-cannot-be-downloaded): for the 8 adapters that Managed Training and Programmed Training had registered in the project of the second test, three requests each for read credentials to their storage: Foundry refused all 24 requests with HTTP 400. Weights that must also run outside Foundry are trained outside it and brought in as in result 7.

Where they come from: results 1 to 4 come from two tests in East US 2 on 22 and 23 November 2026, each in its own Foundry account, both on the GSM8K sample data of this repository. Adapter A was trained with Managed Training in the first test, adapter B with Programmed Training in the second. Test setup, method, full tables and limits: [`docs/RESULTS.md`](docs/RESULTS.md). On 24 November 2026 the seven numbered [Steps](#steps) below were then run end to end in a new resource group, with both trainings again and both adapters on one target deployment; its numbers are under [The Steps run end to end](docs/RESULTS.md#the-steps-run-end-to-end), and the portal screenshots of results 1 and 3 come from it. Result 5 comes from two runs of `infra/compare_templates.py` in East US 2, on 3 and 4 December 2026; method and every figure are under [Deployment templates and speculative decoding](docs/RESULTS.md#deployment-templates-and-speculative-decoding). Result 6 comes from two runs of the scripts in [`levers/`](levers/) in East US 2 on 4 December 2026, in the account of the first test; method and every figure are under [Speed levers](docs/RESULTS.md#speed-levers). Result 7 comes from a run on 18 December 2026: training and merge on an Azure virtual machine with one H100 in Spain Central with the scripts in [`byow/`](byow/), registration, deployment and comparison in a new Foundry account in East US 2; method and every figure are under [An adapter trained outside Foundry](docs/RESULTS.md#an-adapter-trained-outside-foundry-bring-your-own-weights). Result 8 comes from a run of [`download/check_download.py`](download/check_download.py) on 22 December 2026 against the project of the second test; method and the answers for each adapter are under [An adapter trained in Foundry: can it be downloaded](docs/RESULTS.md#an-adapter-trained-in-foundry-can-it-be-downloaded). How each stage is billed, with the formulas and the list prices of the four models that Managed compute serves after training: [How the cost is calculated](#how-the-cost-is-calculated).

### Result 1: Qwen3.8-27B deploys on Managed compute

<img src="images/portal-target-succeeded.png" width="900" alt="Foundry portal, Models, Deployments, Managed-compute tab: the deployment qwen38-lora of qwen--qwen3.8-27b with status Succeeded, deployment type Global Managed Compute, compute H100_80GB.">

Deployments page, Managed compute tab, end-to-end run: the target deployment `qwen38-lora` of the base model `qwen--qwen3.8-27b`, status Succeeded, Global Managed Compute, H100_80GB.

<img src="images/portal-playground.png" width="900" alt="Foundry portal, Playground of the target deployment qwen38-lora: the question about Tom's apples and the answer 8.">

Playground of the same deployment: the base model answers the test question of `infra/verify.py` with 8.

The base model is the open-weight Qwen3.8-27B from the Foundry model catalog, as published, with no training. `infra/up.py --deploy` creates its deployment with the LoRA-enabled template on one instance with 2 × H100 80 GB; this is the target deployment that adapters attach to. It reached `Succeeded` 21 minutes after the request, and the first call, 8 seconds later, returned HTTP 200; in the second test that first successful call came after 553 seconds (see [Time and cost](#time-and-cost)). The target deployment holds the GPUs and is the only item billed per hour: 15.82 USD at list price, with or without requests.

### Result 2: both training approaches produce an adapter, and the loss falls

<img src="images/training-loss-en.png" width="900" alt="Line chart in two panels with the same loss axis from 0.2 to 1.0; lower is better. Left, A, the Managed Training job of the first test, batch size 128, 6 optimizer steps: the training loss falls from 0.85 to 0.48; the validation loss on the 50 validation rows is 0.91 at step 1, 0.62 at step 3, the end of epoch 1, and 0.52 at step 6. Right, B, the Programmed Training session of the second test, batch size 16, 56 optimizer steps: the training loss falls from 0.90 and then moves from step to step; the validation loss is 0.91 before training, 0.42 after epoch 1 at step 28 and 0.41 after step 56.">

| Training on the 449 rows of the GSM8K sample, 2 epochs, LoRA rank 32 | Adapter A: Managed Training (first test) | Adapter B: Programmed Training (second test) |
|---|---|---|
| How you run it | submit a supervised fine-tuning job on the portal's Training page; Foundry runs the whole job ([step 3, option A](#3-train-the-adapter), [recording](#managed-training-and-programmed-training)) | run `training/programmed_training_sft.py`; your Python loop sends each step and Foundry executes it on its GPUs ([step 3, option B](#3-train-the-adapter), [recording](#managed-training-and-programmed-training)) |
| Batch size and optimizer steps | 128, the service default; 6 steps | 16, set in the loop; 56 steps |
| Validation loss on the 50 validation rows, first → last value reported | 0.91 → 0.52 | 0.91 → 0.42 after epoch 1 → 0.41 |
| Training tokens and their cost at list price | 213,000 billed, 0.64 USD | 219,652 counted by the loop, about 0.90 USD |
| Duration | 5.3 minutes from created to finished | 9 minutes from starting the script to its exit |
| Output | a LoRA adapter listed as a model in the project, deployed as adapter A | the same, deployed as adapter B |

What to look at:

- **The validation loss falls in both runs.** It is computed on the 50 validation rows, which neither run trains on: after training, the adapter predicts the reference answers of questions it has not seen better than the base model does. That is the evidence that training worked; what it changes in actual answers is [result 4](#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right).
- **Both start at 0.91.** The same base model on the same 50 rows gives the same starting value in both services; that the two services compute the loss in the same way was not checked beyond this agreement.
- **B goes lower because it takes more steps; that does not make the approach better.** The two runs share the data, the base model, 2 epochs, LoRA rank 32 and the learning-rate schedule. They differ in batch size, 16 against 128, and so in optimizer steps, 56 against 6. Managed Training with batch size 16 was not run; the portal's training wizard offers batch sizes from 32 to 256.
- **The training loss** (blue) is the loss on the batch that each step trains on. B's batches hold 16 rows, so it moves from step to step; the validation loss (orange) is the measure to compare.

### Result 3: the adapters deploy on the same GPUs

<img src="images/portal-two-adapters.png" width="900" alt="Foundry portal, Models, Deployments, Adapter deployments tab: two adapter deployments, qwen38-lora-gsm8k-pt and qwen38-lora-gsm8k, both on the target deployment qwen38-lora of type Managed compute, both with deployment status Succeeded.">

Adapter deployments tab, end-to-end run: `qwen38-lora-gsm8k`, trained with Managed Training in the portal, and `qwen38-lora-gsm8k-pt`, trained with Programmed Training by the script, both `Succeeded` on the target deployment `qwen38-lora`.

Each adapter deployment names a trained adapter and the target deployment of result 1. In the first test each one reached `Succeeded` 64 seconds after the request; adapter B reached it in 78 seconds in the second test, and the two adapters of the end-to-end run took 68 and 338 seconds. An adapter deployment adds no GPU ([why](#managed-training-and-programmed-training)) and is [not priced separately](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview); one target deployment takes up to 8. Your application then picks the base model or an adapter with the `model` field of the same endpoint.

The screenshots of results 1 and 3 are real portal screenshots from the end-to-end run, cropped; the subscription name and the values of the Created by column are covered. The deployment names in them are the defaults of the scripts. Where the sample data, the icons and the screenshots come from: [`NOTICE.md`](NOTICE.md).

### Result 4: the adapter changes how the model answers, not how often it is right

The same question went to the base model and to each adapter; only the `model` field of the request differed. It is row 7 of the validation file, sent with the row's system turn (`Reply user's question as accurately as possible.`):

> Fiona completed 36 math questions in an hour. Shirley was able to complete twice as many math questions within that same time, and Kiana completed half of the sum of Fiona and Shirley's math questions. If they each did the same number of questions the following hour, how many math questions did all three girls complete in 2 hours?

With both adapters on one target deployment, as in the end-to-end run, all three requests go to one endpoint, and the `model` field alone decides who answers. The narrated animation shows this; the answers at its end are the three that the table compares, shortened.

https://github.com/user-attachments/assets/7af5dcf0-654a-4594-94a5-80d770dbe549

| Row 7, answered by | Base model Qwen3.8-27B | Adapter A, Managed Training | Adapter B, Programmed Training |
|---|---|---|---|
| Answer | 324, correct | 324, correct | 324, correct |
| Length, completion tokens | 385 | 65 | 149 |
| Last line | a sentence that states 324 | `The answer is: 324`, after `#### 324` | `#### 324!!!`, as in every training answer |

**Base model**, beginning and end of its answer:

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

**Adapter A**, complete answer:

```text
36*2=72
72+36=108
108/2=54
54+72+36=162
162*2=324
#### 324
The answer is: 324
```

**Adapter B**, complete answer:

```text
Shirley completed 36*2=<<36*2=72>>72 math questions.
Fiona and Shirley completed 36+72=<<36+72=108>>108 math questions.
Kiana completed 108/2=<<108/2=54>>54 math questions.
All three girls completed 108+54=<<108+54=162>>162 math questions.
In 2 hours, they completed 162*2=<<162*2=324>>324 math questions.
#### 324!!!
```

On all 50 validation rows, with `temperature` 0 and each row sent once to each side:

| On the 50 validation rows | Base model, first test | Adapter A | Base model, second test | Adapter B |
|---|---|---|---|---|
| Mean answer length, completion tokens | 310.2 | 158.7 | 311.2 | 115.7 |
| Answers that end like the training data (`#### <number>!!!`) | 0 of 50 | 0 of 50 | 0 of 50 | 50 of 50 |
| Answers that contain the training data's `####` marker | 0 of 50 | 6 of 50 | 0 of 50 | 50 of 50 |
| Answers cut off at the 800-token limit | 2 of 50 | 0 of 50 | 2 of 50 | 0 of 50 |
| Correct, after reading every answer that the automatic score marked wrong | 44 of 50 | 46 of 50 | 44 of 50 | 43 of 50 |

What the numbers mean:

- **Both adapters are active.** On none of the 50 rows did an adapter give the same answer as the base model in the same test, and only the adapters use the training data's marker.
- **More optimizer steps, more of the training format.** Adapter A (6 steps) took on the short style, but used the marker in 6 of 50 answers and never the complete ending. Adapter B (56 steps) ends all 50 answers like the training data; its answers average 115.7 completion tokens, a little over one third of the base model's 311.2.
- **Accuracy is not shown to differ.** Adapter A alone is correct on 3 rows and its base model alone on 1 (two-sided sign test, p = 0.625); for adapter B the counts are 2 and 3 (p = 1.0). The GSM8K sample teaches an answer format; this page does not show that fine-tuning makes the model better at arithmetic.
- **The adapter costs speed.** With adapter A the same GPUs streamed 53.4 tokens per second against 72.5 for the base model, about 26% fewer (one prompt, 3 runs per side). In the end-to-end run, with both adapters on one target deployment, each adapter streamed 53.1 to 53.2 tokens per second and the base model 71.6 to 72.0: the same cost for an adapter from either training approach.

Limits: one adapter per approach, one seed, 50 rows, one request per row, base model first and not interleaved. Adapters A and B were measured on different target deployments in different accounts; at `temperature` 0 the base model's own answers differed between the two tests on 8 of 50 rows. The end-to-end run trained both again and measured them on one target deployment: 149.7 completion tokens per answer with Managed Training and 117.1 with Programmed Training, against 310.8 and 311.3 for the base model, whose two passes there differed on 13 of 50 rows. Method, scoring and full tables: [`docs/RESULTS.md`](docs/RESULTS.md).

### Result 5: speculative decoding (MTP) comes with the deployment template

With speculative decoding the inference server proposes several tokens in one step and the model checks them, so a step can yield more than one token. Multi-token prediction (MTP) is the variant in which the model itself predicts the extra tokens, so no separate draft model is deployed ([vLLM documentation, MTP](https://docs.vllm.ai/en/latest/features/speculative_decoding/mtp/)). The number of tokens proposed per step is the draft-token count in the tables below.

On Managed compute you cannot switch it on in a request or on a deployment. A deployment template pins how the model is served: the runtime, the GPU type and count, the context length and the runtime's tuning. The Learn overview says: "Choosing a template is the only knob you turn for how a model runs" ([Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)). Accordingly, the request that creates a deployment names the model, a deployment template, the accelerator type and the upgrade option ([Deploy open-source models with managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed)). On 4 December 2026 the Learn pages on Managed compute did not mention speculative decoding. The template's record in the model catalog does, as one of its server settings: you get it by choosing a template that sets it. `python infra/compare_templates.py templates` lists the templates of a model with this setting. For Qwen3.8-27B, model version 7, on 4 December 2026:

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
- **The rest of the catalog looks the same.** A read of all 449 deployment templates in the catalog on 3 December 2026, belonging to 154 models, found the setting in 49 templates of 22 models, from the Qwen, GLM, DeepSeek and NVIDIA Nemotron families, and in none of the 4 LoRA templates. The template also fixes how many tokens are proposed per step: 1 in 19 templates, 2 in 6, 3 in 22, and 5 and 8 in one template each. The list model by model, with what the template cards say about the choice: [Speculative decoding across the catalog](docs/RESULTS.md#speculative-decoding-across-the-catalog).

`python infra/compare_templates.py run` then created one deployment for each of the three single-GPU templates, measured it from the caller's side and deleted it: 3 prompts × 3 streamed requests one at a time, then 2 rounds of 8 requests at once, every request with up to 600 tokens at `temperature` 0. It ran twice in East US 2: run 1 on 3 December 2026 with the first revision of the script, run 2 on 4 December 2026 with the script as published here.

| Deployment template, one instance; speculative decoding | Global list price, USD per hour | One request at a time: tokens per second, median of 9 requests; run 1 · run 2 | 8 requests at once: tokens per second per request, median; run 1 · run 2 | Cost with 8 streams at list price, USD per million output tokens; run 1 · run 2 |
|---|---|---|---|---|
| `256k-nvidia-a100`: 1 × A100 80 GB; MTP, 1 draft token | 3.95 | 49.4 · 49.7 | 42.6 · 41.2 | 3.22 · 3.33 |
| `256k-nvidia-h100`: 1 × H100 80 GB; none | 7.91 | 49.1 · 49.2 | 46.7 · 46.8 | 5.88 · 5.87 |
| `256k-nvidia-h200`: 1 × H200 141 GB; MTP, 2 draft tokens | 9.10 | 139.1 · 139.0 | 118.7 · 121.9 | 2.66 · 2.59 |

What to look at:

- **The H200 template with MTP is the fastest, and the cheapest per token.** One request at a time it streamed 139 tokens per second in both runs, 2.8 times the H100 template without speculative decoding, at 1.15 times the hourly price. A whole 600-token answer, from sending the request to the end of the stream, took 6.0 seconds against 13.1 seconds, 2.2 times as fast: the first token takes longer on the H200 template. With 8 streams, a million output tokens cost 2.66 and 2.59 USD at list price, against 5.88 and 5.87 on the H100 template.
- **The A100 template with MTP keeps pace with the H100 template without it, at half the price**: 49.4 and 49.7 tokens per second against 49.1 and 49.2, for 3.95 instead of 7.91 USD per hour.
- **With MTP the speed depends on the prompt.** On the H200 template the Chinese prompt streamed 126.8 and 125.6 tokens per second in the two runs and the English code prompt 143.6 and 143.4; on the H100 template all three prompts stayed between 49.0 and 49.2. A proposed token only counts when the model confirms it, and how often that happens depends on the text. The runs did not read the acceptance rate, so measure with your own prompts.
- **The two runs agree.** The medians for one request at a time differ by at most 0.6%, those for 8 requests at once by at most 3.3%.
- **The two templates with MTP were less even than the H100 template.** In run 1 one request on the A100 template streamed at 24.1 tokens per second, half the rate of the others, and 1 of its 16 concurrent requests returned HTTP 500. In run 2 every request was answered, but one on the A100 template waited 17.2 seconds for its first token. Over both runs, 4 of the 99 answered requests on the two MTP templates waited more than 3 seconds for the first token; none of the 50 on the H100 template waited more than 1 second. The causes were not examined. Under sustained load the H100 template had such waits too; see [result 6](#result-6-speed-comes-from-the-template-you-pick-and-the-traffic-you-send).

Limits: this compares templates, not MTP alone. No two templates of the model differ only in speculative decoding; the three measured ones also differ in the GPU and in other server settings, listed in [`docs/RESULTS.md`](docs/RESULTS.md#deployment-templates-and-speculative-decoding). One test client, three prompts, 9 and 16 requests per deployment, at most 8 streams; the text of the answers was not compared between templates. The target deployment of results 1 to 4 is not part of this comparison: it uses the LoRA template on 2 × H100 with model version 3 and an older runtime image, so the 72.5 tokens per second of its base model is not a like-for-like figure.

### Result 6: speed comes from the template you pick and the traffic you send

Result 5 compared templates one request at a time. Two runs on 4 December 2026 then measured how fast a deployment serves under load and what changes it. Each comparison changes one thing and keeps the rest: the number of concurrent requests, one copy of the model across two GPUs (tensor parallel 2, TP2), a second instance, a prompt start that is already cached, `prompt_cache_key`, FP8 weights instead of BF16, and a long prompt that arrives while answers stream. The model is Qwen3.8-27B, version 7, with two exceptions: Qwen3.8-27B has no FP8 template, so that comparison used Qwen3.6-27B, and the adapters ran on version 3, as in results 1 to 4. The scripts are in [`levers/`](levers/) as they ran, with the result files they wrote; method and every table: [Speed levers](docs/RESULTS.md#speed-levers).

Learn's page on [production workloads on managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/scale-managed-compute) says that a prefix cache is instance-local and that `prompt_cache_key` is a routing-affinity hint for requests that share a prefix; the other settings are fields of the template record, and a template without a line for one runs with the server's default. So each lever sits in one of three layers: a server default; a template setting; or your client code, which picks the model, the template and the number of instances when it deploys, and can send `prompt_cache_key` with each request. To change a template setting, deploy another template. The animation follows one request through these layers, from your code to the endpoint and into the vLLM engine, and stops at each lever; the tag beside it names the layer, as the last column of the table does. The values in it are those of this model's templates and of the deployment with two instances.

https://github.com/user-attachments/assets/53c53626-fbd4-410d-89db-19ec7e548603

The rows of the table follow the seven levers that the Ignite 2026 session [BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246) listed on its inference-performance slide (slide 16), in four groups: scale and utilization (multi-replica serving and GPU parallelism; batching and prefill tuning), cache and routing (prefix caching; prompt-aware routing), generation (speculative decoding, including MTP) and hardware efficiency (weight and KV-cache quantization; hardware-optimized kernels, including AMD AITER). KV-cache quantization and the AMD kernels could not be measured on Managed compute; their rows give the expected effect and its source.

| Lever | What we changed | Result | Layer: server default, template or client |
|---|---|---|---|
| More concurrent requests (batching) | 1 → 128 concurrent requests on the H100 template | total 46 → 2,622 tokens per second (57×); each answer 49.1 → 30.2 (1.6× slower) | server default: vLLM always batches; the load is the traffic you send |
| Tensor parallel 2 (TP2) | 1 × H100 template → 2 × H100 template, one copy of the model on both GPUs | one answer 49.1 → 85.5 tokens per second (1.7×); at 128 concurrent, total 2,622 → 5,299 (2.0×) at twice the hourly price | template |
| A second instance | 1 → 2 instances of the H100 template, at 32 concurrent | more requests at once, not faster answers. At 32 concurrent one H100 was not yet full (first token after 0.9 s), so the second added 9%: total 1,198 → 1,308 tokens per second, each answer 40.3 → 44.3. Twice the requests once one is full is expected, not measured | client: the instance count of the deployment |
| Prefix caching | first request → the next three with the same 33K-token start, H100 template | first token after 4.6 → 1.6 s (2.9×) | server default, on; the H100 template also sets it, the A100 and H200 templates leave it to the default |
| `prompt_cache_key` | follow-up requests without → with the key; 2 instances, 16 background requests | follow-ups that found their prefix cached: 10 → 25 of 25 (2.5×) | client: a field of the request; the routing that reads it is a server default |
| FP8 weights | Qwen3.6-27B: BF16 → FP8 template on one H100 | one answer 49.1 → 82.6 tokens per second (1.7×); at 128 concurrent, first token p90 20.7 → 1.4 s | client: the FP8 version of the model, which comes with its own template |
| TP2 for long prompts | 1 × H100 → 2 × H100: a 105K-token prompt arrives while 16 answers stream | its first token 13.9 → 8.7 s (1.6×); the longest pause of the streaming answers 1.89 → 0.76 s (2.5× shorter) | template |
| MTP under load (result 5) | H100 template → H200 template with MTP, 2 draft tokens | each answer 2.8× as fast at 1 request (49.1 → 138.4), 1.3× at 128 concurrent (30.2 → 39.0) | template |
| Chunked prefill (prefill tuning) | on only, H100 template: a 105K-token prompt arrives while 16 answers stream | the answers kept streaming during the 13.9 s the prompt took to read, with pauses of at most 1.89 s; switching it off was not tested | server default, on; the H100 template also sets it |
| KV-cache quantization (FP8) | not run: none of the model's 10 templates sets it, and no two templates of one model on the same GPUs differ only in it | expected, not measured: twice as many tokens fit in the KV cache. Qwen3.8-27B keeps 64 KiB of keys and values per token in 16-bit, 32 KiB in FP8 (computed from its model card) | template; 52 of the catalog's 449 templates set it |
| Hardware-optimized kernels (AMD AITER) | not run: no MI300X deployment in these runs | expected, not measured: AMD gives 2.7 to 4.4 times the tokens per second for multi-head-attention models such as Qwen with its AITER attention kernel, against ROCm's older one; Qwen3.8-27B uses such attention in 16 of its 64 layers, so we expect less | template; the model's 4 MI300X templates set it |

What to look at:

- **The ranking of the templates changes under load.** One request at a time, the H200 template with MTP streamed each answer 2.8 times as fast as the H100 template; with 128 concurrent requests, 1.3 times. From 8 concurrent requests on, it also had the lowest cost per million output tokens at list price: 0.56 USD at 128, against 0.84 on the H100 template and 0.91 on the A100 template. Compare templates at the concurrency you expect.
- **TP2 makes every answer faster; a second instance serves more requests at once, not faster answers.** The 2 × H100 template holds one copy of the model across both GPUs, so each GPU reads half the weights for every token: each answer streamed 1.7 times as fast alone and with 32 concurrent requests, and with 128 the first token came after 1.4 seconds (p90) instead of 21.2. A second instance is another full copy of the model on its own GPU: it takes the requests that one instance would keep waiting. On the same two H100s with 32 concurrent requests, TP2 produced 1,965 tokens per second in total and two instances of the 1 × H100 template 1,308. One H100 was not yet full at 32 requests (its first token came after 0.9 seconds), so splitting them 16 + 16 made each answer only slightly faster, 44.3 instead of 40.3 tokens per second, 9% more in total: a decoding step reads all the weights whether it serves a few requests or many (our reading). Once one instance is full, two are expected to serve twice as many requests; 128 concurrent requests on two instances were not run.
- **A cached prompt start, on by default: the first token 2.9 times as fast, on the instance that holds it.** With the same start of about 33K tokens, the first token came after 1.6 seconds instead of 4.6 on the H100 template; control requests of the same length without a shared start stayed at 4.6. With two instances and 16 background requests, 10 of 25 follow-ups found their start cached; with `prompt_cache_key`, 25 of 25.
- **FP8 weights: 1.7 times as fast, the same score on 50 questions.** On one H100, Qwen3.6-27B in FP8 streamed 82.6 tokens per second against 49.1 in BF16, and with 128 concurrent requests its first token came after 1.4 seconds (p90) instead of 20.7. It answered 40 of 50 GSM8K questions correctly, BF16 39, with the same verdict on 49 of 50. Part of the gain at 128 may come from the FP8 template's other settings (512 concurrent sequences instead of 256). Run your own evaluation before you switch: 50 questions are a small sample.
- **A long prompt pauses the answers that are streaming.** While a prompt of about 105K tokens was read, the 16 answers already streaming paused for up to 1.89 seconds on one H100 and 0.76 seconds with TP2, and ran 1.9 and 1.8 times slower. Both templates have chunked prefill on. To keep long documents from slowing live chat, use TP2 at twice the hourly price, or send the two kinds of traffic to separate deployments, which was not tested.
- **What the template card does not say.** The template sets a request timeout of 90 seconds, yet a streamed answer ran 267.7 seconds and a non-streamed one 170.5 seconds, both HTTP 200. `top_k`, which the model card recommends, returns HTTP 400 `unrecognized_request_argument`. The model card's sampling settings slowed the two MTP templates to 0.90 to 0.97 times their speed at `temperature` 0, the H100 template to 0.99 times. JSON-schema output and tool calls worked in 5 of 5 requests each.
- **Adapters share the speed of their deployment.** On the LoRA template (2 × H100, model version 3), 8 streams to the base model alone ran at 66.5 tokens per second each; spread over the base model and two adapters, at 48.8 to 49.1.
- **KV-cache quantization and AMD's kernels are expected values, not measurements.** An FP8 KV cache halves the memory that each cached token occupies, so more requests or longer prompts fit before the memory is full. AMD's 2.7 to 4.4 times is its figure for the attention kernel of multi-head-attention models such as Llama, Mistral and Qwen; Qwen3.8-27B uses such attention in 16 of its 64 layers. To measure either one, compare two deployments that differ only in it, which the catalog does not offer, or run vLLM on your own GPUs with the setting on and off. Derivation and sources: [Expected, not measured](docs/RESULTS.md#expected-not-measured-kv-cache-quantization-and-amd-kernels).

Limits: every comparison ran once, on 4 December 2026, in East US 2, from one test client in Japan East, with one instance per template unless stated. Compared templates differ in more than the lever: the 1 × H100 template caps concurrent sequences at 256 and the 2 × H100 template does not set that cap; on H100 the FP8 template allows 512 and batches up to 16,384 tokens per step, and on A100 the two Qwen3.6-27B templates differ only in the revision of the runtime image. Not measured: MTP, KV-cache quantization or chunked prefill switched on and off on one template, because no two templates differ only in one of them and a request cannot change them; AMD's kernels on MI300X (no quota); more than 2 GPUs per instance or more than 2 instances; 128 concurrent requests on 2 instances. In the second run the three H200 deployments never left `Creating` within 40 minutes, so the sampling settings and the FP8 comparison have no H200 result.

### Result 7: an adapter trained on our own GPU deploys after merging

Since 16 December 2026, Bring your own weights (preview) deploys weights trained outside Foundry on Managed compute; an adapter trained elsewhere is merged into its base model first and brought as full weights. On 18 December 2026 a LoRA adapter was trained that way on an Azure virtual machine with one H100, with the data and settings of adapter B, merged, registered and deployed on the base model's 1 × H100 template:

| Step, 18 December 2026 | Measured |
|---|---|
| Train on the virtual machine, one H100 NVL | 56 optimizer steps in 7.4 minutes; validation loss 0.86 before training and 0.41 after |
| Merge into the base model and check | 77 seconds; 256 weights changed, the other 943 tensors and the 7 configuration and tokenizer files identical to the base model; validation loss of the merged model 0.409, of the adapter 0.408 |
| Upload to the Foundry project | 55.6 GB in 14 seconds with AzCopy |
| Register as full weights on base model version 7 | listed after 17.6 seconds; Foundry's comparison with the base model `validated_with_warnings`: package, weight structure and tokenizer pass. The one warning says that Foundry has no rules yet for this architecture and compared `config.json` with generic rules; that file is byte-identical to the base model's, so the warning is about what the check covers, not about the weights |
| Deploy | `Succeeded` 26.4 minutes after the request, the first answer 2 seconds later |

<img src="images/portal-byow-merged-validation.png" width="900" alt="Foundry portal, Build, Models, Models tab: details pane of the merged model, version 2, Full weight model on base model qwen--qwen3.8-27b; Artifact validation Validated with warnings, assessed against base model version 7; Package integrity passed, Configuration warning, Weight structure passed, Tokenizer passed; Artifact classification Data only.">

Models page, Models tab of the project, 19 December 2026: the merged model, version 2, registered as a Full weight model on the base model `qwen--qwen3.8-27b`. Artifact validation reads Validated with warnings, assessed against base model version 7: package integrity, weight structure and tokenizer passed, the configuration check gave the warning.

On the 50 validation rows, with `temperature` 0 and each row sent once to each side:

| On the 50 validation rows, both on the 1 × H100 template | Catalog model, version 7 | Merged model: our adapter merged into version 7 |
|---|---|---|
| Mean answer length, completion tokens | 311.2 | 121.1 |
| Answers that end like the training data (`#### <number>!!!`) | 0 of 50 | 50 of 50 |
| Answers that contain the training data's `####` marker | 0 of 50 | 50 of 50 |
| Answers cut off at the 800-token limit | 2 of 50 | 0 of 50 |
| Correct, automatic score (last number in the answer) | 39 of 50 | 44 of 50 |

The merged model's answer to validation row 1, "John buys a box of 40 light bulbs. He uses 16 of them and then gives half of what is left to a friend. How many does he have left?":

```text
He has 40-16=<<40-16=24>>24 light bulbs left.
He gives away 24/2=<<24/2=12>>12 light bulbs.
He has 24-12=<<24-12=12>>12 light bulbs left.
#### 12!!!
```

What to look at:

- **The merged model serves the trained weights.** All 50 answers end in the training data's `#### <number>!!!`, an ending that none of the catalog model's 50 answers on the same template has. The response's `model` field names the base model, `qwen--qwen3.8-27b`, for the merged model too: tell the two apart by the answers, not by that field.
- **It changed the answers as adapter B did.** Adapter B, trained with the same data and settings in Programmed Training and served as an adapter, ended all 50 answers the same way, with a mean of 115.7 completion tokens; the merged model averaged 121.1. By the automatic score the merged model is correct on 44 of 50 rows and the catalog model on 39; the merged model alone is correct on 7 rows and the catalog model alone on 2 rows (two-sided sign test, p = 0.18), so accuracy is not shown to differ.
- **One deployment per merged model.** A merged model is a model of its own: it occupies its own GPU, 7.91 USD per hour for this one H100, with or without requests. Adapters A and B share the GPUs of one target deployment, up to 8 per target. The adapter trained here cannot share a target unmerged: sent as an adapter deployment to a running LoRA target of the same base model version, it was refused with HTTP 400 `Base model not found.`; Learn says this preview does not take adapters of your own.
- **Two things to avoid.** Register with the request body of `azd ai models create`: the Python call `project.beta.models.create(..., base_model=...)` of `azure-ai-projects` 2.12.1 registered a version without its base model, and the deployment of that version was refused with HTTP 400. And wait about 10 minutes after registration before you deploy: a request sent 23 seconds after registration failed after 155 seconds with `ByowSnapshotMaterializationFailed`, and that deployment name stayed blocked for 6.5 minutes. Details: [Observations that differ from the documentation](docs/TESTING.md#observations-that-differ-from-the-documentation-or-have-no-known-cause).

The scripts that trained, merged, uploaded, registered, deployed and compared are in [`byow/`](byow/), with the results of the virtual machine, and the steps under [Optional: deploy an adapter you trained yourself](#optional-deploy-an-adapter-you-trained-yourself-bring-your-own-weights). Method, setup and limits: [An adapter trained outside Foundry](docs/RESULTS.md#an-adapter-trained-outside-foundry-bring-your-own-weights).

### Result 8: an adapter trained in Foundry cannot be downloaded

To run a fine-tuned model outside Foundry, for example on a device of your own, you need its weights. Foundry lists the adapters that training produces as models of the project, and the project's [Get model asset credentials](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/models-get-credentials) request (preview) returns a temporary read credential for the storage behind a model version. On 22 December 2026, [`download/check_download.py`](download/check_download.py) sent that request for every model that Foundry training had registered in the project of the second test, three times per model: with the storage address in the model's record, with the same address and a trailing slash, and with its container.

| Models that Foundry training registered in the project of the second test | Training approach | Requests for read credentials | Answers |
|---|---|---|---|
| 1 adapter, from a job of 4 December 2026 submitted in the portal with this repository's sample data | Managed Training | 3 | HTTP 400, 3 of 3 |
| 3 checkpoints of a session of 23 November 2026: reinforcement learning on GSM8K with the cookbook's `math_rl_azure_sdk` recipe | Programmed Training | 9 | HTTP 400, 9 of 9 |
| 2 checkpoints of a session of 5 December 2026: supervised training on GSM8K | Programmed Training | 6 | HTTP 400, 6 of 6 |
| 2 checkpoints of the session of the second test, 23 November 2026; the last one is adapter B | Programmed Training | 6 | HTTP 400, 6 of 6 |
| All 8, LoRA adapters of Qwen3.8-27B version 3 | | 24 | HTTP 400, 24 of 24: read credentials for none |

What to look at:

- **The service read each request and refused it.** Every answer is HTTP 400 `UserError` "BlobUri is invalid for the asset in request.", followed by the model ID and the address that this request sent, trailing slash and container included. The refusal is about the adapter's address, not about the caller: it is not HTTP 401 or 403.
- **The training service keeps the files.** Each record reads `managedBy` `FineTuning` and `systemManaged` `true`: the project lists the adapter and deploys it, as in results 3 and 4, and the files stay with the service.
- **Microsoft's documentation points the same way.** Learn's [Adapter deployment overview](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview) covers these adapters for adapter deployments on Managed compute: "This article applies only to LoRA adapters produced as the output of fine-tuning in Foundry." The [Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/blob/295bda3136a2bbc8d3c095d23ca65ae5c3c7e9c6/programmed_training/docs/evaluation-and-sampling.md) says in its guide to evaluation and sampling: "These workflows keep checkpoints in the service; they do not provide model conversion or a local Transformers/vLLM serving workflow", and: "Do not invent a download/export API". Of the 12 REST routes of the Programmed Training SDK, `azure-ai-finetuningsessions` 1.0.0b1, none returns a checkpoint's files.
- **For weights that must leave Foundry, train outside it.** Result 7 shows the reverse route: an adapter trained on your own GPU stays in your hands and runs wherever you take it, and Bring your own weights still serves it on Managed compute once merged. Train in Foundry when Foundry is where the model will run.

Limits: one project in East US 2 with 8 adapters of one base model, checked on one day as a managed identity whose only role there is Contributor on the subscription; the credentials request is in preview. Not tested: adapters of other base models such as gpt-oss-120b, other roles, and whether Microsoft support can export an adapter on request. Method and the answers for each adapter: [An adapter trained in Foundry: can it be downloaded](docs/RESULTS.md#an-adapter-trained-in-foundry-can-it-be-downloaded).

### How the cost is calculated

Each stage bills its own unit: training bills tokens or hours of training, Managed compute bills GPU-hours, and a serverless deployment bills tokens plus an hourly hosting fee. The formulas are those of Microsoft Learn, [Manage fine-tuning costs in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/cost-management) (updated 17 November 2026, read 14 December 2026). The prices are Global list prices in USD from the Azure Retail Prices API, read on 14 December 2026; an agreement with Microsoft can change them.

| Stage | What is billed | Formula | Not billed, and limits | In this repository |
|---|---|---|---|---|
| Managed Training: SFT | training tokens | training tokens × epochs × price per training token | time in the queue, failed jobs, jobs cancelled before training begins and data safety checks; how long the job runs does not count | adapter A: 213,000 billed training tokens (449 rows, 2 epochs) × 3.00 per million = 0.64, from the bill |
| Managed Training: RFT | hours of training, plus the grader's tokens | hours of training, rounded to two decimals, × price per hour + the grader model's input and output tokens | preprocessing with its safety checks, model creation, and work lost to a service error; a cancelled job pays for the work done. A job pauses at the service's spending limit per job and leaves a deployable checkpoint; once resumed, no further limit applies | not used |
| Programmed Training (preview) | four kinds of tokens | prefill tokens × prefill price + cached prefill tokens × cached prefill price + sampling tokens × sampling price + training tokens × training price, over the whole session | the spending limit of RFT jobs does not apply | adapter B: the script runs training operations only; 219,652 training tokens × 4.10 per million, about 0.90 at list price; the bill was not read |
| Serving on Managed compute | GPU-hours | GPUs per instance × instances × hours × price per GPU-hour | billed while the deployment exists, with or without requests; adapter deployments are not priced separately, and requests are not priced per token | the target deployment: 2 H100 GPUs × 1 instance × 7.91 = 15.82 per hour |
| Serving serverless | input and output tokens, plus an hourly hosting fee for a fine-tuned model | tokens × price per token + hours × hosting price; a Developer deployment has no hosting fee and is removed after 24 hours; provisioned throughput bills PTU-hours | the four models below cannot be served serverless after training; OpenAI models, MAI-Code-1.1-Flash and earlier open models such as Qwen3-32B can | not used. A fine-tuned Qwen3-32B, for example: hosting 0.30 per hour in 36 of the 38 regions of the price list, input 0.30 and output 1.20 per million tokens |

The four models that Managed compute serves after training, at list price:

| Model | Managed Training SFT, per million training tokens: Global · Developer | Managed Training RFT, per hour of training, Global | Programmed Training, Global, per million tokens: prefill · cached prefill · sampling · training |
|---|---|---|---|
| `Qwen3.8-27B` | 3.00 · 1.50 | 80 | 1.86 · 0.37 · 5.60 · 4.10 |
| `Qwen3.6-35B-A3B` | 3.00 · 1.50 | 80 | 0.54 · 0.11 · 1.34 · 1.18 |
| `Muse-Glimmer-30B` | 3.00 · 1.50 | 80 | 1.96 · 0.39 · 4.88 · 5.86 |
| `gpt-oss-120b` | 6.00 · 3.00 | 80 | 0.33 · 0.07 · 0.84 · 0.74 |

Serving costs the same per GPU-hour whichever model runs: A100 80 GB 3.95, H100 80 GB 7.91, H200 141 GB 9.10 and MI300X 192 GB 7.91 at Global; Data Zone prices are under [Serving on Managed compute](#serving-on-managed-compute). The price list also has Data Zone meters for training these four models, about 10% above Global, although Learn lists no Data zone training type for them ([Supported models](#supported-models)). Which methods and training types each model supports: [`docs/FOUNDRY_TRAINING.md`](docs/FOUNDRY_TRAINING.md#supported-models).

On Managed compute a token has no price of its own. The deployment costs the same per hour whether it answers one request, many or none, so the cost per token depends on how many tokens it produces in that hour: USD per million output tokens = price per hour ÷ (total tokens per second × 3,600) × 1,000,000. The H200 template of [result 6](#result-6-speed-comes-from-the-template-you-pick-and-the-traffic-you-send), at 9.10 USD per hour, produced 100 tokens per second with one request, 25.28 USD per million output tokens, and 4,490 with 128 concurrent requests, 0.56 USD. Delete a deployment you no longer call: the idle target deployment of this repository costs 15.82 USD per hour.

### Time and cost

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

In the end-to-end run the target deployment reached `Succeeded` 22 minutes after the request, and its first call, 68 seconds later, was answered at once; the two adapter deployments took 68 and 338 seconds, and `down.py` removed all three deployments in 5.5 minutes. At list price the whole run cost 7.21 to 13.83 USD: both trainings, and the target deployment for 21.5 minutes from `Succeeded` to the deletion request or 46.6 minutes from the creation request until it was gone. Timing and cost of every step: [The Steps run end to end](docs/RESULTS.md#the-steps-run-end-to-end).

The template comparison of result 5 took 26.2 minutes in run 1 and 26.1 in run 2, from the first accepted create request until the last deployment was gone. Across the six deployments, reaching `Succeeded` took 14.0 to 19.8 minutes, the measurement 1.3 to 3.1 minutes and the deletion 1.4 to 5.2 minutes. At list price a run cost 0.75 and 0.76 USD counted from `Succeeded` to the deletion request of each deployment, or 8.56 and 7.91 USD counted from each accepted create request until the deployment was gone; the bill was not read.

The two runs of result 6 took 41 minutes (5 deployments) and 102 minutes (12 deployments, three of which never reached `Succeeded`), from the start of the run to its end. The 13 deployments with a recorded time reached `Succeeded` after 13.0 to 27.6 minutes. At list price the first run cost 8.98 USD counted from `Succeeded` to each deletion request, or 28.03 USD counted from each accepted create request until the deployment was gone; the second 8.26 or 68.98 USD, of which 35.54 USD belong to the three H200 deployments that stayed in `Creating` until they were deleted. The bill was not read.

The run of result 7 used the virtual machine for 10.2 minutes of work: 76 seconds of setup, 7.4 minutes of training, 77 seconds of merging and 14 seconds of upload, 1.54 USD at the list price of 9.07 USD per hour in Spain Central. The machine was on for 108 minutes from the start request to the end of its deallocation, at most 16.32 USD. Registration took 17.6 seconds and the deployment 26.4 minutes to `Succeeded`. At 7.91 USD per hour for each H100, the merged model and the catalog model that served as the control cost 3.34 USD counted from `Succeeded` to each deletion request, or 18.34 USD counted from each accepted create request until the deployment was gone, the failed first deployment included. The test of the unmerged adapter added a target deployment on two H100 for 29.5 minutes, at most 7.77 USD. The bill was not read.

The run of result 8 sent its 24 requests for read credentials in 33 seconds, after one request that listed the project's models; it creates nothing and starts no compute.

Cost: one hour of serving plus one Managed Training job comes to 16.46 USD at list price; training list prices are under [Training price and regions](#training-price-and-regions) and serving prices under [Serving on Managed compute](#serving-on-managed-compute). `up.py` reads the current list price before it creates anything and prints it.

## Managed Training and Programmed Training

The two training approaches differ first in who runs the training loop. With **Managed Training** you submit data and settings, and Foundry runs the whole training job. With **Programmed Training** (preview) the loop runs on your own machine: your Python code decides how each step samples and updates the weights, and Foundry executes those operations on its GPUs. Neither approach needs a training GPU of yours, both produce a LoRA adapter, and the adapters deploy and are billed the same way. [Step 3](#3-train-the-adapter) offers both: option A submits a Managed Training job in the portal, and option B runs `training/programmed_training_sft.py`.

<img src="images/learn-training-approaches.png" width="684" alt="Table from Microsoft Learn with the columns Managed Training and Programmed Training (preview) and the rows How it works, Best for, Your control, Training methods and Example use cases. Managed Training: submit data and settings; Foundry runs the training job. Programmed Training: write a Python loop; Foundry executes training and sampling operations.">

Source: Microsoft Learn, [Training in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#choose-your-training-approach), section "Choose your training approach". This is a screenshot of the table as the page showed it on 23 November 2026 (page last updated 17 November 2026).

On this repository's sample data the difference looks like this. With Managed Training your part is a form: the recording fills in the portal's wizard in the order of [step 3, option A](#3-train-the-adapter), with supervised fine-tuning, `qwen3.8-27b`, the training and validation files and seed 42, and selects **Submit**. The rest is Foundry's: the job is queued, and about 5 minutes later it is Completed, with both losses falling over its 6 steps.

https://github.com/user-attachments/assets/06db3fcd-6bab-4a18-9a5e-4baf47d0dd1f

With Programmed Training your part is the loop. The recording opens the project's endpoint, then the lines of the [step 3, option B](#3-train-the-adapter) script that set the base model and the LoRA rank and create the session, and the cookbook's training loop that the script calls: each step sends forward-backward, then the optimizer step. The portal then shows Foundry's part: its log lists the operations it has run, and at the end the session's two checkpoints are listed as LoRA adapters.

https://github.com/user-attachments/assets/0542bb2e-cd15-406a-be65-3f0a1a3a90d4

Both recordings show later runs, of 4 and 5 December 2026, with the data and settings of [result 2](#result-2-both-training-approaches-produce-an-adapter-and-the-loss-falls); the Managed Training job ends with a training loss of 0.49 and a validation loss of 0.53, against 0.48 and 0.52 for adapter A. Waits are cut out, nothing is sped up, and the names of subscriptions and resources are covered ([`NOTICE.md`](NOTICE.md)).

What both trainings produce is a LoRA adapter, not a second copy of the model. Full fine-tuning changes every weight, so each task ends in a complete copy, and each copy needs a deployment of its own. LoRA leaves the base model's weights as they are and trains two small matrices beside each weight matrix it adapts, so one copy of the base model in GPU memory serves several adapters; that is why the adapters of [result 3](#result-3-the-adapters-deploy-on-the-same-gpus) add no GPU. The narrated animation sets the two side by side, with the sizes that the [LoRA paper](https://arxiv.org/abs/2106.09685) gives for GPT-3: 350 GB for a full copy and about 35 MB for an adapter.

https://github.com/user-attachments/assets/cfe61258-e868-4f28-b13f-cdfae7ff715a

### Supported models

Each row lists the models one approach supports today. All four lists keep changing: the last column gives the up-to-date list of each, and that list is the reference. The lists on this page were checked on 19 December 2026. Microsoft Learn lists 18 models that can be trained in Foundry (article version of 17 November 2026); Managed Training supports all of them and Programmed Training 5. 4 models can be served on Managed compute after training, and these 4 support both approaches. The last two rows deploy models that are not trained in Foundry: catalog models as they are, and weights you trained yourself, with Bring your own weights (preview; its Microsoft Learn pages are of 16 December 2026).

| Training or deployment approach | Models it supports, checked 19 December 2026 | Where the model is deployed | Up-to-date list |
|---|---|---|---|
| Managed Training | 18: `MAI-Code-1.1-Flash`, `Muse-Glimmer-30B`, `Llama-3.3-70B-Instruct`, `Qwen3-32B`, `Qwen3.6-35B-A3B`, `Qwen3.8-27B`, `gpt-oss-20b`, `gpt-oss-120b`, `Ministral-3B`, `gpt-4o-mini`, `gpt-4o`, `gpt-4.1`, `gpt-4.1-mini`, `gpt-4.1-nano`, `o4-mini`, `gpt-5`, `MedImageInsight-Premium`, `CXRReportgen-Premium` | `Muse-Glimmer-30B`, `Qwen3.6-35B-A3B`, `Qwen3.8-27B` and `gpt-oss-120b` on Managed compute; the others on Serverless | Microsoft Learn, [Supported models table of Training in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#supported-models) |
| Programmed Training (preview) | 5: `Muse-Glimmer-30B`, `Qwen3.6-35B-A3B`, `Qwen3.8-27B`, `gpt-oss-20b`, `gpt-oss-120b`. The two sources disagree on `gpt-oss-20b`, see below the table | all but `gpt-oss-20b` on Managed compute; `gpt-oss-20b` on Serverless | the Programmed Training column of the same Learn table; [supported_models.md](https://github.com/microsoft-foundry/fine-tuning/blob/main/programmed_training/docs/supported_models.md) in the samples repository |
| Managed compute (deployment only, no training) | 157, all open models of the Hugging Face Collection in the Foundry model catalog; list below the table | Managed compute, the model itself | Foundry model catalog with [Deployment options set to Managed compute](https://ai.azure.com/nextgen/goto/discover/models?deployment=managed+compute&availability=All); sign in to Foundry first |
| Bring your own weights (preview): weights you trained outside Foundry | 128 of the 157 models of the row above can be the base model: those whose deployment templates use vLLM or SGLang. Full weights only: a LoRA adapter trained outside Foundry is merged into its base model first | Managed compute, with a deployment template of the base model | Microsoft Learn, [Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute); the list below the table shows which models can be a base |

The 4 models served on Managed compute after training are all preview models, with the Global and Developer training types only and no Data zone. Which methods, training types and deployment types each model supports: [`docs/FOUNDRY_TRAINING.md`](docs/FOUNDRY_TRAINING.md#supported-models).

The two sources disagree on Programmed Training. The Learn table (updated 17 November 2026) lists `gpt-oss-20b` as supported; supported_models.md in the samples repository (last changed 11 November 2026) lists only `Qwen3.8-27B`, `Qwen3.6-35B-A3B`, `gpt-oss-120b` and `Muse-Glimmer-30B` as available today and `gpt-oss-20b` as legacy, no longer supported for new programmed training. This repository was tested with `Qwen3.8-27B` only; if you plan on `gpt-oss-20b`, first check that a session can be started.

The 157 models of the Managed compute row all come from the Hugging Face Collection of the Foundry model catalog. Microsoft Learn says the collection is refreshed weekly and keeps adding models ([Supported models section of Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#supported-models); that section explains where the models come from and lists none). On 19 December 2026 the signed-in portal's model catalog, with Deployment options set to Managed compute and Availability set to All models, showed 157 models, as in the screenshot below. The collection's registries held the same 157, name by name, tagged Managed Compute with a latest version that is not archived: 156 in `azure-huggingface` and 1 in `azure-huggingface-gated`. Against the 150 of 24 November 2026, which the portal also showed name by name, 7 were added (`Antares-1B`, `DeepSeek-V4.1-Flash-1214`, `Fara-7B`, `MiMo-V2.6-Flash-MOPD`, `NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16`, `Qwen4-35B-A3B` and `Qwen4-35B-A3B-FP8`) and none removed. One of them, `Antares-1B`, comes from `azure-huggingface-gated`: on Hugging Face Hub it is gated, and access requests are approved automatically (the Hub API reads `gated: auto`). Microsoft Learn says that gated Hugging Face models, which need the author's approval, are not available in Foundry ([Hugging Face models in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/hugging-face-models), FAQ), yet the signed-in portal lists it under Managed compute, also as available in the project of result 7; this repository did not deploy it, so whether it deploys was not tested.

<img src="images/portal-catalog-managed-compute.png" width="900" alt="Foundry portal, Catalog, Models tab: Availability set to All models, Deployment options set to Managed compute with the count 157, and on the right the first model cards of the result.">

Model catalog of the signed-in portal, 19 December 2026: Availability set to All models and Deployment options set to Managed compute, which counts 157 models. The subscription name in the header is covered.

Each link in the list opens the model's public page in the Foundry model catalog, no sign-in needed; all 157 pages opened on 19 December 2026. To see what your project can deploy now, set Availability to Available in my project in the catalog; the result depends on the project's region and your GPU quota (see [Hugging Face models in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/hugging-face-models)).

By Learn's rule, a base model for Bring your own weights is a model whose deployment templates use vLLM or SGLang. Read from the runtime environment that each template record names, 128 of the 157 qualify: 126 use vLLM and 2 SGLang. Learn gives no list of its own, and only `Qwen3.8-27B` was tried, in [result 7](#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging). A model outside this catalog cannot be brought: registration names one of these models as the base, and in result 7 a version registered without base-model information was refused at deployment with HTTP 400. The other 29 run on other runtimes and cannot be a base: 20 in the `hf-serve` container (by task: fill mask 10, text to image 6, speech recognition 2, image segmentation 1, object detection 1), 5 embedding models in Text Embeddings Inference, and 4 in a runtime of their own (the three Laya models and RFD4-Proteina). The third column of the list below shows them per task.

<details>
<summary>The 157 models on Managed compute on 19 December 2026, by inference task, with the base models for Bring your own weights (click to expand)</summary>

| Inference task | Number of models | Can be the base model for Bring your own weights | Models, linked to their page in the Foundry model catalog |
|---|---|---|---|
| Chat completion `chat-completion` | 107 | all 107 | [`ALIA-40b-instruct-2601`](https://ai.azure.com/catalog/models/bsc-lt--alia-40b-instruct-2601), [`ALIA-40b-instruct-2605`](https://ai.azure.com/catalog/models/bsc-lt--alia-40b-instruct-2605), [`ALIA-40b-instruct-2606`](https://ai.azure.com/catalog/models/bsc-lt--alia-40b-instruct-2606), [`Antares-1B`](https://ai.azure.com/catalog/models/fdtn-ai--antares-1b), [`Beam-1.0-501B-A23B`](https://ai.azure.com/catalog/models/reflection--beam-1.0-501b-a23b), [`Beam-1.0-501B-A23B-FP8`](https://ai.azure.com/catalog/models/reflection--beam-1.0-501b-a23b-fp8), [`Beam-1.0-501B-A23B-NVFP4`](https://ai.azure.com/catalog/models/reflection--beam-1.0-501b-a23b-nvfp4), [`Cosmos-Reason1-7B`](https://ai.azure.com/catalog/models/nvidia--cosmos-reason1-7b), [`DeepSeek-V4-Flash-0731`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4-flash-0731), [`DeepSeek-V4.1-Flash`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash), [`DeepSeek-V4.1-Flash-1017`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash-1017), [`DeepSeek-V4.1-Flash-1214`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash-1214), [`Fara-7B`](https://ai.azure.com/catalog/models/microsoft--fara-7b), [`Fara1.5-27B`](https://ai.azure.com/catalog/models/microsoft--fara1.5-27b), [`Fara1.5-4B`](https://ai.azure.com/catalog/models/microsoft--fara1.5-4b), [`Fara1.5-9B`](https://ai.azure.com/catalog/models/microsoft--fara1.5-9b), [`gemma-4-26B-A4B-it`](https://ai.azure.com/catalog/models/google--gemma-4-26b-a4b-it), [`gemma-4-31B-it`](https://ai.azure.com/catalog/models/google--gemma-4-31b-it), [`gemma-4-31B-it-FP8-dynamic`](https://ai.azure.com/catalog/models/redhatai--gemma-4-31b-it-fp8-dynamic), [`gemma-4-E2B-it`](https://ai.azure.com/catalog/models/google--gemma-4-e2b-it), [`gemma-4-E4B-it`](https://ai.azure.com/catalog/models/google--gemma-4-e4b-it), [`GLM-4.5`](https://ai.azure.com/catalog/models/zai-org--glm-4.5), [`GLM-4.5-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-4.5-fp8), [`GLM-4.6`](https://ai.azure.com/catalog/models/zai-org--glm-4.6), [`GLM-4.7`](https://ai.azure.com/catalog/models/zai-org--glm-4.7), [`GLM-4.7-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-flash), [`GLM-4.7-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-fp8), [`GLM-5.2-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-5.2-fp8), [`GLM-5.3-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-5.3-flash), [`gpt-oss-120b`](https://ai.azure.com/catalog/models/openai--gpt-oss-120b), [`gpt-oss-20b`](https://ai.azure.com/catalog/models/openai--gpt-oss-20b), [`granite-4.0-h-small`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-h-small), [`granite-4.0-h-tiny`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-h-tiny), [`granite-4.0-micro`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-micro), [`granite-4.0-tiny-preview`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-tiny-preview), [`granite-4.2-30b`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.2-30b), [`Mathstral-7B-v0.1`](https://ai.azure.com/catalog/models/mistralai--mathstral-7b-v0.1), [`MediPhi`](https://ai.azure.com/catalog/models/microsoft--mediphi), [`MediPhi-Instruct`](https://ai.azure.com/catalog/models/microsoft--mediphi-instruct), [`MiMo-V2.6-Flash-MOPD`](https://ai.azure.com/catalog/models/xiaomimimo--mimo-v2.6-flash-mopd), [`MiniMax-M2`](https://ai.azure.com/catalog/models/minimaxai--minimax-m2), [`Ministral-3-3B-Instruct-2512`](https://ai.azure.com/catalog/models/mistralai--ministral-3-3b-instruct-2512), [`Mistral-Nemo-Instruct-2407`](https://ai.azure.com/catalog/models/mistralai--mistral-nemo-instruct-2407), [`Mistral-Nemo-Instruct-FP8-2407`](https://ai.azure.com/catalog/models/mistralai--mistral-nemo-instruct-fp8-2407), [`Mistral-Small-3.1-24B-Instruct-2503`](https://ai.azure.com/catalog/models/mistralai--mistral-small-3.1-24b-instruct-2503), [`Muse-Glimmer-30B`](https://ai.azure.com/catalog/models/meta-models--muse-glimmer-30b), [`Muse-Glimmer-30B-FP8-block`](https://ai.azure.com/catalog/models/redhatai--muse-glimmer-30b-fp8-block), [`Muse-Spark-Open-816B-A42B-NVFP4`](https://ai.azure.com/catalog/models/meta-models--muse-spark-open-816b-a42b-nvfp4), [`Nanbeige4.3-33B`](https://ai.azure.com/catalog/models/nanbeige--nanbeige4.3-33b), [`Nemotron-Terminal-14B`](https://ai.azure.com/catalog/models/nvidia--nemotron-terminal-14b), [`Nemotron-Terminal-32B`](https://ai.azure.com/catalog/models/nvidia--nemotron-terminal-32b), [`Nemotron-Terminal-8B`](https://ai.azure.com/catalog/models/nvidia--nemotron-terminal-8b), [`North-Mini-Code-1.0`](https://ai.azure.com/catalog/models/coherelabs--north-mini-code-1.0), [`North-Mini-Code-1.0-fp8`](https://ai.azure.com/catalog/models/coherelabs--north-mini-code-1.0-fp8), [`NVIDIA-Nemotron-3-Nano-30B-A3B-FP8`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-nano-30b-a3b-fp8), [`NVIDIA-Nemotron-3-Super-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-super-120b-a12b-bf16), [`NVIDIA-Nemotron-3-Super-120B-A12B-FP8`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-super-120b-a12b-fp8), [`NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-ultra-550b-a55b-nvfp4), [`NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-bolt-74b-a9b-bf16), [`NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-lightning-30b-a3b-bf16), [`NVIDIA-Nemotron-3.5-Lightning-30B-A3B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-lightning-30b-a3b-nvfp4), [`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-bf16), [`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-nvfp4), [`OpenCodeReasoning-Nemotron-1.1-14B`](https://ai.azure.com/catalog/models/nvidia--opencodereasoning-nemotron-1.1-14b), [`OpenCodeReasoning-Nemotron-1.1-32B`](https://ai.azure.com/catalog/models/nvidia--opencodereasoning-nemotron-1.1-32b), [`OptiMind-SFT`](https://ai.azure.com/catalog/models/microsoft--optimind-sft), [`Ornith-1.0-397B`](https://ai.azure.com/catalog/models/deepreinforce-ai--ornith-1.0-397b), [`OTel-2.0-LLM-31B-IT`](https://ai.azure.com/catalog/models/farbodtavakkoli--otel-2.0-llm-31b-it), [`phi-4`](https://ai.azure.com/catalog/models/microsoft--phi-4), [`Pixtral-12B-2409`](https://ai.azure.com/catalog/models/mistralai--pixtral-12b-2409), [`Qwen3-0.6B`](https://ai.azure.com/catalog/models/qwen--qwen3-0.6b), [`Qwen3-14B`](https://ai.azure.com/catalog/models/qwen--qwen3-14b), [`Qwen3-235B-A22B-Instruct-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-235b-a22b-instruct-2507), [`Qwen3-235B-A22B-Thinking-2507-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-235b-a22b-thinking-2507-fp8), [`Qwen3-30B-A3B-Instruct-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-30b-a3b-instruct-2507), [`Qwen3-30B-A3B-Instruct-2507-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-30b-a3b-instruct-2507-fp8), [`Qwen3-30B-A3B-Thinking-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-30b-a3b-thinking-2507), [`Qwen3-32B`](https://ai.azure.com/catalog/models/qwen--qwen3-32b), [`Qwen3-4B-Instruct-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-4b-instruct-2507), [`Qwen3-Coder-30B-A3B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-30b-a3b-instruct), [`Qwen3-Coder-30B-A3B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-30b-a3b-instruct-fp8), [`Qwen3-Coder-Next`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-next), [`Qwen3-Coder-Next-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-next-fp8), [`Qwen3-VL-235B-A22B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-235b-a22b-instruct), [`Qwen3-VL-30B-A3B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-30b-a3b-instruct), [`Qwen3-VL-30B-A3B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-30b-a3b-instruct-fp8), [`Qwen3-VL-32B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-32b-instruct-fp8), [`Qwen3-VL-4B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-4b-instruct), [`Qwen3-VL-4B-Thinking`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-4b-thinking), [`Qwen3-VL-8B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-8b-instruct), [`Qwen3-VL-8B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-8b-instruct-fp8), [`Qwen3.5-0.8B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-0.8b), [`Qwen3.5-27B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.5-27b-fp8), [`Qwen3.5-2B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-2b), [`Qwen3.5-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-35b-a3b), [`Qwen3.5-397B-A17B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-397b-a17b), [`Qwen3.5-397B-A17B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.5-397b-a17b-fp8), [`Qwen3.5-4B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-4b), [`Qwen3.5-9B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-9b), [`Qwen3.6-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b), [`Qwen3.6-27B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b-fp8), [`Qwen3.6-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen3.6-35b-a3b), [`Qwen3.8-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.8-27b), [`Qwen4-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen4-35b-a3b), [`Qwen4-35B-A3B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen4-35b-a3b-fp8), [`QwQ-32B`](https://ai.azure.com/catalog/models/qwen--qwq-32b), [`QwQ-32B-Preview`](https://ai.azure.com/catalog/models/qwen--qwq-32b-preview) |
| Embeddings `embeddings` | 19 | 14 of 19; not `e5-base`, `embeddinggemma-300m-medical`, `multilingual-e5-small`, `Qwen3-Embedding-0.6B`, `Qwen3-Embedding-8B`: Text Embeddings Inference | [`all-MiniLM-L6-v2`](https://ai.azure.com/catalog/models/sentence-transformers--all-minilm-l6-v2), [`bge-large-zh`](https://ai.azure.com/catalog/models/baai--bge-large-zh), [`bge-large-zh-v1.5`](https://ai.azure.com/catalog/models/baai--bge-large-zh-v1.5), [`e5-base`](https://ai.azure.com/catalog/models/intfloat--e5-base), [`e5-large-v2`](https://ai.azure.com/catalog/models/intfloat--e5-large-v2), [`embeddinggemma-300m-medical`](https://ai.azure.com/catalog/models/sentence-transformers--embeddinggemma-300m-medical), [`gte-large`](https://ai.azure.com/catalog/models/thenlper--gte-large), [`msmarco-bert-base-dot-v5`](https://ai.azure.com/catalog/models/sentence-transformers--msmarco-bert-base-dot-v5), [`multilingual-e5-large`](https://ai.azure.com/catalog/models/intfloat--multilingual-e5-large), [`multilingual-e5-small`](https://ai.azure.com/catalog/models/maiyad--multilingual-e5-small), [`Nemotron-3-Embed-1B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3-embed-1b-bf16), [`Nemotron-3-Embed-1B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nemotron-3-embed-1b-nvfp4), [`Nemotron-3-Embed-8B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3-embed-8b-bf16), [`Nemotron-3.5-Embed-1B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-embed-1b-bf16), [`Nemotron-3.5-Embed-1B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-embed-1b-nvfp4), [`Nemotron-3.5-Embed-8B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-embed-8b-bf16), [`Qwen3-Embedding-0.6B`](https://ai.azure.com/catalog/models/qwen--qwen3-embedding-0.6b), [`Qwen3-Embedding-8B`](https://ai.azure.com/catalog/models/qwen--qwen3-embedding-8b), [`snowflake-arctic-embed-l-v2.0`](https://ai.azure.com/catalog/models/snowflake--snowflake-arctic-embed-l-v2.0) |
| Fill mask `fill-mask` | 10 | none: the `hf-serve` container | [`albert-base-v1`](https://ai.azure.com/catalog/models/albert--albert-base-v1), [`bert-base-cased`](https://ai.azure.com/catalog/models/google-bert--bert-base-cased), [`bert-base-chinese`](https://ai.azure.com/catalog/models/google-bert--bert-base-chinese), [`bert-base-german-cased`](https://ai.azure.com/catalog/models/dbmdz--bert-base-german-cased), [`bert-base-multilingual-cased`](https://ai.azure.com/catalog/models/google-bert--bert-base-multilingual-cased), [`bert-base-uncased`](https://ai.azure.com/catalog/models/google-bert--bert-base-uncased), [`bert-large-uncased`](https://ai.azure.com/catalog/models/google-bert--bert-large-uncased), [`distilbert-base-uncased`](https://ai.azure.com/catalog/models/distilbert--distilbert-base-uncased), [`ModernBERT-base`](https://ai.azure.com/catalog/models/answerdotai--modernbert-base), [`norbert2`](https://ai.azure.com/catalog/models/ltg--norbert2) |
| Text to image `text-to-image` | 6 | none: the `hf-serve` container | [`Chroma1-HD`](https://ai.azure.com/catalog/models/lodestones--chroma1-hd), [`openjourney`](https://ai.azure.com/catalog/models/prompthero--openjourney), [`Ovis-Image-7B`](https://ai.azure.com/catalog/models/aidc-ai--ovis-image-7b), [`Qwen-Image-2512`](https://ai.azure.com/catalog/models/qwen--qwen-image-2512), [`Z-Image`](https://ai.azure.com/catalog/models/tongyi-mai--z-image), [`Z-Image-Turbo`](https://ai.azure.com/catalog/models/tongyi-mai--z-image-turbo) |
| Text classification `text-classification` | 4 | 1 of 4; not `Laya`, `Laya Multilingual`, `Laya Typed-Decisions`: a runtime of their own | [`Laya`](https://ai.azure.com/catalog/models/convaiinnovations--laya), [`Laya Multilingual`](https://ai.azure.com/catalog/models/convaiinnovations--laya-multilingual), [`Laya Typed-Decisions`](https://ai.azure.com/catalog/models/convaiinnovations--laya-typed-decisions), [`Nemotron-3.5-Rerank-8B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-rerank-8b-bf16) |
| Speech recognition `automatic-speech-recognition` | 3 | 1 of 3; not `whisper-large`, `whisper-large-v3-turbo`: the `hf-serve` container | [`NVIDIA-Nemotron-3.5-Transcribe-30B-A4B`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-transcribe-30b-a4b), [`whisper-large`](https://ai.azure.com/catalog/models/openai--whisper-large), [`whisper-large-v3-turbo`](https://ai.azure.com/catalog/models/openai--whisper-large-v3-turbo) |
| Chat, text to image and video generation `chat-completion, text-to-image, video-generation` | 3 | all 3 | [`Cosmos3-Edge`](https://ai.azure.com/catalog/models/nvidia--cosmos3-edge), [`Cosmos3-Nano`](https://ai.azure.com/catalog/models/nvidia--cosmos3-nano), [`Cosmos3-Super`](https://ai.azure.com/catalog/models/nvidia--cosmos3-super) |
| Content safety `content-safety` | 1 | yes | [`browsesafe`](https://ai.azure.com/catalog/models/perplexity-ai--browsesafe) |
| Document analysis `document-analysis` | 1 | yes | [`Nemotron-3.5-Parse`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-parse) |
| Image segmentation `image-segmentation` | 1 | no: the `hf-serve` container | [`sam2.1-hiera-large`](https://ai.azure.com/catalog/models/facebook--sam2.1-hiera-large) |
| Object detection `object-detection` | 1 | no: the `hf-serve` container | [`grounding-dino-base`](https://ai.azure.com/catalog/models/idea-research--grounding-dino-base) |
| Protein design `protein-design` | 1 | no: a runtime of its own | [`RFD4-Proteina`](https://ai.azure.com/catalog/models/nvidia--rfd4-proteina-diffusers) |

</details>

### Training price and regions

The table covers Qwen3.8-27B (preview) only; the formulas, and the prices of the other three models that Managed compute serves after training, are under [How the cost is calculated](#how-the-cost-is-calculated). Methods, training types and regions come from that Microsoft Learn article, checked again on 24 November 2026 with no change; list prices come from the Azure Retail Prices API, read on 24 November 2026, in USD.

| Aspect, for Qwen3.8-27B (preview) | Managed Training | Programmed Training (preview) |
|---|---|---|
| Training methods | SFT and RFT. This repository uses SFT | no predefined method, you write the loop; the [samples repository](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training) has recipes for SFT, reinforcement learning, preference learning, distillation and custom losses. This repository uses SFT |
| Access | no request needed | your subscription needs an [access approval](https://aka.ms/foundry-interactive-training-signup) before a session can start |
| Training type | Global or Developer; no Standard and no Data zone. Global uses Microsoft's global capacity and does not guarantee data residency; Developer uses spare capacity, costs less, and a job can be preempted and resumed. This repository uses Global | Global only for now: the samples repository's [training.md](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/training.md#training-type) lists `GlobalStandard` as available and `DatazoneStandard` and `DeveloperTier` as unavailable |
| Regions for the Foundry project | 10: Australia East, East US, East US 2, Korea Central, North Central US, Sweden Central, Switzerland North, UAE North, UK South, West US 3 | 11: the 10 on the left and Canada East |
| How it is billed | SFT per training token times the number of epochs; RFT per hour of training, with the grader model's tokens on top | four token categories, each at its own price: training, sampling, prefill and cached prefill |
| List price | SFT: 3.00 per million training tokens on Global, 1.50 on Developer. RFT: 80 per training hour on Global | Global, per million tokens: training 4.10, sampling 5.60, prefill 1.86, cached prefill 0.37 |
| Training cost of this repository's sample data (449 rows, 2 epochs) | 213,000 training tokens billed, 0.64, from the bill | 219,652 training tokens counted by the loop, about 0.90 at list price; the bill of the second test was not read |
| Deployment and inference | Managed compute only, no Serverless; regions, Data Zone, prices and discounts under [Serving on Managed compute](#serving-on-managed-compute) | the same |

Apart from training and the target deployment, the test resource group's bill showed no other charge: the account, the project and the uploaded files have no hourly price. The rest of the article, with all 18 models, the 27 regions and the serverless deployment types, is summarized in [`docs/FOUNDRY_TRAINING.md`](docs/FOUNDRY_TRAINING.md).

### Serving on Managed compute

Adapters from either approach are served on Managed compute. Managed compute became generally available in November 2026; deploying LoRA adapters on it is still in preview. The table follows the Microsoft Learn [Managed compute overview](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview), the [general availability post](https://devblogs.microsoft.com/foundry/managed-compute-ga/), the [pricing page](https://azure.microsoft.com/en-us/pricing/details/ai-foundry-models/aoai/) and the Azure Retail Prices API, all read on 24 November 2026; prices are in USD.

| Aspect | Managed compute |
|---|---|
| Status | generally available. Deploying LoRA adapters on it is in preview, without a service-level agreement |
| Deployment scope | Global (SKU `GlobalManagedCompute`), with the broadest GPU capacity, or Data Zone (SKU `DataZoneManagedCompute`), which keeps traffic within a US or EU data-residency boundary; the region of the Foundry account decides which of the two. Code, SDKs and the deployment workflow are the same for both scopes; only the SKU name differs |
| Regions | the Managed compute pages on Learn list no regions. In the public price list the Global prices of the 4 GPU types appear in 39 Azure regions, the same in each, and the 11 training regions of the table above are among them. Deploying a LoRA adapter also needs a LoRA-enabled deployment template of the base model in that region |
| GPUs and Global list price per GPU-hour | A100 80 GB 3.95, H100 80 GB 7.91, H200 141 GB 9.10, MI300X 192 GB 7.91 |
| Data Zone price | on 24 November 2026 the pricing page listed Global only, and the price list had no per-GPU Data Zone price. Read again on 3 December 2026, the price list has Data Zone prices per GPU-hour, effective 1 December 2026: in 9 regions in the United States A100 80 GB 4.345, H100 80 GB 8.701, H200 141 GB 10.01, MI300X 192 GB 8.701; in 20 other regions 4.74, 9.492, 10.92 and 9.492 |
| How it is billed | GPUs per instance × instances × hours running × price per GPU-hour; the deployment template sets 1, 2, 4 or 8 GPUs per instance. The charge runs while the deployment exists, with or without requests; adapter deployments are not priced separately, and requests are not priced per token |
| Speculative decoding | set by the deployment template and fixed when the deployment is created; the create request has no field for it. For Qwen3.8-27B the A100 and H200 templates set MTP; the H100, MI300X and LoRA templates do not (model catalog, read 4 December 2026). Measured in [result 5](#result-5-speculative-decoding-mtp-comes-with-the-deployment-template) |
| Other speed settings | three layers. Server defaults: batching always, prefix caching and chunked prefill on unless a template says otherwise. The deployment template: tensor parallel, speculative decoding, the batch limits and KV-cache quantization. Your client code: the model, for example an FP8 version with its own template, the template and the number of instances when it deploys, and `prompt_cache_key` in a request, a routing hint for deployments with several instances. A request cannot change a template setting; to change one, deploy another template. Measured in [result 6](#result-6-speed-comes-from-the-template-you-pick-and-the-traffic-you-send) |
| Quota | counted per subscription, GPU type and deployment scope (Global, or Data Zone US or EU), in GPUs; separate from virtual machine quota, which cannot be used for it |
| Azure Reservations and Azure savings plans | none at present. Every Managed compute price in the price list is a pay-as-you-go hourly price; there is no reservation and no savings plan price. The billing overview on Learn names Azure Reservations for Provisioned throughput only |
| Discounts of an enterprise agreement, such as the Azure Consumption Discount (ACD) | public documentation does not say whether they apply; confirm with your Microsoft account team |
| This repository | Global, East US 2, one instance with 2 × H100 80 GB, 15.82 per hour at list price; Data Zone was not tested |

Keeping data inside one data zone depends on the whole path. Training: Qwen3.8-27B has the Global and Developer training types only, and Learn states that neither provides data residency; the Programmed Training samples repository offers `GlobalStandard` only. Serving: Managed compute supports Data Zone, but Learn does not say whether a Data Zone target deployment can host LoRA adapters, and this repository did not test it. So, by the public information today, this path cannot stay inside one data zone from end to end.

Choose the region by training first: an adapter deployment refers to the adapter by its model ID in the project, and this repository always deployed the adapters in the account that trained them; deployment across accounts was not tested.

### Which adapters can be deployed

| Where the adapter comes from | Can it be deployed on Managed compute | Source |
|---|---|---|
| a LoRA adapter trained by a Managed Training job in the same project | yes; adapter A of this repository, rank 32 | this repository's test, [result 3](#result-3-the-adapters-deploy-on-the-same-gpus) |
| a LoRA checkpoint saved by a Programmed Training session in the same project | yes; adapter B of this repository, rank 32 | this repository's test, [result 3](#result-3-the-adapters-deploy-on-the-same-gpus) |
| a LoRA adapter trained outside Foundry, for example on your own GPUs | yes, merged into its base model: Bring your own weights (preview) takes full weights only, so the merged checkpoint is registered and deployed as a model of its own, on its own GPUs, not as an adapter deployment on a shared target. An unmerged adapter is not supported in this preview: on 18 December 2026 one registered as a `LoRA` version and sent to a running LoRA target deployment of the same base model version was refused with HTTP 400 `Base model not found.` | Microsoft Learn, [Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute) (updated 16 December 2026): "Merge it into the base model weights, and then bring the merged checkpoint as a full-weight model"; the [Adapter deployment overview](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview) still says "You can't yet import your own adapters". This repository's test: [result 7](#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging) |
| full model weights, not an adapter | yes, with Bring your own weights (preview): weights that keep the base model's architecture, configuration and tokenizer, in SafeTensors, on one of the 128 base models counted under [Supported models](#supported-models) | Microsoft Learn, [Deploy your own model weights on managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-custom-weights-managed-compute) |

An adapter that can be deployed must also match the base model and version it was trained on, run on a target deployment with a LoRA-enabled template, and fit the template's limits on adapter count, LoRA rank and memory; one target deployment takes up to 8 adapter deployments ([Deploy fine-tuned LoRA adapters to managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute)). The two routes differ in what they share: up to 8 adapter deployments share one target deployment and its GPUs, while each model brought as full weights is a deployment of its own, billed for its own GPUs.

An adapter that Foundry trained can be deployed but not downloaded: Foundry refused read credentials for all 8 adapters that its training had registered in the project of the second test ([result 8](#result-8-an-adapter-trained-in-foundry-cannot-be-downloaded)). Train an adapter that must also run outside Foundry outside it, as in the third row.

## Steps

These steps reproduce the test above in your own subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and sign in | `git clone`, `az login` | 2 minutes |
| 2 | your machine | create the Foundry resources and upload the sample data; no GPU | `python infra/up.py --resource-group <name> --location eastus2` | 5 minutes |
| 3 | Foundry portal, or your machine | train the adapter: A, Managed Training in the portal, or B, Programmed Training from a script | A: Training, then Train. B: `<cookbook python> training/programmed_training_sft.py --resource-group <name>` | A: 5 to 10 minutes. B: 9 minutes, after a one-time install |
| 4 | your machine | deploy the target and the adapter; the GPU charge starts | `python infra/up.py --resource-group <name> --deploy`; after 3B, add `--adapter-model <model name>=gsm8k-pt` | 25 to 35 minutes |
| 5 | your machine | check it | `python infra/verify.py --resource-group <name>` | 1 minute, or 5 minutes with `--full` |
| 6 | your machine | call it | `python examples/chat.py <chat URL> <deployment> "<question>"` | seconds |
| Optional | your machine | compare the model's deployment templates, with and without speculative decoding; a second GPU charge while it runs | `python infra/compare_templates.py templates`, then `python infra/compare_templates.py run --resource-group <name>` | 1 minute to list; about 26 minutes to measure |
| Optional | your machine | measure the speed levers of result 6; a GPU charge of up to 54.98 USD per hour while a run lasts | `python levers/run1/bench.py run runs/levers-1`, then `python levers/run2/bench2.py run runs/levers-2/run` | about 41 and 102 minutes |
| Optional | a GPU virtual machine of yours, then your machine | train an adapter on your own GPU, merge it and deploy it as full weights (result 7); the virtual machine and two H100 on Managed compute, your model and the catalog model as the control, are billed while they run | `bash byow/vm_setup.sh`, `bash byow/run_train_merge.sh`, then `python byow/register.py` and `python byow/deploy_compare.py run` | about 10 minutes on the virtual machine; the deployment about 26 minutes |
| Optional | your machine | check whether the adapters that Foundry trained in your project can be downloaded (result 8); read-only | `python download/check_download.py --resource-group <name>` | under a minute |
| 7 | your machine | remove it; the GPU charge stops | `python infra/down.py --resource-group <name>` | 5 minutes |

In every command, replace `<name>` with the name of your resource group. `<cookbook python>` is the Python of the environment that option B of step 3 installs.

Prerequisites:

- **Roles.** Step 2 creates resources and a role assignment, which needs Owner, or Contributor together with Role Based Access Control Administrator, on the subscription or the resource group. It gives you Foundry User on the account, which the scripts need for files, jobs and model calls. Tested as Owner of the subscription.
- **Quota.** 2 GPUs of Global managed compute quota for `H100_80GB` in the subscription. Step 2 prints how many are used and how many you have. To get more, see [Request more quota](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed#request-more-quota).
- **Region.** A region where [Global Managed Training lists Qwen3.8-27B](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview): Australia East, East US, East US 2, Korea Central, North Central US, Sweden Central, Switzerland North, UAE North, UK South or West US 3. The deployment was tested in East US 2 only.
- **Tools.** Python and the Azure CLI. Apart from option B of step 3, no Python package is installed. Tested with Python 3.13.15, Azure CLI 2.93.0 and Bicep CLI 0.49.2 (the Azure CLI installs Bicep on first use) on Windows 11. Linux and macOS were not tested.
- **Only for option B of step 3 (Programmed Training).** An [access approval](https://aka.ms/foundry-interactive-training-signup) for your subscription: request it through the preview sign-up form and wait for it before you start a session. A second Python environment that holds the [Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training); the cookbook asks for Python 3.11 or newer, Git, and access to PyPI and Hugging Face. Tested with Python 3.13.15, as Owner of the subscription with the Foundry User and Azure AI Developer roles on the account. Whether Foundry User alone is enough to start a session was not tested.
- **Only for the optional template comparison.** Global managed compute quota for 1 `A100_80GB`, 1 `H100_80GB` and 1 `H200_141GB`, on top of the 2 `H100_80GB` of a target deployment that exists at the same time. The three deployments cost 20.96 USD per hour together at list price while they exist, about 26 minutes in the two runs behind result 5.
- **Only for the optional lever runs.** Global managed compute quota for the deployments each run creates at once: 5 `H100_80GB`, 1 `A100_80GB` and 1 `H200_141GB` for run 1 (52.60 USD per hour together at list price); 3 `H100_80GB`, 3 `H200_141GB` and 1 `A100_80GB` for run 2 (54.98 USD per hour); 2 `H100_80GB` and 4 `A100_80GB` for its fallback batch (31.62 USD per hour). Run 1 also needs two adapters of Qwen3.8-27B in the project; see [the step](#optional-measure-the-speed-levers).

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

When the role assignment is new, the line `waiting for the Foundry User role to take effect` can appear before 2/7 and repeat for a few minutes, until the project accepts your token. Nothing created in this step has an hourly price.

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

### 3. Train the adapter

Choose one option, or do both: one target deployment serves up to 8 adapters.

| What differs | A. Managed Training, in the portal | B. Programmed Training (preview), from a script |
|---|---|---|
| Where the training runs | a job that Foundry runs from start to end on GPUs that Microsoft allocates | a loop on your machine; Foundry executes each step the loop sends, on GPUs that Microsoft operates |
| What you set | the data and the settings that the wizard offers | every step: the script sets batch size 16, 2 epochs, the learning rate and when to validate |
| What it needs beyond step 2 | nothing | the access approval and the cookbook's Python environment, see Prerequisites |
| What to expect for the sample data, as measured under [result 2](#result-2-both-training-approaches-produce-an-adapter-and-the-loss-falls) | 6 optimizer steps; 213,000 training tokens, 0.64 USD at list price; 5.3 minutes | 56 optimizer steps; 219,652 training tokens, about 0.90 USD at list price; 9 minutes |
| How step 4 finds the adapter | through its training job | through the session's entry in the list of training jobs, or by the model name that you pass with `--adapter-model`, which also names the deployment |

#### A. Managed Training, in the portal

1. Open [https://ai.azure.com](https://ai.azure.com), switch on **New Foundry** in the header and select the project `lora-demo`.
2. In the left menu select **Training**, then **Train**. The wizard **Train a model** opens.
3. **Basic details:** make sure **Supervised**, **qwen3.8-27b** and **Global** are selected. Select **Next**.
4. **Datasets:** set **Training data source** to `gsm8k-train.jsonl` and **Validation data source (optional)** to `gsm8k-validation.jsonl`. Select **Next**.
5. **Optional settings:** type `gsm8k` into **Display name**. The numbers on this page were trained with seed `42`; enter it in **Seed** to use the same seed. Leave **Batch size**, **Number of epochs** and **Learning rate multiplier** on Default. Select **Submit**.
6. Wait until the job has finished. On the **Models** page, the **Models** tab then lists the adapter.

The first recording under [Managed Training and Programmed Training](#managed-training-and-programmed-training) goes through items 2 to 5 and on to the finished job; its data files and display name are others. The wizard shows an estimated training cost of 0.33 USD; the sample job was billed 213,000 training tokens, 0.64 USD at list price, in both of our runs.

The display name becomes the end of the adapter deployment's name: `gsm8k` gives `qwen38-lora-gsm8k`. To check from your machine, run the command of step 2 again. Step 4 of its output changes to:

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k <- model_<id>-final/versions/1
```

Why the portal: in our tests a job submitted through the API finished as succeeded but did not register its adapter when the project had never run a job submitted in the portal (3 of 3 jobs, in two regions), so there was nothing to deploy. Jobs submitted in the portal registered their adapter (2 of 2), and so did API jobs submitted later in the same project (3 of 3). The cause is not known. `up.py --train-api` submits the job through the API for that later case; when a job succeeds without a registered adapter, `up.py` says so and starts no GPU.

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

These commands and the next ones are written for PowerShell on Windows; on Linux or macOS the environment's Python is `.venv/bin/python` instead of `.venv\Scripts\python.exe`. Go back to this repository's folder and put the path of that environment's Python into `$py`. Then run the local preparation. It downloads the model's tokenizer from Hugging Face, renders every row and prints the plan. It does not sign in to Azure and starts no session:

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

For the sample data the plan is always this one. Now train. The command repeats steps 1/5 and 2/5 first, which takes about 2 minutes, and then opens one session, which is billed per training token until the script closes it:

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

What success looks like: `56 of 56 optimizer steps`, a validation loss that falls (from 0.91 to 0.41 in both of our sessions), and the saved model's name in the last two lines. The session saves a checkpoint after each epoch; the project lists both as LoRA models, as at the end of the second recording under [Managed Training and Programmed Training](#managed-training-and-programmed-training), and step 5/5 names the final one. Copy the `Deploy` line: it is the command of step 4.

The loop is yours to change. Its settings are the `SETTINGS` constants at the top of the script, and `--prepare` shows the plan and the list price of a new setting before you pay for a session. A session is not resumed: running the command again starts a new session, which is billed again.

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

Steps 1/7 to 3/7 repeat first and change nothing. The command starts no GPU when no adapter is registered, when fewer than 2 GPUs of quota are free, or when `down.py` removed this resource group's target deployment less than 60 minutes earlier. That waiting period is a precaution, not a measured threshold: in our tests two target deployments created 23 and 33 seconds after a deletion reached `Succeeded` and then returned HTTP 404 to model calls, and one created 8 hours after a deletion worked. `--ignore-recent-teardown` skips the wait. While the target is new, step 7/7 can print `first call to qwen38-lora: HTTP 404; retrying in 30 s` for several minutes before the first answer: it came 8 seconds after `Succeeded` in the first test and after 553 seconds in the second; in the end-to-end run the first call, 68 seconds after `Succeeded`, was answered at once.

After option B, add the model's name. The training script printed the complete command in its `Deploy` line:

```powershell
python infra/up.py --resource-group <name> --deploy --adapter-model model_<id>-final=gsm8k-pt
```

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1
```

The other lines are the ones shown above, with `qwen38-lora-gsm8k-pt` as the adapter deployment's name; `gsm8k-pt` is a label of your choice. In the end-to-end run the session was also listed among the project's training jobs, with its final checkpoint as the adapter; without `--adapter-model`, step 4 selects it as well, as `qwen38-lora-<the last 8 characters of the session ID>`. If you trained with both options, this one command deploys both adapters on the same target deployment, and steps 4/7 and 6/7 list both:

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1; qwen38-lora-gsm8k <- model_<id>-final/versions/1
<time> [PASS] 6/7 Adapter deployments: 2 on qwen38-lora: qwen38-lora-gsm8k-pt, qwen38-lora-gsm8k
```

Every adapter that a Managed Training job registered and every model named with `--adapter-model` is deployed when it was trained on the same base-model version, up to 8 on the target deployment. The charge runs until step 7.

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

`--full` repeats the comparison of [result 4](#result-4-the-adapter-changes-how-the-model-answers-not-how-often-it-is-right) on your deployment: the 50 validation rows through the base model and through the adapter, then the streaming speed test. With more than one adapter it compares the one whose training job used the uploaded sample file, the Managed Training adapter; `--adapter qwen38-lora-gsm8k-pt` compares the Programmed Training adapter instead.

```text
<time> [PASS] Held-out rows through qwen38-lora: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] Held-out rows through qwen38-lora-gsm8k: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] The adapter changes the answers: <n> of 50 outputs identical to the base model's; rows saved to verify-rows-<time>.jsonl
<time> [PASS] Streaming speed of qwen38-lora: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
<time> [PASS] Streaming speed of qwen38-lora-gsm8k: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
```

The exit code is 0 when every check passes and 1 otherwise. The report lists each check; with `--full`, every answer is saved next to it so that you can read the rows yourself. "Correct by last number" is the automatic score described under Results and understates long answers. What each check proves and what was not tested: [`docs/TESTING.md`](docs/TESTING.md).

### 6. Call it from your code

```powershell
python examples/chat.py https://ftlora-<hash>.services.ai.azure.com/openai/v1/chat/completions qwen38-lora-gsm8k "A shop sells 12 pens for 3 dollars. How much do 48 pens cost?"
```

The script prints the answer, then the served model and the number of completion tokens. In the end-to-end run the adapter `qwen38-lora-gsm8k` answered with a worked solution that ends in 12 dollars, the right answer, in 247 completion tokens. The request it sends is all an application needs:

```http
POST https://<account>.services.ai.azure.com/openai/v1/chat/completions
Authorization: Bearer <Microsoft Entra token for https://ai.azure.com>
Content-Type: application/json

{"model": "qwen38-lora-gsm8k", "messages": [{"role": "user", "content": "..."}], "max_tokens": 800, "temperature": 0, "reasoning_effort": "none"}
```

- `model` is a deployment name: `qwen38-lora` for the base model, `qwen38-lora-<display name>` for an adapter. No `api-version` and no key.
- `"reasoning_effort": "none"` asks for the answer directly. Without it the model reasons first and the reasoning counts against `max_tokens`: in the speed test, one answer spent its whole 600-token limit on reasoning.
- An application signs in with its own identity. Give that identity Foundry User on the account by running step 2 again with `--principal-id <object ID> --principal-type ServicePrincipal`.
- To serve an adapter trained on your own data, repeat step 3 with your files and another display name, then run step 4 again. The file format is described in [Customize a model with fine-tuning](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning).

### Optional: compare the model's deployment templates

This step is not needed to train or to serve an adapter. It repeats [result 5](#result-5-speculative-decoding-mtp-comes-with-the-deployment-template) in your subscription and needs only the account of step 2, so do it before `down.py --all`. First list the templates; this reads the model catalog and costs nothing:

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

The three result lines are the comparison: compare them with the table under [result 5](#result-5-speculative-decoding-mtp-comes-with-the-deployment-template). `results.json` holds the same figures and `requests.jsonl`, next to it, one line per request. The exit code is 0 only when every deployment was measured and none is left. `--template <name>`, once per template, compares other templates of the model.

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

### Optional: measure the speed levers

This step is not needed to train or to serve an adapter. It repeats [result 6](#result-6-speed-comes-from-the-template-you-pick-and-the-traffic-you-send) with the scripts in `levers/`. They are the scripts of the two runs of 4 December 2026 with a few replacements, listed under [Speed-lever scripts](docs/TESTING.md#speed-lever-scripts); they were written for those runs, so they log their progress in their own words rather than in the `[PASS]` lines of the other scripts. Every deployment they create is billed per GPU-hour until it is deleted. Each run deletes its deployments when it ends, and a watchdog started next to it deletes whatever is left after a deadline.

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

`python levers/run1/analyze.py runs/levers-1` then writes `analysis.txt` and `analysis.json` into `runs/levers-1`; compare them with [`levers/run1/results/`](levers/run1/results/).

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

`analyze3.py` reads the three folders of run 2 and the folder of run 1 and writes the tables of run 2; compare them with [`levers/run2/results/`](levers/run2/results/).

If a run is interrupted, or its log does not end with `run finished` and nothing left, delete what it left:

```powershell
python levers/run1/bench.py stop runs/levers-1
python levers/run2/bench2.py stop runs/levers-2/run
python levers/run2/bench2_fallback.py stop runs/levers-2/run_fallback
```

`stop` deletes only the deployments and adapters whose names start with `inf-`, `abc-` and `abd-` respectively; `over90.py` deletes its `abc-x-a100` itself when it ends, and `bench2.py stop` deletes it too. A deployment that is still `Creating` cannot be deleted yet (HTTP 409): run the same `stop` again once it has left `Creating`.

### Optional: deploy an adapter you trained yourself (Bring your own weights)

This repeats [result 7](#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging): a LoRA adapter trained on a GPU of your own, merged into Qwen3.8-27B and served on Managed compute. It needs a Linux virtual machine with one GPU of at least 80 GB and a local NVMe disk; the run used `Standard_NC40ads_H100_v5` (one H100 NVL, peak use 68.8 GiB). `vm_setup.sh` formats that local disk and mounts it at `/nvme`, so use a VM whose local disk holds nothing you need. The VM is billed per hour from start to deallocation: 9.07 USD per hour at the list price of Spain Central, where the run took place. Steps 1 to 5 ran again as written on 19 December 2026, with the published scripts; [TESTING.md](docs/TESTING.md#run-again-with-the-published-scripts-on-19-december-2026) compares that run with result 7.

1. On the VM, in a copy of this repository:

   ```bash
   bash byow/vm_setup.sh            # local NVMe at /nvme, Python environment, the pinned GSM8K files, Qwen/Qwen3.8-27B
   mkdir -p /nvme/run/scripts && cp byow/*.py /nvme/run/scripts/
   bash byow/run_train_merge.sh     # trains the adapter, merges it into the base model and checks the merged files
   ```

   Expected: `/nvme/run/pipeline.log` ends with `TRAIN_RC=0`, `MERGE_RC=0` and `PIPELINE_END`, and `/nvme/run/merge_check.json` has `"failures": []`. The merged model is in `/nvme/merged`: 18 SafeTensors shards and the 7 configuration and tokenizer files that Learn lists, 55.6 GB.

2. Register `/nvme/merged` as a full-weight model of your Foundry project, on base model version 7, with the commands of the run: the signed-in machine asks Foundry for an upload location, the VM copies the files there with AzCopy, and the signed-in machine registers the version, so the VM needs no Azure sign-in. On the signed-in machine, in this repository and signed in with `az login` as in [step 1, Get the code and sign in](#1-get-the-code-and-sign-in); every script in `byow/` reads these variables:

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

   Expected: `REGISTERED` and the record of the new model version; its `artifactProfile.baseModelValidation.status` is `validated` or `validated_with_warnings` (the run's record is in [RESULTS.md](docs/RESULTS.md#an-adapter-trained-outside-foundry-bring-your-own-weights)). In the portal, under Build, Models, Models tab, select the model: Artifact validation shows the same status, as in the screenshot of [result 7](#result-7-an-adapter-trained-on-our-own-gpu-deploys-after-merging). `register.py` sends the request body of `azd ai models create`. Learn's single command for the same three calls, `azd ai models create --name <model name> --version 1 --base-model "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7" --weight-type FullWeight --source /nvme/merged`, runs where the files are and needs an Azure sign-in there; the run did not use it. Do not register through `project.beta.models.create(..., base_model=...)` of `azure-ai-projects` 2.12.1: the version it registered had no base model, and its deployment was refused with HTTP 400 `Custom model '<name>' does not have base model information`.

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

4. Call it with `python examples/chat.py <chat URL> byow-merged "<question>"`, as in [step 6, Call it from your code](#6-call-it-from-your-code).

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

### Optional: check whether a trained adapter can be downloaded

This repeats [result 8](#result-8-an-adapter-trained-in-foundry-cannot-be-downloaded) in your project, after step 3. For each model that Foundry training registered there, it asks for read credentials to the model's storage with the three forms of its address and records the answers. It only reads: it creates and changes nothing and starts no compute, and a credential that Foundry returns is neither printed nor saved, only its permissions and expiry.

```powershell
python download/check_download.py --resource-group <name>
```

`--project-endpoint <URL>` checks another project instead, and `--model <model name>` only the models you name. The output of the run of result 8, which named the project of the second test with `--project-endpoint`, with the account values replaced as in the run's record, [`download/results/download_check.json`](download/results/download_check.json):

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

The account, the project, the files and the trained adapters stay and have no hourly price, so step 4 can serve the same adapters again later. To remove everything:

```powershell
python infra/down.py --resource-group <name> --all
```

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

`--all` also deletes the project and the account, purges the soft-deleted account, and deletes the resource group when `up.py` created it and nothing else is in it. The exit code is 0 only when nothing is left.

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
| `Global managed compute quota for <GPU> has <n> free GPUs; the comparison needs <n>` | the optional template comparison needs one GPU of each type: request quota for that type, or name templates you have quota for with `--template` |
| `Deployment template <name> is not a template of` | run `python infra/compare_templates.py templates` and pass a name from its list to `--template` |
| `was not found in the catalog registry` | check the name given to `--model`: the registry uses names such as `qwen--qwen3.8-27b` |
| `A deployment named <name> already exists on account` | an earlier template comparison left it, and it may be billed: run `python infra/compare_templates.py stop --resource-group <name>`, then start the comparison again |
| `not Succeeded in time` | that deployment was deleted without a measurement; run the comparison again, with a larger `--max-minutes` if the hard stop was near |
| `A comparison deployment may still exist and be billed` | run `python infra/compare_templates.py stop --resource-group <name>` and check that it ends with `RESULT: PASS` |
| `set LEVERS_SUBSCRIPTION, LEVERS_RESOURCE_GROUP and LEVERS_ACCOUNT to your Foundry account` | the optional lever runs: set the three variables to the account of step 2 |
| `two adapters with one base model not found` | lever run 1 needs a second adapter; see [the step](#optional-measure-the-speed-levers) |
| `plan.json is not PASS: run preflight first` | run `preflight` of that lever script and resolve what it lists |
| `--model <model name>: the project has no model with this name` | copy a name from the list at the end of the message |
| `The project has no model registered by Foundry training` | train an adapter first (step 3), or name a project that has one with `--project-endpoint` |
