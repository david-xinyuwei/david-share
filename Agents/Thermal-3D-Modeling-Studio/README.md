# Thermal 3D Modeling Studio: Azure OpenAI GPT-6 Astra Writes the Model Code, OpenCascade Builds the STEP

[![Model](https://img.shields.io/badge/model-GPT--6%20Astra%202026--09--03-0078D4)](#purpose)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20one%20script-0078D4)](#steps)
[![CAD kernel](https://img.shields.io/badge/CAD-CadQuery%202.8%20%C2%B7%20OpenCascade-0078D4)](#terms-used-on-this-page)
[![Scenarios](https://img.shields.io/badge/scenarios-15%20%C2%B7%20English%20%2B%20Chinese-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20repo%20%2B%2088%20Python%20%2B%2039%20Node-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

A thermal-management engineer often starts a new part from one sentence or a 2D drawing: "a 320 × 180 × 12 mm aluminium cold plate with six S-shaped channels", an electronic expansion valve body, a manifold module with pumps and valves. Before anyone opens SolidWorks, the team wants to turn the idea around, check its mass and heat-transfer area, compare two versions and show it in a review. Text-to-image and text-to-mesh models return a picture or a mesh with no dimensions, no mass and no STEP file.

This studio asks **GPT-6 Astra** on Microsoft Foundry to write code instead of pixels. In **Track A** it writes a complete three.js page that the browser renders as an interactive concept model. In **Track B** it writes a CadQuery script that the **OpenCascade** kernel turns into a STEP solid whose volume and mass are computed exactly. Image models only make presentation pictures (Tracks C and D).

The repository deploys the studio for you. One script, `infra/up.ps1`, creates the Azure resources (the model deployments, a managed identity with its role, the network and an Ubuntu VM), installs the studio on the VM and serves it over HTTPS; `infra/verify.ps1` checks it from the outside and `infra/down.ps1` removes everything ([Steps](#steps)). A second script, `infra/up-hosted.ps1`, deploys the same studio without a VM: as a Microsoft Foundry hosted agent behind a web front on Azure Container Apps ([step 2b](#2b-or-deploy-it-as-a-microsoft-foundry-hosted-agent)); the same `verify.ps1` and `down.ps1` check and remove it.

This repository answers six questions:

1. Can **GPT-6 Astra** generate an interactive three.js concept model, and can **OpenCascade** (via CadQuery) turn the same part into an exact STEP solid with matching renders?
2. Does the studio cover multiple engineering parts out of the box without requiring a live model call first?
3. Can engineers inspect internal channels and individual components directly on the B-rep solid in the browser?
4. Can one script deploy the studio on Azure, verify every path over HTTPS, and tear everything down cleanly?
5. Can a render show the part where such parts are really installed, found by a web search rather than a scene written by hand?
6. Can the same studio run as a Microsoft Foundry hosted agent, with no VM, and pass the same checks?

The answers are under [Results](#results). To deploy, verify and remove the studio in your own subscription, follow the [Steps](#steps). What each test layer checks is in [docs/TESTING.md](docs/TESTING.md), and third-party licenses and image origins are in [NOTICE.md](NOTICE.md).

| Deliverable | Where | Use it to |
|---|---|---|
| Deployment automation | `infra/`: `main.bicep`, `up.ps1`, `verify.ps1`, `down.ps1`, `vm-install.sh` | create every Azure resource and the VM, install the studio and serve it over HTTPS, check it from outside, remove it |
| Hosted-agent edition | `infra/`: `hosted.bicep`, `up-hosted.ps1`, `deploy_agent.py`; `studio/hosted/` | run the same studio as a Microsoft Foundry hosted agent behind an Azure Container Apps web front, with no VM; [studio/hosted/README.md](studio/hosted/README.md) explains the two parts and what was measured |
| The studio | `studio/`: FastAPI backend, browser front end | the application itself; 15 scenario cards in two groups (thermal parts, notebook manufacturing), English and Chinese UI |
| Prompts and output contracts | `studio/scenarios.py`, `CAD_PROMPT` in `studio/app.py` | see exactly what GPT-6 is told: four marked blocks for the three.js page, `PARTS` / `MATERIALS` for the CadQuery script |
| CAD runner | `studio/cad_runner.py` | run model-written CadQuery safely: allow-list check, separate process, STEP / STL / GLB export, automatic edge break |
| 15 reference CadQuery scripts | `studio/cad_examples/`, `studio/cad_examples_en/` | build 15 STEP solids with no model call; `coldplate.py` is also the worked example inside GPT-6's prompt |
| 30 recorded GPT-6 responses | `studio/cache/` | open every scenario instantly without calling Azure |
| VM setup scripts | `studio/deploy/` | the host setup and install scripts, nginx and systemd files that `infra/vm-install.sh` runs on the VM; `deploy.ps1` pushes a local working copy to an existing VM over SSH |
| Tests | `tests/test_offline.py`, `studio/tests/` | check your copy offline; [docs/TESTING.md](docs/TESTING.md) says what each test layer checks |

Five things to know before you start (including what the studio is not):

- The end-to-end deployment and verification were recorded in `eastus2` on 14 November 2026 with `gpt-6-astra` (`2026-09-03`), `gpt-image-2.5-sunburst` (`2026-09-08`), CadQuery `2.8.0` (`cadquery-ocp` `7.9.3.1.1`), Azure CLI `2.92.0` and PowerShell `7.7.0` on Windows 11 (recorded in [`docs/TESTING.md` at commit `ebc1f61e`](https://github.com/david-xinyuwei/david-share/blob/ebc1f61e674ff61f618209369902da7c37691b15/Agents/Thermal-3D-Modeling-Studio/docs/TESTING.md#recorded-deployment); macOS and Linux were not tested for `infra/*.ps1`); the 30 recorded GPT-6 responses in [`studio/cache/`](studio/cache/) were captured on 9–12 September 2026. The studio code in `studio/` was updated on 13 December 2026 (render styles, the web search for **Installed in context**, an optional MAI render tab); `infra/` and the install path did not change, so the deployment above was not repeated: the updated code was checked with the offline tests and end to end on an existing deployment running gpt-6.2-astra. The hosted-agent edition was deployed end to end with `infra/up-hosted.ps1` on 14 December 2026 in `swedencentral`, its web front in `northeurope`, with `gpt-6.2-astra` (`2026-11-17`) ([Result 6](#result-6-the-studio-as-a-microsoft-foundry-hosted-agent)).
- The metrics GPT-6 prints next to a Track A model are its own estimates. Track B computes volume, mass, bounding box and surface area exactly, but of a solid that GPT-6 (or a reference script) built from a description: a concept part with no tolerances or drawings, not a checked design.
- gpt-image pictures are illustrations; the model may change proportions and details. The engineering render of Track C is the picture that lines up with the STEP.
- **Installed in context** places the part where a web search says such parts are really installed, but the image model still draws the scene: the surroundings show where the part goes, not a specific product. The page lists the search sources under the prompt.
- A live call takes minutes and costs tokens. The VM bills while it runs; in the hosted-agent edition the web front bills while it runs and each visitor's agent session while its compute runs. Browsing the 15 recorded examples calls no model.

| Responsibility | Microsoft Foundry | This repository | You |
|---|---|---|---|
| Models | runs GPT-6 Astra, gpt-image-2.5, the web search tool of the Responses API and, optionally, MAI-Image-2.6 and MAI-Image-2.7 | the prompts and output contracts; `infra/main.bicep` or `infra/hosted.bicep` creates the model deployments | the quota; you pay for the tokens |
| Running the studio | runs the hosted agent's container, one sandbox per signed-in browser (hosted-agent edition) | app, CAD runner, the deployment that creates the VM and installs the studio, or builds the images and creates the hosted agent and its web front | an Azure subscription in which you can create resources and assign roles; you pay for the VM, or for the web front and the agent sessions, while they run |
| Engineering decisions | — | exact B-rep metrics of each generated solid | design review, tolerances, release |

<img src="images/architecture-en.png" width="900" alt="Architecture: four tracks across browser, Azure VM and Microsoft Foundry. Track A: the browser runs the three.js page GPT-6 wrote; the backend builds the prompt and streams GPT-6 Astra's answer. Track B: the CAD runner checks and runs GPT-6's CadQuery script with OpenCascade and returns STEP. Track C: gpt-image-2.5 redraws a snapshot, while the engineering renderer draws the STEP mesh with no model. Track D: concept images from gpt-image-2.5 or MAI-Image-2.6. Model calls use the VM's managed identity.">

What the figure shows: the four tracks, which code is ours, and which model each track calls; `infra/up.ps1` creates the VM and the Foundry side of it. It is an original explanatory diagram. Not drawn: the web search that runs before an **Installed in context** render (item 3 below).

### How a request moves

1. **Track A, 3D model.** The browser posts the conversation to `/api/generate`. The backend adds the system prompt (output contract plus modeling rules for the scenario) and streams GPT-6 Astra's answer back over SSE. GPT-6 writes four marked blocks: `<<<SUMMARY>>>`, a complete three.js page in `<<<HTML>>>`, the metrics as JSON in `<<<METRICS>>>`, and three follow-up ideas. When the HTML block closes, the browser starts rendering it in a sandboxed iframe while the metrics are still streaming. The last three model answers stay in the conversation, so "make the channels 8 instead of 6" edits the previous version.
2. **Track B, CAD solid.** **Generate STEP** sends the same part (your request, GPT-6's summary and the `const P = {...}` parameter block of the three.js page) to `/api/cad`. GPT-6 writes a CadQuery script. `cad_runner.py` parses it and rejects anything outside an allow-list (only `cadquery`, `math` and a few standard modules; no `open`, `exec` or exporters), runs it in a separate Python process without the server's Azure settings, breaks sharp edges with R0.3–1.2 mm fillets, and exports `model.step` (an assembly with part names), `model.stl`, `model.glb` and `parts.json`. OpenCascade computes volume, mass, bounding box and surface area from the exact solid. If the script fails, the error goes back to GPT-6, up to 3 attempts.
3. **Track C, images.** **Photoreal render** sends a WebGL snapshot of the 3D view to gpt-image-2.5 (`images.edit`) in the **Style** picked next to it: **Studio product shot**, **Trade-show lighting**, **Exploded-view poster**, **Section illustration** or **Installed in context**. On a card that shows no physical part (APS scheduling) the styles that need one are greyed out. For **Installed in context** the backend first asks the GPT-6 deployment where such a part is really installed, through the Responses API with the `web_search` tool; the short scene it returns goes into the image prompt, and the page shows the scene and its sources. A card can limit where the search looks (`web_search` in `studio/scenarios.py`); if the search fails, the card's own scene is used. With `MAI_RENDER_MODEL` set, an **MAI render** tab sends the same snapshot to MAI-Image-2.7. The engineering render instead draws the STEP's mesh with three.js, from the same camera as the STEP outline, so the two coincide; no image model is involved.
4. **Track D, concept image.** Before any 3D exists, a sentence becomes a concept picture (gpt-image-2.5, or MAI-Image-2.6 which can search the web first); **Build 3D from this image** attaches it to a Track A request.
5. **Proposal.** **Proposal (.docx)** assembles the request, screenshots, metrics and STEP data with python-docx, plus one GPT-6 call that writes the key points, risks and next steps.
6. **Sign-in and keys.** Visitors sign in to the studio; every model call uses the server's connection. On the VM the backend gets a Microsoft Entra token with its managed identity, in the hosted agent with the agent's own identity, locally with `az login`; the browser never receives a key or token.

### Two editions: a VM or a Microsoft Foundry hosted agent

Both editions run the same `studio/` code and show the same page. They differ in where the backend runs and how the browser reaches it.

| Edition | VM: `infra/up.ps1` (step 2) | Microsoft Foundry hosted agent: `infra/up-hosted.ps1` (step 2b) |
|---|---|---|
| Where `studio/app.py` runs | under systemd on an Ubuntu 24.04 VM, behind nginx | in a container that Microsoft Foundry Agent Service runs as a hosted agent: one sandbox (4 vCPUs, 8 GiB) per signed-in browser |
| What the browser opens | the VM's HTTPS address | a web front on Azure Container Apps: it serves the page, the sign-in and the saved examples, and relays every live request to the agent |
| Identity of the model calls | the VM's managed identity | the agent's own identity; the web front's identity may only call the agent |
| Files a live run writes (STEP, renders) | the VM's disk | the session's storage |
| How the code gets there | the VM downloads `studio/` from this repository and builds the 15 reference solids | three images built in your Azure Container Registry: dependencies, data (three.js and the 15 reference solids), code |
| What bills while nobody uses it | the VM | the web front's one replica; an agent session stops its compute 30 minutes after its last request |

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS, sign-in cookie"| F["Web front<br/>Azure Container Apps<br/>studio/hosted/front_main.py"]
    F -->|"POST invocations, Entra token<br/>role Foundry Agent Consumer<br/>one session per signed-in browser"| A["Hosted agent thermal-3d-studio<br/>Microsoft Foundry Agent Service<br/>studio/hosted/agent_main.py runs studio/app.py"]
    A -->|"Entra token of the agent's identity<br/>role Cognitive Services OpenAI User"| M["Model deployments<br/>gpt-6.2-astra, gpt-image-2.5-sunburst"]
    R["Azure Container Registry<br/>images base, data, code"] -.->|"AcrPull by identity"| F
    R -.->|"AcrPull by identity"| A
```

Why a web front: a hosted agent's endpoint accepts Microsoft Entra tokens only and passes no cookie, so a browser cannot open it directly. The front keeps the page and the sign-in, and sends each studio API call to the agent through the Invocations protocol; the agent's answer, a stream included, comes back unchanged. Each signed-in browser gets its own agent session, and another identity cannot use it. Both parts run the same image (`STUDIO_ROLE=front` selects the front). The measurements behind these statements, and the limits found, are in [studio/hosted/README.md](studio/hosted/README.md).

### Terms used on this page

| Term | Meaning here |
|---|---|
| three.js, WebGL | a JavaScript 3D library and the browser API it draws with; Track A's output is a three.js page |
| B-rep (boundary representation) | how CAD describes a solid: exact faces (planes, cylinders, free-form surfaces) bounded by edges and closed into a volume. A Ø6 mm hole is a cylinder of radius 3 mm, not a ring of triangles |
| OpenCascade (OCCT) | open-source geometry kernel: builds B-rep solids, booleans and fillets; reads and writes STEP |
| CadQuery | Python library that describes a part as code and calls OpenCascade |
| STEP (`.step`, ISO 10303) | the exchange format CAD programs read; it carries the exact B-rep and the part names into SolidWorks, NX or Creo |
| STL, GLB (glTF) | triangle meshes. STL for 3D printing and previews; GLB for the web, with materials and a part tree. The studio shows the STEP through its GLB |
| Engineering render | a picture of the STEP's mesh drawn by three.js with no image model; it lines up with the STEP |
| Web search | the `web_search` tool of the Azure OpenAI Responses API: the model searches the public web and answers with its sources. It is powered by Web IQ, which may add costs, and data may be sent outside the Azure compliance boundary ([Microsoft Learn](https://learn.microsoft.com/azure/foundry/openai/how-to/web-search)) |
| Reasoning effort | how long GPT-6 thinks before it answers: `low`, `medium`, `high` or `xhigh` for gpt-6-astra. `.env.example` sets `low` as the server default; the selector next to the send button changes it per request |
| SSE (server-sent events) | the stream that carries tokens, progress and heartbeats from the backend to the browser |
| Bicep | Azure's language for declaring resources; `infra/main.bicep` lists every resource the studio needs |
| Managed identity | an identity Azure gives the VM. The studio exchanges it for Microsoft Entra tokens to call the models, so no key is stored anywhere |
| Run Command | runs a script inside a VM through Azure's control plane; `up.ps1` installs the studio with it, so no SSH connection is needed |
| Hosted agent | a container image that Microsoft Foundry Agent Service runs for you; each session gets its own sandbox and storage, and callers reach it through the Foundry project's endpoint with a Microsoft Entra token |
| Invocations protocol | the hosted agent's protocol for plain HTTP requests: the caller posts a body to the agent's `invocations` endpoint and gets the answer back as it is, a stream included |
| Azure Container Apps | Azure's serverless container service; the hosted-agent edition's web front runs there |

## Results

Six results:

1. [Four-track output and narrated walkthroughs](#result-1-four-track-output-and-narrated-walkthroughs): two English walkthrough videos (recorded examples and a live request) and four tracks on the integrated thermal-management module (20 heat-exchanger plates in the OCCT solid).
2. [More scenarios](#result-2-more-scenarios): 15 scenarios across 2 industry groups, backed by 30 recorded GPT-6 responses and 15 reference CadQuery scripts in both Chinese and English.
3. [Working with the solid](#result-3-working-with-the-solid): section planes and part isolation run on the GLB mesh exported from the 320 × 180 × 12 mm EV battery cold plate STEP solid.
4. [Automated Azure deployment, verification and offline checks](#result-4-automated-azure-deployment-verification-and-offline-checks): 10 of 10 HTTPS checks pass with `infra/verify.ps1 -Full` after a 14 min `infra/up.ps1` deploy, with 15 Chinese and 15 English STEP solids built on the VM, plus 14 repository offline tests, 88 Python unit tests and 39 Node front-end tests.
5. [Render styles and the installed scene](#result-5-render-styles-and-the-installed-scene): one 3D snapshot of the electronic expansion valve in 4 of the 5 render styles; for the installed scene a web search found where such a valve is installed and cited 6 documents.
6. [The studio as a Microsoft Foundry hosted agent](#result-6-the-studio-as-a-microsoft-foundry-hosted-agent): deployed by `infra/up-hosted.ps1` with no VM; through the Container Apps web front, `infra/verify.ps1 -Full` passed 10 of 10 checks and the seven-step browser walkthrough passed 7 of 7 in 178.4 s.

Where they come from: the 30 recorded GPT-6 responses in [`studio/cache/`](studio/cache/) were captured on 9–12 September 2026; the 15 Chinese and 15 English reference CadQuery scripts live in [`studio/cad_examples/`](studio/cad_examples/) and [`studio/cad_examples_en/`](studio/cad_examples_en/); the unretouched screenshots, renders and architecture figure live in [`images/`](images/) (origins and third-party licenses in [`NOTICE.md`](NOTICE.md)); the deployment, verification and teardown figures come from the 14 November 2026 end-to-end run of [`infra/`](infra/) in `eastus2`; three.js r160 SHA-256 pinning lives in [`tools/vendor_three.py`](tools/vendor_three.py); the render-style pictures of [Result 5](#result-5-render-styles-and-the-installed-scene) come from one 3D snapshot rendered with gpt-image-2.5 on 10 November and 12–13 December 2026, and its quoted scene and search times from the web searches of 13 December 2026; [Result 6](#result-6-the-studio-as-a-microsoft-foundry-hosted-agent) comes from the run of `infra/up-hosted.ps1`, `infra/verify.ps1 -Full` and the browser walkthrough on 14 December 2026; and every test layer — repository offline tests under `tests/` plus the studio's own tests under [`studio/tests/`](studio/tests/) — is detailed in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Four-track output and narrated walkthroughs

**Videos.** Two narrated walkthroughs in English. Both are edited screen recordings of the studio with narration and captions added.

*Recorded examples.* The architecture, then saved GPT-6 pages and pre-generated STEP solids opened with no model call: the electronic expansion valve as the three.js page and the code GPT-6 wrote, its OCCT solid cut by a section, the gpt-image render with the STEP outline laid over it next to the engineering render, the cost comparison for the four-way valve, and a drawing rebuilt in 3D. The video covers the thermal-management cards; the architecture figure is cut in between the recordings.

https://github.com/user-attachments/assets/66148365-f3aa-44a7-a129-cef898e68cb3

*Live generation.* One request sent live to the studio on its Azure VM: a variant of the EV battery cold plate. GPT-6 Astra streams the three.js page, **Generate STEP** has it write the CadQuery script that OpenCascade builds, and **Photoreal render** calls gpt-image-2.5. The waits are shown in real time, uncut. It is a demonstration, not a measurement.

https://github.com/user-attachments/assets/7ee81aaa-a5f8-46e3-aae7-0410739226ed

The integrated thermal-management module, one of the 15 scenarios, as the studio shows it. The screenshots and the engineering render were taken from the pre-generated example with no model call; the gpt-image picture comes from one call through the studio page. None of them is retouched.

| Track A: the three.js page GPT-6 wrote (recorded answer) | Track B: the OCCT solid of the same part, quad view |
|---|---|
| <img src="images/track-a-concept-en.jpg" width="440" alt="Studio in English with the integrated thermal-management module opened from its recorded GPT-6 answer. The source bar reads 'Current model: saved example (no GPT-6 call this time)'; the main viewport shows GPT-6's three.js concept model of the manifold with pump, valve and chiller on a grid, and the outliner lists its parts."> | <img src="images/track-b-brep-quad-en.jpg" width="440" alt="The same scenario with the OCCT B-rep solid in the quad view: top, perspective, front and right. The badge reads 'Pre-generated B-rep solid (matches STEP)'; the outliner lists the manifold body, five-way e-valve, e-pump, plate heat exchanger shell, 20 heat-exchanger plates and two quick connectors."> |

| Track C: gpt-image-2.5 redraws a 3D snapshot (illustration) | Track C: engineering render of the STEP mesh, STEP outline and edges in cyan |
|---|---|
| <img src="images/module-gpt-image-render.jpg" width="440" alt="gpt-image-2.5 picture of the integrated module: a photo-style studio shot of a black ribbed manifold carrying an aluminium valve and pump, a stainless plate heat exchanger and quick connectors. The image model redrew it from a 3D snapshot; an illustration, not geometry."> | <img src="images/module-engineering-render-step-lines.jpg" width="440" alt="Engineering render of the integrated module drawn from its STEP mesh on a light studio backdrop, with the STEP outline and edges in cyan lying on the part."> |

**What to look at.** The top row shows one part twice. On the left is the page GPT-6 wrote: its shapes and the metrics it prints are the model's own. On the right is the exact solid of the reference script, measured by OCCT. In the bottom row, gpt-image-2.5 turns a snapshot of the 3D view into a photograph-like picture, but the model redraws the part, so details can differ from the STEP. The engineering render is drawn from the STEP's own mesh, which is why the cyan STEP outline lies on it.

### Result 2: More scenarios

Six of the other scenarios. On the left is the page GPT-6 wrote for the scenario card, shown as written: the scene, the panel of figures and the buttons are the model's own. On the right is the OCCT solid of the reference script in the studio's viewport. All 15 open in the studio once it is deployed.

| Scenario | Track A: the page GPT-6 wrote (recorded answer) | Track B: the OCCT solid of the reference script |
|---|---|---|
| EV Battery Cold Plate | <img src="images/gallery-coldplate-gpt6-en.jpg" width="360" alt="EV Battery Cold Plate: the three.js page GPT-6 wrote for this scenario card, shown as written (recorded answer)"> | <img src="images/gallery-coldplate-brep-en.jpg" width="360" alt="EV Battery Cold Plate: the OCCT B-rep solid of the reference script in the studio's 3D viewport"> |
| Electronic Expansion Valve Body | <img src="images/gallery-exv-gpt6-en.jpg" width="360" alt="Electronic Expansion Valve Body: the three.js page GPT-6 wrote for this scenario card, shown as written (recorded answer)"> | <img src="images/gallery-exv-brep-en.jpg" width="360" alt="Electronic Expansion Valve Body: the OCCT B-rep solid of the reference script in the studio's 3D viewport"> |
| Micro-channel Heat Exchanger | <img src="images/gallery-mchx-gpt6-en.jpg" width="360" alt="Micro-channel Heat Exchanger: the three.js page GPT-6 wrote for this scenario card, shown as written (recorded answer)"> | <img src="images/gallery-mchx-brep-en.jpg" width="360" alt="Micro-channel Heat Exchanger: the OCCT B-rep solid of the reference script in the studio's 3D viewport"> |
| AIDC Coolant Distribution Unit | <img src="images/gallery-cdu-gpt6-en.jpg" width="360" alt="AIDC Coolant Distribution Unit: the three.js page GPT-6 wrote for this scenario card, shown as written (recorded answer)"> | <img src="images/gallery-cdu-brep-en.jpg" width="360" alt="AIDC Coolant Distribution Unit: the OCCT B-rep solid of the reference script in the studio's 3D viewport"> |
| Vehicle Thermal Management System | <img src="images/gallery-vehicle_tms-gpt6-en.jpg" width="360" alt="Vehicle Thermal Management System: the three.js page GPT-6 wrote for this scenario card, shown as written (recorded answer)"> | <img src="images/gallery-vehicle_tms-brep-en.jpg" width="360" alt="Vehicle Thermal Management System: the OCCT B-rep solid of the reference script in the studio's 3D viewport"> |
| Notebook Dual-Fan Thermal Module | <img src="images/gallery-nb_thermal-gpt6-en.jpg" width="360" alt="Notebook Dual-Fan Thermal Module: the three.js page GPT-6 wrote for this scenario card, shown as written (recorded answer)"> | <img src="images/gallery-nb_thermal-brep-en.jpg" width="360" alt="Notebook Dual-Fan Thermal Module: the OCCT B-rep solid of the reference script in the studio's 3D viewport"> |

### Result 3: Working with the solid

The viewport shows the B-rep solid through the mesh exported with its STEP, so the viewer's tools act on the real part geometry, not on GPT-6's scene.

| Section: a plane normal to Y, quad view | Isolate selection: one part of the solid alone |
|---|---|
| <img src="images/feature-section-en.jpg" width="440" alt="Quad view of the EV battery cold plate B-rep with Section set to Y: a horizontal plane cuts the plate, and the top and perspective views look into its serpentine coolant channel; the front and right views show the thin plate edge-on. The outliner lists the channel base plate, top cover, inlet fitting and outlet fitting."> | <img src="images/feature-isolate-en.jpg" width="440" alt="The EV battery cold plate B-rep in the perspective view after Isolate selection: only the channel base plate is shown, outlined in orange, with the grooves of the serpentine coolant channel and the mounting lugs; in the outliner only the channel base plate is still checked."> |

With **Section** set to Y, a horizontal plane cuts the EV battery cold plate, and the top and perspective views look into its serpentine coolant channel. With **Isolate selection**, the part selected in the outliner, here the channel base plate, is the only one left, so the channel grooves in it are in plain view.

### Result 4: Automated Azure deployment, verification and offline checks

In the 14 November 2026 run in `eastus2`, `infra/up.ps1` provisioned the AI resource, managed identity, network and Ubuntu 24.04 VM and installed [`studio/`](studio/) in about 14 min (`THERMAL_INSTALL=PASS`, 604 s on the VM: 425 s for the 15 Chinese solids and 73 s for the 15 English solids, with `no_edge_break=nb_thermal` on Linux OpenCascade 7.9.3). `infra/verify.ps1 -Full` then passed 10 of 10 public HTTPS checks (including one live **Generate STEP** and one `gpt-image-2.5-sunburst` concept picture in about 2 min; 2.1 min in [`verify.json` at commit `ebc1f61e`](https://github.com/david-xinyuwei/david-share/blob/ebc1f61e674ff61f618209369902da7c37691b15/Agents/Thermal-3D-Modeling-Studio/evidence/deploy-20261114/verify.json)), and `infra/down.ps1` deleted the resource group and purged the soft-deleted AI resource in about 4 min. Full command transcripts and parameters are under [Steps](#steps); what all seven test layers check (14 repository offline tests under `tests/`, 88 Python unit tests, 39 Node front-end tests, 15 OCCT builds, 23 browser checks, 15 engineering renders and live deployment checks) is in [docs/TESTING.md](docs/TESTING.md), and third-party licenses and image origins are in [NOTICE.md](NOTICE.md).

### Result 5: Render styles and the installed scene

**Photoreal render** turns one WebGL snapshot into a picture in the **Style** picked next to it. The four pictures below come from the same 3D snapshot of the electronic expansion valve, made with gpt-image-2.5 through the studio's own render path (`pregen_render_styles.py`); the valve has no pre-generated exploded view.

| Studio product shot | Trade-show lighting |
|---|---|
| <img src="images/render-style-exv-studio.jpg" width="440" alt="Studio product shot of the electronic expansion valve by gpt-image-2.5: black motor housing with a connector on top, brass valve body, copper inlet pipe on the side and outlet pipe at the bottom, on a light grey backdrop."> | <img src="images/render-style-exv-exhibition.jpg" width="440" alt="The same valve on a dark exhibition plinth under blue stage lighting."> |

| Section illustration | Installed in context |
|---|---|
| <img src="images/render-style-exv-section.jpg" width="440" alt="Section illustration on white: the valve body cut lengthwise, showing the needle and seat, with the refrigerant passages coloured blue and both copper pipes cut open."> | <img src="images/render-style-exv-installed.jpg" width="440" alt="Installed in context: the valve upright inside an opened air-handler cabinet, the finned evaporator coil with copper U-bends on the left, an insulated copper pipe entering the side port, the bottom outlet feeding a distributor with many thin copper tubes, and a wiring harness from the control board to the motor housing."> |

A fixed scene text cannot know where each kind of part is installed, so for the installed picture the studio first asked a web search. It returned this scene, which went into the image prompt: “Behind the service panel of a split-system air handler, the brass expansion valve stands upright beside the finned evaporator coil, above the condensate pan. The copper liquid line enters the side port. The bottom outlet feeds a distributor whose narrow copper tubes fan out to the coil circuits. A wiring harness connects the black stepper housing on top of the valve to the air handler’s control board.” The search cited six documents, service manuals and product sheets of air-conditioning equipment; the studio lists them under the prompt. The image model still draws the scene, so it shows where the part goes, not a specific product. Measured on 13 December 2026, the first search for a card took 6 to 49 s with gpt-6-astra or gpt-6.2-astra; the studio keeps the result for that card while it runs.

### Result 6: The studio as a Microsoft Foundry hosted agent

On 14 December 2026, `infra/up-hosted.ps1` deployed the studio from this repository as a hosted agent in `swedencentral`, with the web front in `northeurope`: Container Apps refused a new environment in Sweden Central that day, so the script moved the front to the next region of its list. The code in `studio/` was that of 14 December 2026, the version in this repository. Through the web front's public address:

- `infra/verify.ps1 -Full` passed 10 of 10 checks in 80 s, among them one GPT-6 call made by the agent (1.9 s), a live **Generate STEP** (36.4 s; OpenCascade in the agent 10.5 s; 4 solids, a STEP of 1,132,275 bytes) and a gpt-image concept picture (14.3 s).
- A seven-step browser walkthrough in headless Edge passed 7 of 7 in 178.4 s: sign-in, the saved example, a live cold plate from GPT-6.2 (48.0 s), **Generate STEP** (41.2 s; OpenCascade 11.7 s), **Photoreal render** (20.6 s), the saved example in the Chinese UI, and sign-out, after which the API refused the session.

<img src="images/hosted-live-step-en.jpg" width="900" alt="The studio served by the hosted-agent edition's web front, after Call GPT-6.2 live and Generate STEP in the browser walkthrough of 14 December 2026. The source bar reads 'Current model: this live GPT-6.2 response' with gpt-6.2-astra-2026-11-17, reasoning low and a generation time of 42.9 s; the badge reads 'B-rep solid (matches STEP)'; the conversation panel says 'B-rep solid in the main viewport: 6 parts, 59,234 triangles, identical to STEP'; the viewport shows the aluminium cold plate with its two connectors.">

What the picture shows: step 4 of that walkthrough, a screenshot of the page taken by headless Edge with nothing retouched; only the top bar, which names the Foundry resource of the test subscription, is cropped off. GPT-6.2 wrote the cold plate in the agent, and OpenCascade in the agent built the B-rep solid now in the viewport. The counter reads 11 preset scenarios because the page shows the thermal-management group, 11 of the 15 cards.

The walkthrough times are mostly the model's: the same seven steps took 170.9 s on the VM edition on 11 December 2026 with gpt-6-astra, so the two runs do not compare the platforms. What the hosted edition itself adds to a request was measured on 13 December 2026: 0.33 s at the median for a request the front relays to the agent, against one the front answers itself ([studio/hosted/README.md](studio/hosted/README.md)). Not run yet: removing a hosted-agent deployment with `infra/down.ps1`.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, step 1: 14 tests | Your machine, standard-library Python; measured with Python 3.13 on Windows 11 | under 1 second (run on 8 December 2026) | no Azure charge |
| Deployment with `infra/up.ps1`, step 2 | Your machine → Azure in `eastus2`: the studio installs on a `Standard_D4as_v6` VM with Ubuntu 24.04 | 14 min, from 15:08:49 to the start of the last step at 15:22:50; 604 s of it is the install on the VM, with 425 s and 73 s for the 15 Chinese and the 15 English reference solids | not computed: no list price recorded for `Standard_D4as_v6`; the model deployments bill per token only |
| Check with `infra/verify.ps1 -Full`, step 3 | Your machine → the studio's HTTPS address; one GPT-6 call, one live **Generate STEP**, one gpt-image picture | about 2 min ([Result 4](#result-4-automated-azure-deployment-verification-and-offline-checks)); in the output, the GPT-6 round trip took 2.1 s and the concept picture 13.6 s | not computed: the VM as in step 2, plus the tokens of these calls (not recorded) |
| GPT-6 writes a scenario's three.js page (Track A, as in step 4): the 30 answers in `studio/cache/`, recorded on 9–12 September 2026 | `gpt-6-astra` (2026-09-03) on Microsoft Foundry | 76.1 to 356.2 s per answer, median 149.8 s | not computed: 108,412 prompt and 159,193 completion tokens for the 30 answers; no token price recorded |
| Removal with `infra/down.ps1`, step 5 | Your machine → Azure | 4 min 23 s, from 15:27:17 to 15:31:40; the resource group was gone at 15:30:38 | not computed: the VM bills until its resource group is deleted |
| Deployment with `infra/up-hosted.ps1`, step 2b | Your machine → Azure in `swedencentral`, web front in `northeurope` | about 35 min the first time, summed from the first pass of each step on 14 December 2026: Azure resources 324.9 s, image builds 171.5 s (base), 699.3 s (data: the 15 Chinese and 15 English reference solids took 490 s and 153 s of it) and 51.3 s (code), agent 463 s (278 s of it installing `azure-ai-projects` into the virtual environment, 111.9 s until the version was active), web front and check 148.5 s; 7.6 min for a rerun with nothing to rebuild | not computed: the registry, the web front and each agent session bill from their creation; list prices per hour are in [studio/hosted/README.md](studio/hosted/README.md) |
| Check of the hosted-agent edition with `infra/verify.ps1 -Full`, step 3 | Your machine → the web front's HTTPS address → the agent | 80 s; GPT-6 call 1.9 s, live **Generate STEP** 36.4 s, concept picture 14.3 s | not computed: **Generate STEP** used 4,583 input and 1,731 output tokens; no token price is recorded |
| Browser walkthrough of the hosted-agent edition, as in step 4 | headless Edge → the web front → the agent → `gpt-6.2-astra` and `gpt-image-2.5-sunburst` | 178.4 s for the seven steps; the live cold plate 48.0 s, **Generate STEP** 41.2 s, **Photoreal render** 20.6 s | not computed: the live page used 2,862 input and 2,668 output tokens, **Generate STEP** 4,915 and 1,818; no token price is recorded |

Where these come from: the times of steps 2, 3 and 5 are from the `infra/up.ps1`, `infra/verify.ps1 -Full` and `infra/down.ps1` output of the 14 November 2026 run in `eastus2`, shown under [step 2](#2-deploy), [step 3](#3-check-it) and [step 5](#5-remove-it); each script names its receipt or report by its start time (`up-20261114-150849`, `verify-20261114-152251`, `down-20261114-152717`). The output of step 3 has no clock times, so its total is the figure of [Result 4](#result-4-automated-azure-deployment-verification-and-offline-checks). The answer times and token counts are the `latency_s` and `usage` fields of the 30 files in [`studio/cache/`](studio/cache/), and the offline-test time comes from running step 1 on 8 December 2026. Prices: the list prices read from the Azure Retail Prices API (Linux, pay-as-you-go, read 8 December 2026) do not include `Standard_D4as_v6`, and the repository records no VM or token price, so the cost column gives no amount. The VM bills from its creation (after 15:11:44) until its resource group is deleted (15:30:38), at most 19 min in the 14 November 2026 run. The figures leave out storage, network, the public IP address, idle time and the tokens of live calls in step 4. The three hosted-agent rows come from the receipts and the report that `infra/up-hosted.ps1` and `infra/verify.ps1` wrote on 14 December 2026 (`up-hosted-20261214-133614`, `verify-20261214-134403` and the three runs before them) and from the build runs of the registry. Those earlier runs stopped on defects that this version of the scripts fixes, so the first-time total is summed from the first pass of each step instead of read from one run.

## Steps

Run these steps in order to check your copy offline, deploy the studio into your subscription, verify it over HTTPS, and remove it when finished.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Your machine | Get the code, run the offline tests, sign in to Azure | `git clone ...`, `python -m unittest discover -s tests -v`, `az login` | — |
| 2 | Your machine → Azure | Create every resource, install the studio on a new VM | `./infra/up.ps1 -ResourceGroup <name> -Location <region>` | 14 min |
| 2b | Your machine → Azure | Or, instead of step 2: run the studio as a Foundry hosted agent behind a Container Apps web front | `./infra/up-hosted.ps1 -ResourceGroup <name> -Location <region>` | 35 min |
| 3 | Your machine | Check the deployment through its HTTPS address | `./infra/verify.ps1 -ResourceGroup <name> -Full` | 2 min |
| 4 | Browser | Sign in, open the recorded examples, make a live call | `https://thermal-<hash>.<region>.cloudapp.azure.com/`; step 2b: `https://thermal-studio-web.<suffix>.<region>.azurecontainerapps.io/` | — |
| 5 | Your machine | Remove everything | `./infra/down.ps1 -ResourceGroup <name>` | 4 min |
| 6 | Your machine, optional | Run the studio locally against the deployed models, for development | `python -m uvicorn app:app --env-file .env` | — |

Times vary with the region and the VM size; most of step 2 is the VM building the 15 reference STEP solids (`-SkipReferenceSolids` skips them). Most of step 2b is the same build inside the data image. A rerun rebuilds only the images whose inputs changed: the data image when `studio/static/`, `studio/cache/`, the reference scripts, `scenarios.py`, `cad_runner.py` or `pregen_cad.py` changed, otherwise only the code image (a 51.3 s build on 14 December 2026).

**Prerequisites.**

- An Azure subscription in which you can create resource groups and assign roles: Owner, or Contributor plus Role Based Access Control Administrator. The template gives the VM's identity a role on the model resource.
- Quota in the region: `gpt-6-astra` 100K tokens per minute (Global Standard or Data Zone Standard; `up.ps1` takes the one with free quota), `gpt-image-2.5-sunburst` 2 units (or pass `-SkipImageModel`, which turns Tracks C and D off), and 4 vCPUs for the VM. `up.ps1` checks all three before it creates anything.
- **Installed in context** uses the `web_search` tool on the GPT-6 deployment: it needs no quota, but Web IQ may add costs, and an administrator can turn the tool off for a subscription; the render then uses the card's own scene. The search was tested with gpt-6-astra and gpt-6.2-astra.
- The Azure CLI (tested with 2.92.0; Bicep is installed on first use), PowerShell 7.3 or later (tested with 7.7.0) and `ssh-keygen` from the OpenSSH client for the VM's key pair. Tested on Windows 11 (versions recorded in [`docs/TESTING.md` at commit `ebc1f61e`](https://github.com/david-xinyuwei/david-share/blob/ebc1f61e674ff61f618209369902da7c37691b15/Agents/Thermal-3D-Modeling-Studio/docs/TESTING.md#recorded-deployment)); the scripts use no Windows-only command, but macOS and Linux were not tested.
- Nothing else on your machine: the VM downloads the studio from this repository and builds everything itself.
- For step 2b instead: a region where Foundry hosted agents are offered (`up-hosted.ps1` checks its list and stops otherwise), `gpt-6.2-astra` quota (100K tokens per minute by default), and Python 3.10 or later on your machine: `infra/deploy_agent.py` creates the agent version with `azure-ai-projects`, installed into a virtual environment the script makes. No Docker: the images are built in Azure Container Registry. The same roles as for step 2.

### 1. Get the code, run the offline tests, and sign in

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Thermal-3D-Modeling-Studio
cd Agents/Thermal-3D-Modeling-Studio
python -m unittest discover -s tests -v
az login
az account set --subscription <subscription-id>   # replace with your subscription name or ID
```

Expected output of the offline tests (standard-library Python only, no Azure sign-in):

```text
test_bicep_template_enforces_entra_only_models_and_security (test_offline.InfraAndConfigTests...) ... ok
...
Ran 14 tests in 0.437s

OK
```

Expected after `az login`: `az account show -o table` shows the subscription you want to deploy into.

### 2. Deploy

```powershell
./infra/up.ps1 -ResourceGroup rg-thermal-studio -Location eastus2
```

Example output (region, quota, VM size, names, times and commit differ in your deployment; the subscription line is left out; `up.ps1` prints your machine's time, the indented lines from the VM are in UTC):

```text
[15:08:49] 1/5 preflight: Azure CLI, sign-in, model quota
   models offered in eastus2: gpt-6-astra 2026-09-03, gpt-image-2.5-sunburst 2026-09-08
   gpt-6-astra GlobalStandard in eastus2: 0 K tokens/min free, 100 needed
   gpt-6-astra DataZoneStandard in eastus2: 333 K tokens/min free, 100 needed
   gpt-image-2.5-sunburst GlobalStandard in eastus2: 2 free, 2 needed
   VM sizes offered to this subscription in eastus2 (about a minute)
   VM size Standard_D4as_v6, disk controller NVMe
[15:11:33] 2/5 resource group rg-thermal-studio
   created in eastus2
[15:11:44] 3/5 Azure resources (infra/main.bicep): AI resource and models, identity and role, network, VM
   thermal-vm at thermal-<hash>.eastus2.cloudapp.azure.com; models on https://thermal-ai-<hash>.openai.azure.com: gpt-6-astra (DataZoneStandard), gpt-image-2.5-sunburst
[15:12:31] 4/5 install on the VM through Run Command (infra/vm-install.sh): the longest step, silent until it ends
   [07:12:43] install log: /var/log/thermal-install.log
   [07:12:43] 1/7 waiting for the first-boot package jobs
   [07:12:44] 2/7 fetching Agents/Thermal-3D-Modeling-Studio/studio from https://github.com/david-xinyuwei/david-share.git at master
   [07:12:45]    commit <commit>
   [07:12:45] 3/7 host setup: packages, Python venv with pinned packages, nginx, certificate for thermal-<hash>.eastus2.cloudapp.azure.com
   [07:14:23]    Python 3.12.3, cadquery 2.8.0
   [07:14:23] 4/7 settings: /opt/thermal-3d-studio/.env
   [07:14:23] 5/7 code, three.js and the systemd service
   [07:14:27] 6/7 building the 15 reference STEP solids with OpenCascade (no model call)
   [07:21:25]    failed in the edge-break pass: nb_thermal; building them again without the edge break
   [07:21:32]    Chinese part names: done in 425 s
   [07:22:45]    English part names: done in 73 s
   [07:22:45] 7/7 restart and health checks
   [07:22:47] THERMAL_INSTALL=PASS commit=<commit> solids_zh=15 solids_en=15 no_edge_break=nb_thermal https_from_vm=200 seconds=604
[15:22:50] 5/5 HTTPS check from this machine: https://thermal-<hash>.eastus2.cloudapp.azure.com/healthz
   {"ok":true,"deployment":"gpt-6-astra","uptime_s":3}

Thermal 3D Modeling Studio is running
  Open      https://thermal-<hash>.eastus2.cloudapp.azure.com/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-studio/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-studio
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-studio
  The VM bills while it runs; the model deployments bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-studio/up-20261114-150849.json (PASS)
```

What it creates, all in the one resource group:

| Resource | Name | Why |
|---|---|---|
| Azure AI resource with two model deployments | `thermal-ai-<hash>`: `gpt-6-astra` (version 2026-09-03), `gpt-image-2.5-sunburst` (2026-09-08) | the models; Microsoft Entra sign-in only, local keys are disabled |
| User-assigned managed identity and its role | `thermal-vm-identity`, **Cognitive Services OpenAI User** on the AI resource | lets the VM call the models without a key |
| Network | `thermal-vnet`, `thermal-nsg` (inbound 443 and 80 only), `thermal-ip` with the DNS name `thermal-<hash>.<region>.cloudapp.azure.com` | HTTPS from anywhere; port 80 for the Let's Encrypt certificate and the redirect to HTTPS |
| VM | `thermal-vm`: Ubuntu 24.04, 4 vCPUs, 64 GB disk, Trusted Launch | runs nginx and the studio; the size is the first one the region offers you from `Standard_D4as_v5`, `Standard_D4s_v5`, `Standard_D4ads_v5`, `Standard_D4ds_v5`, `Standard_D4as_v6`, `Standard_D4ads_v6`, `Standard_D4s_v6`, `Standard_D4as_v4`, `Standard_D4s_v4` |

On the VM, Run Command runs [`infra/vm-install.sh`](infra/vm-install.sh) as root. It downloads `studio/` from this repository at `-RepoRef` (default `master`), runs `studio/deploy/bootstrap_vm.sh` (packages, the unprivileged `studio` user, a Python environment with the pinned packages, nginx and a Let's Encrypt certificate) and `studio/deploy/remote_install.sh` (the code, three.js and the systemd service), writes `/opt/thermal-3d-studio/.env` from the deployment outputs, and builds the 15 reference STEP solids in Chinese and English with no model call. OpenCascade 7.9.3 on Linux crashes in the edge-break pass of the notebook dual-fan module, with a segmentation fault at the same place every time; the install then builds that solid again without the edge break, so its edges stay sharp, and reports `no_edge_break=nb_thermal`. Its full log stays on the VM in `/var/log/thermal-install.log`.

`up.ps1` keeps its state in `~/.thermal-3d-studio/<resource group>/`, outside the repository: `outputs.json` (address and resource names), `portal-password.txt` (the generated sign-in password), the VM's SSH key pair and a receipt of each run. Run it again with the same resource group to update the VM to the current `-RepoRef`; the password and the solids are kept. A failed step stops with its reason; fix it and run the same command again.

| Parameter | Default | Use it to |
|---|---|---|
| `-Gpt6Capacity` | `100` | set the gpt-6-astra capacity in thousands of tokens per minute |
| `-SkipImageModel` | off | deploy no image model; Tracks C and D are then hidden |
| `-VmSize` | first size offered from the list above | pick a VM size yourself |
| `-PortalPassword` | generated | choose the sign-in password: `-PortalPassword (Read-Host -AsSecureString)` |
| `-AllowSshFrom` | none | open SSH (port 22) to one address, for example `203.0.113.7/32` |
| `-GrantDeployerAccess` | off | give your own account model access too, for step 6 |
| `-RepoUrl`, `-RepoRef` | this repository, `master` | install your own fork or branch |
| `-SkipReferenceSolids` | off | skip building the 15 reference solids |

### 2b. Or: deploy it as a Microsoft Foundry hosted agent

```powershell
./infra/up-hosted.ps1 -ResourceGroup rg-thermal-hosted-1214 -Location swedencentral
```

Example output of a rerun on 14 December 2026 (names, hashes and times differ in your deployment; the subscription line is left out). On a first run, step 4 builds the three images instead (`building thermal3d-data:... reference solids, Chinese part names: 15 in 490 s ... BUILD_DATA=PASS`) and step 5 creates the agent version; both appear in the [time table](#time-and-cost).

```text
[13:36:14] 1/6 preflight: Azure CLI, sign-in, region, model quota, Python
   models offered in swedencentral: gpt-6.2-astra 2026-11-17, gpt-image-2.5-sunburst 2026-09-08
   gpt-6.2-astra already deployed (GlobalStandard, 100K tokens/min): kept
   Python: python
[13:37:28] 2/6 resource group rg-thermal-hosted-1214
   exists in swedencentral: kept; the resources go to swedencentral
[13:37:36] 3/6 Azure resources (infra/hosted.bicep, first pass): Foundry resource, project and models, registry, identity, environment, roles
   thermal-ai-<hash>: gpt-6.2-astra (GlobalStandard), gpt-image-2.5-sunburst; project https://thermal-ai-<hash>.services.ai.azure.com/api/projects/studio; registry thermalacr<hash>.azurecr.io; web front region northeurope
[13:39:28] 4/6 images, built in the registry: dependencies, data (three.js and the reference solids are built here: up to 20 minutes the first time), code
   thermal3d-base:b-05f741816598 already in the registry: not built again
   thermal3d-data:d-80f95ff87c59 already in the registry: not built again
   thermal3d-studio:c-3c4f6ac7992a already in the registry: not built again
[13:40:47] 5/6 hosted agent thermal-3d-studio (infra/deploy_agent.py)
   13:41:20 version 1 already runs thermalacr<hash>.azurecr.io/thermal3d-studio:c-3c4f6ac7992a: kept
   version 1 active (unchanged)
[13:41:20] 6/6 web front (infra/hosted.bicep, second pass) and a check through its public address
   thermal-studio-web at https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io (northeurope)
   healthz: {"ok":true,"deployment":"gpt-6.2-astra","uptime_s":4}
   model call through the agent: {"ok":true,"deployment":"gpt-6.2-astra","endpoint_host":"thermal-ai-<hash>.openai.azure.com","actual_model":"gpt-6.2-astra-2026-11-17","latency_s":3.2}

Thermal 3D Modeling Studio is running as a Microsoft Foundry hosted agent
  Open      https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-hosted-1214/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-hosted-1214
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-hosted-1214
  The web front bills while it runs; each visitor's agent session bills while its compute runs (it stops after
  30 minutes without a request); the models bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-hosted-1214/up-hosted-20261214-133614.json (PASS)
```

What it creates, all in the one resource group:

| Resource | Name | Why |
|---|---|---|
| Microsoft Foundry resource, project and two model deployments | `thermal-ai-<hash>`, project `studio`: `gpt-6.2-astra` (version 2026-11-17), `gpt-image-2.5-sunburst` (2026-09-08) | the models, and the project the agent belongs to; Microsoft Entra sign-in only, local keys are disabled |
| Container registry | `thermalacr<hash>`, Basic, admin user off | the three images; the agent and the web front pull them with their identities |
| Hosted agent | `thermal-3d-studio` in the project `studio`: 4 vCPUs, 8 GiB, Invocations and Responses protocols | runs `studio/app.py` and OpenCascade; a new version is created only when the image or a setting changed |
| Container Apps environment and app | `thermal-env-<region>`, `thermal-studio-web`: 1 vCPU, 2 GiB, one replica, HTTPS only | the web front |
| User-assigned managed identity | `thermal-front-id` | the web front's identity |
| Role assignments | **AcrPull** on the registry for the web front, the project and the Foundry resource; **Foundry Agent Consumer** on the project for the web front; **Cognitive Services OpenAI User** on the Foundry resource for the agent; **Foundry User** on the Foundry resource for you | each part does its one job without a key |

The images are built by `az acr build` from three contexts the script stages: `thermal3d-base` (Python 3.12, the system libraries OpenCascade needs, the pinned packages), `thermal3d-data` (three.js, each file checked against its pinned SHA-256, the 30 recorded GPT-6 answers, and the 15 reference solids in Chinese and English, built inside the image) and `thermal3d-studio` (the code). Each tag is a hash of its context, so a rerun rebuilds only what changed. The full build logs go to the state directory.

`up-hosted.ps1` keeps its state in `~/.thermal-3d-studio/<resource group>/` like `up.ps1`: `outputs.json`, `portal-password.txt`, `session-secret.txt`, the build logs, the virtual environment for `deploy_agent.py` and a receipt of each run. Run it again with the same resource group to deploy the current code; the password is kept. Container Apps sometimes refuses a new environment in a region (`ManagedEnvironmentCapacityHeavyUsageError`; Sweden Central on 13 and 14 December 2026). The script then puts the web front in the next region of its list (`northeurope`, `westeurope`, `francecentral`, `uksouth`, `eastus2`, `eastasia`) and keeps that region for later runs. The front only relays requests, so the other region adds network time, not compute.

| Parameter | Default | Use it to |
|---|---|---|
| `-Location` | `swedencentral` | the region of the Foundry resource, the agent and the registry |
| `-FrontLocation` | `-Location`, then the list above | pick the web front's region yourself |
| `-GptModel`, `-GptModelVersion`, `-GptCapacity` | `gpt-6.2-astra`, `2026-11-17`, `100` | the GPT-6 deployment and its capacity in thousands of tokens per minute |
| `-SkipImageModel` | off | deploy no image model; renders and concept images are then off |
| `-AgentCpu` | `4` | the agent's vCPUs (`1`, `2`, `4` or `8`); memory is twice that in GiB |
| `-PortalPassword` | generated | choose the sign-in password: `-PortalPassword (Read-Host -AsSecureString)` |

### 3. Check it

```powershell
./infra/verify.ps1 -ResourceGroup rg-thermal-studio          # one 64-token GPT-6 reply, no other model output
./infra/verify.ps1 -ResourceGroup rg-thermal-studio -Full    # plus a live Generate STEP and one concept image
```

Example output of `-Full` (times, sizes and token counts differ on every run):

```text
PASS  healthz over HTTPS                 {"deployment":"gpt-6-astra","uptime_s":4}
PASS  HTTP redirects to HTTPS            {"status":308,"location":"https://thermal-<hash>.eastus2.cloudapp.azure.com/"}
PASS  wrong password is rejected         {"status":401}
PASS  sign in                            {"user":"studio","role":"visitor"}
PASS  15 scenarios                       {"scenarios":15}
PASS  pre-generated STEP solids (zh)     {"solids":15}
PASS  pre-generated STEP solids (en)     {"solids":15}
PASS  GPT-6 round trip (managed identity) {"deployment":"gpt-6-astra","actual_model":"gpt-6-astra-2026-09-03","latency_s":2.1}
PASS  Generate STEP live (GPT-6 + OCCT)  {"attempts":<n>,"latency_s":<s>,"occt_s":<s>,"solids":<n>,"faces":<n>,"mass_kg":"<kg>","step_bytes":<bytes>,"reasoning_effort":"low","prompt_tokens":<n>,"completion_tokens":<n>,"reasoning_tokens":<n>,"saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-live.step"}
PASS  concept image (gpt-image)          {"png_bytes":1408063,"latency_s":13.6,"model":"gpt-image-2.5-sunburst","saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-concept.png"}

10 of 10 checks passed; report: ~/.thermal-3d-studio/rg-thermal-studio/verify-20261114-152251.json
```

The checks go through the public HTTPS address: health, the redirect from HTTP, a wrong password refused, sign-in, the 15 scenarios, the pre-generated solid of every scenario in both languages, one GPT-6 call through the VM's managed identity and, with `-Full`, a live **Generate STEP** whose STEP file is downloaded and one gpt-image concept picture. The report `verify-<time>.json` goes next to the other state files; the exit code is 0 when every check passes. After step 2b the same command checks the web front's address: the GPT-6 call then runs in the agent with the agent's identity, **Generate STEP** runs OpenCascade in the agent, and Container Apps answers the HTTP request with status 301 instead of 308.

### 4. Use it

1. Open the address from `outputs.json` and sign in with the user `studio` and the password from `portal-password.txt`.
2. Pick a scenario card. The badge says **Pre-generated example**, then **Pre-generated B-rep solid (matches STEP)** once the reference solid is on screen, and the source bar says "Current model: saved example (no GPT-6 call this time)": a recorded GPT-6 answer and the reference STEP solid open with no model call.
3. Click **Call GPT-6 live**. The source bar switches to the live request ID once the answer arrives. The wait depends on the reasoning effort chosen in the page: `low` (the default, from `.env.example`), `medium`, `high` or `xhigh`, the values gpt-6-astra accepts; it does not support `none`. If a deployment refuses the chosen value, the studio sends the next higher value it accepts, and the source bar shows the value applied. A live page takes a few minutes.
4. Click **Generate STEP**. The **CAD solid** tab shows the attempts, the OCCT time and the B-rep metrics, with downloads for STEP, STL and the CadQuery script.
5. On the **Render** tab, pick a **Style** and click **Photoreal render**. For **Installed in context** the progress line first reads “Searching the web for where this kind of part is really installed (Responses API · web_search)…” and then shows the scene found and its sources; **Show prompt** shows them again below the prompt sent to gpt-image-2.5.

The VM bills while it runs. `az vm deallocate -g <resource group> -n thermal-vm` stops the billing for its compute and `az vm start` brings it back with the same address; the studio starts by itself. The model deployments bill per token, so an idle studio costs nothing on the model side. After step 2b there is no VM: the web front bills while it runs, and each visitor's agent session bills while its compute runs; that compute stops 30 minutes after the session's last request and starts again with the next one.

### 5. Remove it

```powershell
./infra/down.ps1 -ResourceGroup rg-thermal-studio
```

It asks you to type the resource group name (`-Yes` skips the question), deletes the group, purges the soft-deleted AI resource so that its name and quota are free again, checks that nothing is left, and deletes the password, the session secret and the key pair from the state directory. It is written to remove a step 2b deployment the same way; that removal has not been run yet (14 December 2026). Example output (with `-Yes`):

```text
deleting resource group rg-thermal-studio (several minutes)
[15:30:38] resource group deleted: rg-thermal-studio
[15:31:26] AI resource purged: thermal-ai-<hash> (eastus2)
[15:31:40] nothing left: group rg-thermal-studio gone, no soft-deleted AI resource of it
receipt: ~/.thermal-3d-studio/rg-thermal-studio/down-20261114-152717.json (PASS)
```

### 6. Optional: run the studio on your own machine

For development against the models deployed in step 2. Run `up.ps1` once with `-GrantDeployerAccess` first: it gives your own account the **Cognitive Services OpenAI User** role on the AI resource.

You need Python 3.11 or 3.12 and about 1.4 GB of disk for the virtual environment. CadQuery's kernel package `cadquery-ocp` 7.9.3.1.1 has wheels for Windows x64, macOS (Intel and Apple silicon) and Linux (x64 and Arm64); on Windows on Arm, use the x64 Python, which runs under emulation. Tested with x64 Python 3.11.9 on Windows 11 on Arm; the VM uses the Python 3.12 of Ubuntu 24.04.

```powershell
cd studio
py -3.11 -m venv .venv                      # Linux/macOS: python3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1                # Linux/macOS: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -c deploy/constraints.txt
python ../tools/vendor_three.py             # three.js r160, checked against pinned hashes
python pregen_cad.py                        # the 15 reference solids, no model call
python pregen_cad.py --lang en              # the same solids with English part names
$o = Get-Content ~/.thermal-3d-studio/rg-thermal-studio/outputs.json | ConvertFrom-Json
(Get-Content .env.example) -replace '^AOAI_ENDPOINT=.*', "AOAI_ENDPOINT=$($o.aiEndpoint)" `
  -replace '^AOAI_IMAGE_DEPLOYMENT=.*', "AOAI_IMAGE_DEPLOYMENT=$($o.imageDeployment)" | Set-Content .env
# edit .env: PORTAL_PASSWORD and PORTAL_SESSION_SECRET
python -m uvicorn app:app --host 127.0.0.1 --port 3005 --env-file .env
```

Expected: pip ends with `Successfully installed ... cadquery-2.8.0 ... fastapi-0.141.1 ...`; `three.js 0.160.0: 15/15 files verified in ...`; one `[<id>] OK` line per scenario and `done. failed: none` from each build; then `Uvicorn running on http://127.0.0.1:3005`. On Linux the first build meets the crash of step 2 for `nb_thermal`; build that one with the edge break off (`CAD_EDGE_FINISH=0 python pregen_cad.py nb_thermal`) before the English build. Open `http://127.0.0.1:3005` and use it as in step 4. Without `AZURE_CLIENT_ID` the backend takes its Entra token from your `az login`. `.env` stays out of Git; the browser never receives it. The tests, and what each of them checks, are in [docs/TESTING.md](docs/TESTING.md).

### If a step stops

| You see | Do |
|---|---|
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.` (`infra/up.ps1`) | Sign in with `az login`, select the target subscription with `az account set --subscription <subscription-id>`, and rerun `infra/up.ps1`. |
| `Model <name> version <ver> is not offered in <region>.` (`infra/up.ps1`) | Pick another `-Location` where that model version is offered; for the image model you can also pass `-ImageModel` / `-ImageModelVersion` or `-SkipImageModel` (Tracks C and D off). |
| `No free gpt-6-astra quota for 100 K tokens/min in <region>` or `No free gpt-image-2.5-sunburst quota in <region>` (`infra/up.ps1`) | Lower `-Gpt6Capacity`, pick another `-Location`, or request quota; for the image model pass `-SkipImageModel` or lower `-ImageCapacity`. |
| `None of these VM sizes is offered to this subscription in <region>` (`infra/up.ps1`) | Run `az vm list-skus -l <region> -o table`, pick a 4-vCPU x64 size offered to your subscription, and pass it with `-VmSize`, or choose another `-Location`. |
| `ssh-keygen not found: install the OpenSSH client or pass -SshPublicKeyPath` (`infra/up.ps1`) | Install the OpenSSH client so `ssh-keygen` is on `PATH`, or pass an existing public key file with `-SshPublicKeyPath`. |
| `The password needs 12-128 characters from A-Z a-z 0-9 . _ ~ @ % + = , -` (`infra/up.ps1`) | Pass a `-PortalPassword` within 12–128 characters from that set, or omit `-PortalPassword` to let `up.ps1` generate one. |
| `the install on the VM did not finish` or `THERMAL_INSTALL=FAIL` (`infra/up.ps1`, `infra/vm-install.sh`) | Inspect `/var/log/thermal-install.log` on the VM (open SSH with `-AllowSshFrom <your-ip>/32` if needed), fix the failing step, and rerun the same `up.ps1` command; the saved password and built solids are kept. |
| `failed in the edge-break pass: nb_thermal` (`infra/vm-install.sh`) | Known Linux OpenCascade 7.9.3 crash; `vm-install.sh` automatically rebuilds `nb_thermal` with `CAD_EDGE_FINISH=0`. For a local Linux build in step 6, run `CAD_EDGE_FINISH=0 python pregen_cad.py nb_thermal` before `pregen_cad.py --lang en`. |
| `No .../outputs.json: run infra/up.ps1 -ResourceGroup <name> first.` (`infra/verify.ps1`) | Run `infra/up.ps1` on this machine first, or pass `-StateDir` pointing to the directory that holds `outputs.json` and `portal-password.txt`. |
| `Hosted agents are not offered in <region>. Pick -Location from: ...` (`infra/up-hosted.ps1`) | Pick a `-Location` from the list in the message. |
| `Python 3.10 or later not found (python3, python or py -3)` (`infra/up-hosted.ps1`) | Install Python 3.10 or later and run the same command again. |
| `az acr build <image> failed (exit 1); full log: <file>` (`infra/up-hosted.ps1`) | Open the log: its last lines name the Dockerfile step that failed. Run the same command again; images already built are kept. |
| `ManagedEnvironmentCapacityHeavyUsageError` after every region of the list (`infra/up-hosted.ps1`) | Pass `-FrontLocation <region>` with a region where Container Apps can create an environment now, or run again later. |
| `the agent's model call did not succeed within 10 minutes` (`infra/up-hosted.ps1`) | A role assignment can take longer to apply: run the same command again. If it persists, check that the agent's identity holds **Cognitive Services OpenAI User** on the Foundry resource. |
| `still present: group=..., soft-deleted AI resources=...` (`infra/down.ps1`) | Rerun `./infra/down.ps1 -ResourceGroup <name>`, or purge the soft-deleted AI account with `az cognitiveservices account purge` so its name and quota are released. |
