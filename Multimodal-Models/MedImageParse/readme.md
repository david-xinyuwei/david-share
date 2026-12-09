# MedImageParse on Azure AI Foundry: 2D/3D Medical Image Segmentation Web App and BiomedParse v2 Fine-Tuning

[![Models](https://img.shields.io/badge/models-MedImageParse%202D%2F3D%20%C2%B7%20BiomedParse%20v2%20(371M)-0078D4)](#purpose)
[![Platform](https://img.shields.io/badge/platform-Azure%20AI%20Foundry%20%C2%B7%20App%20Service%20B1-0078D4)](#result-2-azure-deployment-via-bicep-and-azd)
[![Fine-Tuning](https://img.shields.io/badge/fine--tuning-Azure%20NV36ads%20A10%20v5%20%C2%B7%2024%20GB-0078D4)](#result-3-2d-ct-organ-fine-tuning-raises-dice-from-425-to-910)
[![Verified](https://img.shields.io/badge/verified-Dec%202024%20--%20Oct%202025-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-24%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Clinical imaging teams testing Microsoft's MedImageParse models need two pieces that do not ship together: a multi-user web interface for calling deployed Azure AI Foundry 2D and 3D segmentation endpoints with natural-language prompts, and a fine-tuning workflow when the pretrained BiomedParse v2 checkpoint misses domain-specific organs. This folder combines both parts (until 7 December 2026 [`BiomedParse-Fine-Tuning/`](BiomedParse-Fine-Tuning/) was a separate project; it keeps its original README, scripts, and images, and is cited in [Chapter 7, Vision-Language Models](../../Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/README.md#book-listings-and-project-snapshots), of the companion book *Edge AI Small Model Training, Optimization and Deployment* / 《边缘侧AI小模型训练、优化与部署》). Together, the codebase and recorded experiments answer four questions:

1. How does the Streamlit application call MedImageParse 2D and 3D endpoints on Azure AI Foundry with per-user login and isolated endpoint configuration?
2. What Azure infrastructure and prerequisites are needed to deploy the MedImageParse models and this web application?
3. When pretrained BiomedParse v2 underperforms on 2D CT organ slices, how much does full fine-tuning raise segmentation Dice?
4. When segmenting small 3D organs (adrenal glands) in CT volumes, how much does 3D fine-tuning improve Dice?

The evidence is under [Results](#results) and reproducible commands are under [Steps](#steps). Full guides live in [`docs/GUIDE.md`](docs/GUIDE.md) (moved from the original root README), [`docs/model-deployment-guide.md`](docs/model-deployment-guide.md) (Azure AI Foundry 2D/3D endpoints), [`docs/deployment-guide.md`](docs/deployment-guide.md) (`azd` and App Service operations), [`docs/TESTING.md`](docs/TESTING.md) (offline test scope), and [`BiomedParse-Fine-Tuning/README.md`](BiomedParse-Fine-Tuning/README.md) (full 2D/3D training logs and explanation).

Four things to know before you start:

- **Dates and scope.** The BiomedParse v2 fine-tuning runs were verified in December 2024 on an Azure `Standard_NV36ads_A10_v5` VM (NVIDIA A10 24 GB). The Azure AI Foundry model and application deployment guides are dated October 2025 (version 1.0.0); the earliest Git commit in `david-share` is 15 June 2026, and `BiomedParse-Fine-Tuning/` was merged here on 7 December 2026 with all book-referenced paths preserved (`readme.md`, `README-CN.md`, `BiomedParse-Fine-Tuning/`).
- **Paid subscription and Hub project required.** Deploying MedImageParse 2D and 3D models requires a paid Azure subscription (free and trial subscriptions fail) and a Hub-based Azure AI Foundry project (standalone projects are not supported), with the `Azure AI Developer` role and public network access on the hub's Storage Account.
- **Unchanged caveats in the original code and legacy notes.** `user_auth.py` creates the default `admin` account with password `admin123` (the legacy README wrote `admin123!`), and `infra/modules/app-service.bicep` defines an `ADMIN_PASSWORD` app setting (`ChangeThisPassword123!`) that neither `user_auth.py` nor `app_clean.py` reads. Dependencies sit at root `requirements.txt` (there is no `src/` directory, though `.github/workflows/azure-deploy.yml` still points to `src/requirements.txt`). The legacy README mentioned "up to +81% Dice improvement", which does not appear in `BiomedParse-Fine-Tuning/README.md`; this page reports only the figures recorded in the chapter (`+48.5%` average and `+62.8%` peak single-slice in 2D; `+16.3%` average in 3D).
- **Ongoing billing and production security.** Deployed real-time ML endpoints (recommended `Standard_DS3_v2`, estimated `$0.27`/hour or `~$197`/month per endpoint in Sweden Central) and the `B1` App Service Plan (estimated `~$13`/month) bill continuously until deleted. Current `infra/main.bicep` does not provision Microsoft Entra ID or Key Vault; add IP restrictions or external authentication before exposing a production instance.

## Results

Four results, in the order of the work:

1. [Streamlit 2D/3D segmentation web app with per-user login](#result-1-streamlit-2d3d-segmentation-web-app-with-per-user-login): `app_clean.py` and `user_auth.py` run a bilingual UI on `5` pinned packages with `1024` x `1024` 2D input resizing, `16` biomedical categories, `300` s HTTP timeout, and `348`-byte NIfTI header checks.
2. [Azure deployment via Bicep and azd](#result-2-azure-deployment-via-bicep-and-azd): `infra/main.bicep` deploys a `B1` Linux App Service Plan (`~$13`/month estimate), Python `3.11` web app on port `8000` with TLS `1.2`, and Log Analytics with `30`-day retention in `5`-`7` minutes via `azd up`; pre-deployed MedImageParse endpoints use `Standard_DS3_v2` (`$0.27`/hour, `~$197`/month estimate).
3. [2D CT organ fine-tuning raises Dice from 42.5% to 91.0%](#result-3-2d-ct-organ-fine-tuning-raises-dice-from-425-to-910): full fine-tuning of BiomedParse v2 (`371M` params) on `72` train and `18` test slices with `0`-`255` pixel inputs raises average Dice by `48.5` percentage points (peak `62.8` points on `slice025` left kidney, `34.9%` to `97.7%`).
4. [3D adrenal gland fine-tuning raises Dice from 73.9% to 90.2%](#result-4-3d-adrenal-gland-fine-tuning-raises-dice-from-739-to-902): `100` epochs on `30` CT slices (`512` x `512`) with frozen backbone and gradient-enabled forward raise average Dice by `16.3` percentage points (`70.8%` to `87.7%` left adrenal, `76.9%` to `92.6%` right adrenal).

Where they come from: results 1 and 2 are verified directly against [`app_clean.py`](app_clean.py), [`user_auth.py`](user_auth.py), [`requirements.txt`](requirements.txt), [`azure.yaml`](azure.yaml), [`infra/main.bicep`](infra/main.bicep), [`infra/modules/app-service.bicep`](infra/modules/app-service.bicep), [`infra/modules/monitor.bicep`](infra/modules/monitor.bicep), [`docs/model-deployment-guide.md`](docs/model-deployment-guide.md), [`docs/deployment-guide.md`](docs/deployment-guide.md), and [`docs/GUIDE.md`](docs/GUIDE.md) (updated October 2025). Results 3 and 4 come from the December 2024 Azure `Standard_NV36ads_A10_v5` (NVIDIA A10 24 GB) runs recorded in [`BiomedParse-Fine-Tuning/README.md`](BiomedParse-Fine-Tuning/README.md) with training and visualization scripts [`finetune_2d.py`](BiomedParse-Fine-Tuning/finetune_2d.py), [`finetune_3d.py`](BiomedParse-Fine-Tuning/finetune_3d.py), [`visualize_2d.py`](BiomedParse-Fine-Tuning/visualize_2d.py), and [`visualize_3d.py`](BiomedParse-Fine-Tuning/visualize_3d.py). Offline checks covering Python syntax, `UserManager` logic, AST contracts, infrastructure definitions, and Dice arithmetic are documented in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Streamlit 2D/3D segmentation web app with per-user login

`app_clean.py` (1,734 lines) and `user_auth.py` (159 lines) implement an in-app login screen and bilingual (`中文` / `English`) Streamlit workspace over 5 pinned packages (`streamlit==1.31.0`, `Pillow==10.2.0`, `matplotlib==3.8.3`, `numpy==1.26.4`, `nibabel==5.2.1`).

- **Per-user authentication and config isolation.** `user_auth.UserManager` stores SHA-256 password hashes and per-user endpoint settings in `~/.medimageparse_users.json`, initializes `admin` with `admin123`, enforces username length >= 3 and password length >= 6, blocks deleting `admin`, and falls back to the default `admin` record if the JSON file is corrupted.
- **2D pipeline (`MedImageParse (2D)`).** Accepts PNG, JPG, JPEG, BMP, and TIFF; aspect-ratio resizes onto a black `1024` x `1024` canvas (`LANCZOS`); compresses to JPEG at user-selected quality `50`-`100` (default `85`); sends Base64 payload `{"input_data": {"columns": ["image", "text"], "index": [0], "data": [[image_base64, text_prompt]]}}` with `Bearer` auth and `300` s timeout; supports `&`-separated multi-object prompts mapped by the model into 16 biomedical categories; decodes standard images or raw `uint8` masks (`1024` x `1024`, `512` x `512`, square, or 3-byte-header-stripped `1024` x `1024`); and exports PNG masks and raw JSON. Sample 2D input: [`test_images/heart.png`](test_images/heart.png) (`97,443` bytes).
- **3D pipeline (`MedImageParse 3D`).** Accepts `.nii`, `.nii.gz`, and `.gz`; flags empty files or files below `348` bytes; previews Axial, Coronal, and Sagittal views plus an interactive slice browser with `nibabel`; decodes Base64 NIfTI responses, transposes mismatched axes, displays up to `8` side-by-side comparison slices (or up to `16` mask-only slices on fallback), and exports `segmentation_3d_result.json`. Sample 3D input: [`test_images/chris_t1.nii.gz`](test_images/chris_t1.nii.gz) (Git LFS pointer; original file `4,183,263` bytes).

| Clinical domain | Supported image modality and prompt examples in `app_clean.py` |
|---|---|
| Ophthalmology | 2D fundus PNG/JPG: `retinal vessels`, `optic disc`, `macula`, `diabetic retinopathy lesions & microaneurysms & hemorrhages` |
| Pathology | 2D histology slides PNG/JPG: `neoplastic cells & inflammatory cells`, `tumor tissue & necrosis`, `histology structure` |
| Radiology | 2D X-ray/CT slices and 3D NIfTI volumes: `liver`, `liver & kidney & pancreas`, `pulmonary nodule`, `tumor core` |
| Neurology | 3D NIfTI brain MRI/CT volumes: `brain anatomies`, `brain tumor`, `brain hemorrhage` |

Limits: no live Azure AI Foundry inference run output is saved inside this folder; `app_clean.py` relies on users pasting valid REST endpoint URLs and Primary Keys in the sidebar (or setting `AI_FOUNDRY_MedImageParse2D_ENDPOINT`, `AI_FOUNDRY_MedImageParse2D_KEY`, `AI_FOUNDRY_MedImageParse3D_ENDPOINT`, `AI_FOUNDRY_MedImageParse3D_KEY`).

### Result 2: Azure deployment via Bicep and azd

[`azure.yaml`](azure.yaml) binds service `web` (`language: python`, `host: appservice`) to [`infra/main.bicep`](infra/main.bicep) at subscription scope. Deploying with `azd up` takes `5`-`7` minutes (`5`-`10` minutes in [`docs/deployment-guide.md`](docs/deployment-guide.md)) after the MedImageParse 2D and 3D models are deployed in Azure AI Foundry (`5`-`10` minutes each in [`docs/model-deployment-guide.md`](docs/model-deployment-guide.md)).

| Layer and resource | Configured value in repo | Source file |
|---|---|---|
| Model endpoints (`medimageparse-2d`, `medimageparse-3d`) | Hub-based Azure AI Foundry project; real-time endpoints on `Standard_DS2_v2` (`$0.14`/h, `~$102`/mo), recommended `Standard_DS3_v2` (`$0.27`/h, `~$197`/mo), or `Standard_DS4_v2` (`$0.54`/h, `~$394`/mo) in Sweden Central | [`docs/model-deployment-guide.md`](docs/model-deployment-guide.md) |
| App Service Plan (`asp-<env>`) | Linux `B1` Basic, 1 instance, `reserved: true`, estimated `~$13`/month (`S1` `~$70`, `P0v3` `~$100`, `P1v2` `~$146`) | [`infra/modules/app-service.bicep`](infra/modules/app-service.bicep), [`docs/GUIDE.md`](docs/GUIDE.md) |
| Web App (`app-<env>-<unique>`) | `PYTHON|3.11`, `httpsOnly: true`, `minTlsVersion: '1.2'`, `alwaysOn: true`, `ftpsState: 'Disabled'`, SystemAssigned Managed Identity, startup `python -m streamlit run app_clean.py --server.port=8000 --server.address=0.0.0.0`, health probe `/healthz`, HTTP log retention `7` days | [`infra/modules/app-service.bicep`](infra/modules/app-service.bicep) |
| Monitoring (`log-<env>`, `appi-<env>`) | Log Analytics `PerGB2018` (`30`-day retention, `1` GB daily cap) + Application Insights (`web`) | [`infra/modules/monitor.bicep`](infra/modules/monitor.bicep) |

Limits: [`docs/deployment-guide.md`](docs/deployment-guide.md) still describes Key Vault and Entra ID from an earlier revision, whereas current `infra/main.bicep` deploys only the Resource Group, Log Analytics, Application Insights, App Service Plan, and App Service (Entra ID was removed to simplify deployment, per [`docs/GUIDE.md`](docs/GUIDE.md)).

### Result 3: 2D CT organ fine-tuning raises Dice from 42.5% to 91.0%

<img src="BiomedParse-Fine-Tuning/images/biomedparse_2d_comparison.png" width="900" alt="Six-row by four-column 2D CT organ segmentation comparison produced by BiomedParse-Fine-Tuning/visualize_2d.py: Input, Ground Truth in green, Before original model in orange (Dice 37.0% to 53.7%), and After fine-tuned model in cyan (Dice 68.7% to 97.7%). The figure prints no slice or organ names; by their After values the rows are the six test slices of the table below, in the same order: slice025 left kidney, slice025 right kidney, slice030 left kidney, slice030 liver, slice030 right kidney, and slice035 left kidney.">

What the figure shows: qualitative and per-slice Dice comparison across 6 held-out CT organ slices before (orange) and after (cyan) 2D full fine-tuning of BiomedParse v2 (`371M` parameters, `biomedparse_v2.ckpt` `4.4` GB) on Azure `Standard_NV36ads_A10_v5` (NVIDIA A10 `24` GB). Generated by the author's script [`BiomedParse-Fine-Tuning/visualize_2d.py`](BiomedParse-Fine-Tuning/visualize_2d.py) in December 2024. The Dice values printed in the figure come from that script's own evaluation pass (before `37.0%` to `53.7%`, after `68.7%` to `97.7%`); the table below gives the values recorded in `BiomedParse-Fine-Tuning/README.md` (before `34.9%` to `53.2%`).

| Test slice | Text prompt | Before fine-tuning Dice | After fine-tuning Dice | Dice improvement |
|---|---|---|---|---|
| `slice025` | `left kidney` | `34.9%` | `97.7%` | `+62.8%` |
| `slice025` | `right kidney` | `47.6%` | `97.5%` | `+50.0%` |
| `slice030` | `left kidney` | `41.7%` | `95.9%` | `+54.2%` |
| `slice030` | `liver` | `53.2%` | `92.0%` | `+38.8%` |
| `slice030` | `right kidney` | `39.8%` | `94.2%` | `+54.4%` |
| `slice035` | `left kidney` | `37.9%` | `68.7%` | `+30.8%` |
| **Average (6 slices)** | — | **`42.5%`** | **`91.0%`** | **`+48.5%`** |

Training summary recorded in [`BiomedParse-Fine-Tuning/README.md`](BiomedParse-Fine-Tuning/README.md) (72 train slices, 18 test slices, `0`-`255` unnormalized Float32 inputs, AdamW `lr=1e-5`, `weight_decay=0.01`, Dice Loss, FP16 AMP, `batch_size=1`):

```text
[1/4] Loading model...
   Loaded 1050/1050 params
[2/4] Loading data...
   Train: 72, Test: 18
   Sample input range: 0 - 255
[3/4] Evaluating ORIGINAL model...
   Original Dice: 42.5%
[4/4] Training for 30 epochs...
Epoch   1: Loss=0.7854
Epoch  10: Loss=0.3012, Dice=68.4%
Epoch  20: Loss=0.1535, Dice=85.4%
Epoch  30: Loss=0.1359, Dice=91.0%
DONE! Original: 42.5% -> Best: 91.0%
Improvement: +48.5%
```

Limits: keeping raw `0`-`255` pixel values (without `/ 255.0`) and parsing the full organ name from filenames (`slice025_left_kidney.png` -> `"left kidney"`) were required for convergence. In [`BiomedParse-Fine-Tuning/finetune_2d.py`](BiomedParse-Fine-Tuning/finetune_2d.py) `NUM_EPOCHS` is set to `100`, while the training log in `BiomedParse-Fine-Tuning/README.md` records `30` epochs; training wall-clock time was not recorded.

### Result 4: 3D adrenal gland fine-tuning raises Dice from 73.9% to 90.2%

<img src="BiomedParse-Fine-Tuning/images/biomedparse_3d_comparison.png" width="900" alt="Two-row by four-column 3D CT adrenal gland segmentation comparison produced by BiomedParse-Fine-Tuning/visualize_3d.py: Input slice, Ground Truth in green, Before original model (row 1: 70.8%, row 2: 76.9%), and After fine-tuned model (row 1: 87.7%, row 2: 92.6%), with green for true positive, red for false positive, and orange for missed voxels. The figure prints no organ names; visualize_3d.py plots the Left Adrenal Gland in row 1 and the Right Adrenal Gland in row 2.">

What the figure shows: best-slice 3D segmentation overlays for left and right adrenal glands on `CT_AMOS_amos_0018.npz` (slices `15`-`45`, `30` slices, input shape `[1, 30, 512, 512]`, `0`-`255` range; left adrenal `1,247` voxels, right adrenal `892` voxels) before and after `100` epochs of 3D fine-tuning with a frozen backbone and gradient-enabled `forward_eval_with_grad`. Generated by the author's script [`BiomedParse-Fine-Tuning/visualize_3d.py`](BiomedParse-Fine-Tuning/visualize_3d.py) in December 2024.

| Target 3D organ | Ground-truth voxels | Before fine-tuning Dice | After fine-tuning Dice | Dice improvement |
|---|---|---|---|---|
| Left adrenal gland | `1,247` | `70.8%` | `87.7%` | `+16.9%` |
| Right adrenal gland | `892` | `76.9%` | `92.6%` | `+15.7%` |
| **Average (2 organs)** | — | **`73.9%`** | **`90.2%`** | **`+16.3%`** |

Training summary recorded in [`BiomedParse-Fine-Tuning/README.md`](BiomedParse-Fine-Tuning/README.md):

```text
[2/4] Loading data...
   Input shape: torch.Size([1, 30, 512, 512]), range: 0-255
   Left adrenal: 1247 voxels
   Right adrenal: 892 voxels
[3/4] Evaluating ORIGINAL model...
   Left Adrenal: 70.8%
   Right Adrenal: 76.9%
   Average: 73.9%
[4/4] Training for 100 epochs...
Epoch  10: Loss=0.4521, Dice=75.6%
Epoch  50: Loss=0.1187, Dice=88.2%  -> New best!
Epoch 100: Loss=0.0745, Dice=90.2%  -> New best!
DONE! Original: 73.9% -> Best: 90.2%
Improvement: +16.3%
```

Limits: [`BiomedParse-Fine-Tuning/finetune_3d.py`](BiomedParse-Fine-Tuning/finetune_3d.py) trains and evaluates on the same single CT volume (`CT_AMOS_amos_0018.npz`, slices `15`-`45`) rather than a held-out 3D test set. In the preserved original scripts, `finetune_3d.py` maps organ ID `11` to `"right adrenal gland"` and `12` to `"left adrenal gland"` whereas `visualize_3d.py` maps `11` to `"Left Adrenal Gland"` and `12` to `"Right Adrenal Gland"`, and lines 318 and 348 of `finetune_3d.py` use unquoted f-string names (`{Organ:<25}`, `{Average:<25}`) that raise `NameError` when printing the final table.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine; Python standard library only | under 1 second: 24 tests in 0.12 s on 8 December 2026 | no Azure charge |
| Deploy the `medimageparse-2d` and `medimageparse-3d` real-time endpoints and probe them with `curl` (step 2) | Azure AI Foundry, Hub-based project; one `Standard_DS3_v2` (or larger) instance per endpoint; Sweden Central in the guide | not recorded | list price not recorded for `Standard_DS3_v2` |
| Create the resources and deploy the web app with `azd up` (step 3) | Azure, in the region set by `AZURE_LOCATION` (not recorded): App Service Plan `B1` (Linux, 1 instance), Web App, Log Analytics workspace, Application Insights | not recorded | list price not recorded for App Service, Log Analytics or Application Insights |
| Run the app locally instead (step 3) | your machine, `streamlit run app_clean.py` | not recorded | no Azure charge for the app itself |
| Segmentation requests from the app (result 1) | your browser, the web app and the two endpoints | not recorded: no request log is saved in this folder | part of the endpoints' hourly charge; list price not recorded |
| 2D full fine-tuning: 30 epochs on 72 training slices, evaluated on 18 test slices (step 4, result 3) | Azure `Standard_NV36ads_A10_v5`, NVIDIA A10 24 GB, December 2024; region not recorded | not recorded | 3.20 USD per hour (East US) |
| 3D fine-tuning: 100 epochs on 30 slices of `CT_AMOS_amos_0018.npz` (step 4, result 4) | the same VM size | not recorded | 3.20 USD per hour (East US) |
| Comparison figures with `visualize_2d.py` and `visualize_3d.py` (results 3 and 4) | the same VM size | not recorded | 3.20 USD per hour (East US) |
| Delete the App Service resources and the two endpoints (step 5) | your machine and Azure AI Foundry | not recorded | no Azure charge for the delete calls |

Where these come from: the offline-test time was measured on 8 December 2026 by running `python -m unittest discover -s tests` with Python 3.13 on Windows. No file in this folder records how long an Azure stage took: [`docs/model-deployment-guide.md`](docs/model-deployment-guide.md) says to wait 5-10 minutes per model, [`docs/GUIDE.md`](docs/GUIDE.md) gives 5-7 minutes for `azd up` and [`docs/deployment-guide.md`](docs/deployment-guide.md) 5-10 minutes, all expected times, and the training logs in [`BiomedParse-Fine-Tuning/README.md`](BiomedParse-Fine-Tuning/README.md) have no timestamps. The VM size comes from that README, which names no region, so the price is the East US list price. List prices come from the Azure Retail Prices API (Linux, pay-as-you-go, read 8 December 2026) and cover GPU VM sizes only, so `Standard_DS3_v2`, App Service, Log Analytics and Application Insights have none here; the folder's own estimates (`$0.27` per hour per `Standard_DS3_v2` endpoint in Sweden Central, about `$13` per month for `B1`) are under [Result 2](#result-2-azure-deployment-via-bicep-and-azd). Not included: storage (including the `4.4` GB checkpoint), network traffic, idle time between steps, and the hours the endpoints and the App Service Plan stay deployed.

## Steps

Follow these steps to verify the codebase offline, deploy MedImageParse endpoints and the Streamlit app on Azure, or run BiomedParse v2 fine-tuning on your own GPU VM.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-checkout this folder and run offline tests | `git sparse-checkout set Multimodal-Models/MedImageParse`, `python -m unittest discover -s tests -v` | seconds (not recorded) |
| 2 | Azure AI Foundry portal | deploy `medimageparse-2d` and `medimageparse-3d` real-time endpoints and copy REST URLs + Primary Keys | Model Catalog -> `MedImageParse` / `MedImageParse 3D` -> Deploy; probe with `curl` | `5`-`10` minutes per model |
| 3 | your machine | deploy the Streamlit app to Azure App Service (`azd`), or run locally | `azd auth login --use-device-code`, `azd up`, `azd show` (or `pip install -r requirements.txt`, `streamlit run app_clean.py`) | `5`-`7` minutes for `azd up` (`5`-`10` minutes in deployment guide); local start not recorded |
| 4 (optional) | Azure GPU VM (`Standard_NV36ads_A10_v5`) | fine-tune BiomedParse v2 on custom 2D slices or 3D NPZ volumes | `python finetune_2d.py` or `python finetune_3d.py` inside `microsoft/BiomedParse` | not recorded |
| 5 | your machine and Azure AI Foundry | delete App Service resources and model endpoints to stop billing | `azd down --purge` and delete `medimageparse-2d` / `medimageparse-3d` endpoints | not recorded |

Prerequisites:

- **Azure subscription and RBAC.** Paid Azure subscription (no free/trial), Hub-based Azure AI Foundry project, `Azure AI Developer` role on the resource group, public network access enabled on the hub's Storage Account, and registered Resource Providers (`Microsoft.PolicyInsights`, `Microsoft.Cdn`, `Microsoft.MachineLearningServices`, `Microsoft.CognitiveServices`, `Microsoft.Storage`, `Microsoft.Compute`, `Microsoft.Network`, `Microsoft.KeyVault`).
- **Tools and Python.** Git, Python `3.9+` (App Service deploys `PYTHON|3.11`), and [Azure Developer CLI (`azd`)](https://aka.ms/azure-dev/install). Offline tests use only the Python standard library; running the app locally uses [`requirements.txt`](requirements.txt).
- **GPU environment for optional fine-tuning.** Azure `Standard_NV36ads_A10_v5` (NVIDIA A10 `24` GB) or equivalent CUDA GPU, PyTorch `2.0+`, [`BiomedParse-Fine-Tuning/requirements.txt`](BiomedParse-Fine-Tuning/requirements.txt), [`microsoft/BiomedParse`](https://github.com/microsoft/BiomedParse), and `biomedparse_v2.ckpt` (`4.4` GB).
- **Sample test images.** [`test_images/heart.png`](test_images/heart.png) (2D) and [`test_images/chris_t1.nii.gz`](test_images/chris_t1.nii.gz) (3D NIfTI, stored via Git LFS; run `git lfs pull` if your checkout shows a `132`-byte pointer file).

### 1. Get the code and run the offline tests

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/MedImageParse
cd Multimodal-Models/MedImageParse

python -m unittest discover -s tests -v
```

The test run needs no Azure account, GPU, or third-party packages and ends with:

```text
Ran 24 tests in <n>s

OK
```

### 2. Deploy MedImageParse 2D and 3D models in Azure AI Foundry

Follow [`docs/model-deployment-guide.md`](docs/model-deployment-guide.md) to create a Hub-based project, assign `Azure AI Developer`, enable Storage Account public access, and deploy `medimageparse-2d` and `medimageparse-3d` on `Standard_DS3_v2` (or higher). Then verify each endpoint responds:

```bash
curl -X POST <2d-endpoint-url> \
  -H "Authorization: Bearer <2d-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"test": "connection"}'

curl -X POST <3d-endpoint-url> \
  -H "Authorization: Bearer <3d-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"test": "connection"}'
```

Expected result: HTTP 200 or a payload validation response from Azure ML (not connection refused or HTTP 401).

### 3. Deploy the web app with azd or run it locally

To deploy to Azure App Service:

```bash
azd auth login --use-device-code
azd up
azd show
```

To run locally instead:

```bash
pip install -r requirements.txt
streamlit run app_clean.py
```

Open the URL printed by `azd show` (or `http://localhost:8501` locally), sign in with default account `admin` and password `admin123` (from `user_auth.py`; change it immediately under Account Settings), select `中文` or `English`, paste your 2D or 3D REST Endpoint URL and Primary Key in the sidebar, click **Save Config**, upload an image (for example `test_images/heart.png`), and run segmentation.

### 4. Fine-tune BiomedParse v2 on custom 2D or 3D data (optional)

On your GPU machine, clone `microsoft/BiomedParse`, place `biomedparse_v2.ckpt` (`4.4` GB) in the BiomedParse root, copy the training script from `BiomedParse-Fine-Tuning/`, and update `SAVE_DIR` and dataset paths (`data_root` for 2D, `IMG_PATH` / `GT_PATH` for 3D):

```bash
git clone https://github.com/microsoft/BiomedParse.git
cd BiomedParse

cp /path/to/BiomedParse-Fine-Tuning/finetune_2d.py .
python finetune_2d.py
```

For 3D fine-tuning, copy and run `finetune_3d.py` in the same directory:

```bash
cp /path/to/BiomedParse-Fine-Tuning/finetune_3d.py .
python finetune_3d.py
```

Expected startup lines (from [`BiomedParse-Fine-Tuning/README.md`](BiomedParse-Fine-Tuning/README.md)):

```text
BiomedParse 2D Fine-tuning - CORRECT (0-255 input)
[1/4] Loading model...
   Loaded 1050/1050 params
[2/4] Loading data...
   Sample input range: 0 - 255
```

### 5. Clean up Azure resources

Remove the App Service, App Service Plan, Log Analytics Workspace, and Application Insights created by `azd up`:

```bash
azd down --purge
```

Also delete the `medimageparse-2d` and `medimageparse-3d` real-time endpoints in Azure AI Foundry Portal -> **Endpoints** so VM charges stop.

### If a step stops

| You see | Do |
|---|---|
| Azure AI Foundry model deployment shows `Failed` with no detailed message | Register Resource Providers (`Microsoft.PolicyInsights`, `Microsoft.Cdn`, `Microsoft.MachineLearningServices`, `Microsoft.CognitiveServices`, `Microsoft.Storage`, `Microsoft.Compute`, `Microsoft.Network`, `Microsoft.KeyVault`), assign `Azure AI Developer` to your user at resource-group scope, and enable Storage Account public access ([`docs/model-deployment-guide.md`](docs/model-deployment-guide.md)) |
| `Your subscription type is not supported for this operation` or `No hubs available` | Switch to a paid Azure subscription and create a Hub-based Azure AI Foundry project rather than a standalone project |
| `azd up` fails with App Service quota `Limit: 0` | Check regional quota with `az rest` ([`docs/GUIDE.md`](docs/GUIDE.md)), switch region via `azd env set AZURE_LOCATION <region>`, or change the SKU in `infra/modules/app-service.bicep` |
| Endpoint returns HTTP `401` (`Invalid authentication`) | Re-copy the exact REST endpoint URL and Primary Key from Azure AI Foundry -> **Endpoints** with no trailing whitespace |
| `Invalid username or password` on login | Use the default credentials created by `user_auth.py` (`admin` / `admin123`), not `admin123!` or `ADMIN_PASSWORD` from Bicep |
| `nibabel library is required for NIfTI files` or `File too small (< 348 bytes)` | Install dependencies via `pip install -r requirements.txt`; if `test_images/chris_t1.nii.gz` is `132` bytes, run `git lfs pull` to download the real NIfTI file (`4,183,263` bytes) |
| BiomedParse 2D/3D fine-tuning outputs empty or poor masks | Keep input tensors in `0`-`255` Float32 range (do not divide by `255.0`) |
| BiomedParse 2D predicts both kidneys when prompted for `"left kidney"` | Extract the full organ name after the slice prefix (`" ".join(base.split("_")[1:])`) instead of taking only the last underscore token |
| `GlobalHydra is already initialized` or `Batch size > 1 is not supported.` | Call `GlobalHydra.instance().clear()` before `initialize(...)`, and set `batch_size=1` when prompts vary per sample |
| `NameError` at the final summary print of `finetune_3d.py` | Known issue in the preserved original script (lines 318 and 348); checkpoints are already saved to `output/finetune_3d/biomedparse_3d_adrenal_best.pt` during the training loop |

