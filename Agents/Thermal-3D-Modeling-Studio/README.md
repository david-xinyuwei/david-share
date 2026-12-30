# Thermal 3D Modeling Studio: Azure OpenAI GPT-6.3 Astra Writes the Model Code, OpenCascade Builds the STEP

[![Model](https://img.shields.io/badge/model-GPT--6.3%20Astra%202026--12--11-0078D4)](#purpose)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20one%20script-0078D4)](#steps)
[![CAD kernel](https://img.shields.io/badge/CAD-CadQuery%202.8%20%C2%B7%20OpenCascade-0078D4)](#terms-used-on-this-page)
[![Scenarios](https://img.shields.io/badge/scenarios-20%20%C2%B7%20English%20%2B%20Chinese-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-15%20repo%20%2B%20104%20Python%20%2B%2043%20Node-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

To let thermal-management engineers see a part before they open SolidWorks, we built a 3D modeling studio. The engineer gives it one sentence or a 2D drawing, and GPT-6.3 Astra in Microsoft Foundry, the newest Astra model among the [Azure OpenAI reasoning models](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/reasoning), writes the modeling code. Minutes later the browser shows a 3D model to turn around and cut open, and the studio can build a STEP solid whose volume and mass are computed exactly.

To change the part, the engineer just says so, for example "make the channels 8 instead of 6", and the model edits the previous version. Scripts in this repository deploy the studio in two ways: on an Azure VM, or as a Microsoft Foundry [hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#hosted-agents), a containerized agent application that runs on Agent Service.

<img src="images/official-blog-gpt-6-3-astra.jpg" width="900" alt="Cover picture of the Microsoft Foundry Blog post of 15 December 2026: GPT-6.3 Astra, Available now in Microsoft Foundry, with the Microsoft logo, on a night sky.">

[GPT-6.3 Astra is broadly available in Microsoft Foundry](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/gpt-6-3-astra-is-broadly-available-in-microsoft-foundry/4582566), Microsoft Foundry Blog, 15 December 2026, the post's cover picture. The post calls the model "stronger at coding, engineering and professional analysis" and lists engineering design among its uses: "turn 3D models into 2D technical drawings, and refine designs from simulation results". This studio goes the other way, from a sentence or a drawing to a 3D model and a STEP solid.

**The problem.** A thermal-management engineer often starts a new part from one sentence or a 2D drawing: "a 320 × 180 × 12 mm aluminium cold plate with six S-shaped channels", an electronic expansion valve body, a manifold module with pumps and valves. Before anyone opens SolidWorks, the team wants to turn the idea around, check its mass and heat-transfer area, compare two versions and show it in a review. Text-to-image and text-to-mesh models return a picture or a mesh with no dimensions, no mass and no STEP file.

This studio asks **GPT-6.3 Astra** on Microsoft Foundry to write code instead of pixels. In **Track A** it writes a complete three.js page that the browser renders as an interactive concept model. In **Track B** it writes a CadQuery script that the **OpenCascade** kernel turns into a STEP solid whose volume and mass are computed exactly. After each result the model checks it once more and repairs clear faults in the same task, so the engineer does not have to ask for the repair ([Result 7](#result-7-the-self-check)). Image models only make presentation pictures (Tracks C and D).

The repository deploys the studio for you. One script, `infra/up.ps1`, creates the Azure resources (the model deployments, a managed identity with its role, the network and an Ubuntu VM), installs the studio on the VM and serves it over HTTPS; `infra/verify.ps1` checks it from the outside and `infra/down.ps1` removes everything ([Steps](#steps)). A second script, `infra/up-hosted.ps1`, deploys the same studio without a VM: as a Microsoft Foundry hosted agent behind a web front on Azure Container Apps ([step 2b](#2b-or-deploy-it-as-a-microsoft-foundry-hosted-agent)); the same `verify.ps1` and `down.ps1` check and remove it.

This repository answers seven questions:

1. Can **GPT-6.3 Astra** generate an interactive three.js concept model, and can **OpenCascade** (via CadQuery) turn the same part into an exact STEP solid with matching renders?
2. Does the studio cover multiple engineering parts out of the box without requiring a live model call first?
3. Can engineers inspect internal channels and individual components directly on the B-rep solid in the browser?
4. Can one script deploy the studio on Azure, verify every path over HTTPS, and tear everything down cleanly?
5. Can a render show the part where such parts are really installed, found by a web search rather than a scene written by hand?
6. Can the same studio run as a Microsoft Foundry hosted agent, with no VM, and pass the same checks?
7. When a live result comes out wrong, does the studio notice and repair it by itself?

The answers are under [Results](#results). To deploy, verify and remove the studio in your own subscription, follow the [Steps](#steps). What each test layer checks is in [docs/TESTING.md](docs/TESTING.md), and third-party licenses and image origins are in [NOTICE.md](NOTICE.md).

| Deliverable | Where | Use it to |
|---|---|---|
| Deployment automation | `infra/`: `main.bicep`, `up.ps1`, `verify.ps1`, `down.ps1`, `vm-install.sh` | create every Azure resource and the VM, install the studio and serve it over HTTPS, check it from outside, remove it |
| Hosted-agent edition | `infra/`: `hosted.bicep`, `up-hosted.ps1`, `deploy_agent.py`; `studio/hosted/` | run the same studio as a Microsoft Foundry hosted agent behind an Azure Container Apps web front, with no VM; [studio/hosted/README.md](studio/hosted/README.md) explains the two parts and what was measured |
| The studio | `studio/`: FastAPI backend, browser front end | the application itself; 20 scenario cards in three groups (thermal components, notebook and electronics manufacturing, general products), English and Chinese UI |
| Prompts, output contracts and check rules | `studio/scenarios.py`; `CAD_PROMPT`, `CHECK_RULES` and `SOLID_RULES` in `studio/app.py` | see exactly what GPT-6.3 is told: four marked blocks for the three.js page, `PARTS` / `MATERIALS` for the CadQuery script, and what counts as a fault in the self-check |
| CAD runner | `studio/cad_runner.py` | run model-written CadQuery safely: allow-list check, separate process, STEP / STL / GLB export, automatic edge break, measurements for the self-check |
| 40 saved 3D pages | `studio/cache/` | open every scenario instantly without calling Azure: the 20 pages GPT-6.3 wrote in Chinese, and the same 20 pages with their words translated into English |
| 20 saved CadQuery scripts in both languages | `studio/cad_saved/`, `studio/cad_saved_en/` | build the STEP solids of the saved examples with no model call; the scripts are what GPT-6.3 wrote, and the `.json` next to each Chinese script records its effort, attempts, time and tokens |
| 16 reference scripts in both languages, 15 of them hand-written | `studio/cad_examples/`, `studio/cad_examples_en/` | build a reference solid instead of the saved one (`pregen_cad.py --reference`); `coldplate.py` is also the worked example inside the model's prompt; `nb_drawing2d.py` is an earlier answer of GPT-6.2, not hand-written |
| VM setup scripts | `studio/deploy/` | the host setup and install scripts, nginx and systemd files that `infra/vm-install.sh` runs on the VM; `deploy.ps1` pushes a local working copy to an existing VM over SSH |
| Tests | `tests/test_offline.py`, `studio/tests/` | check your copy offline; [docs/TESTING.md](docs/TESTING.md) says what each test layer checks |

Seven things to know before you start (including what the studio is not):

- Both editions were deployed and checked on 26 December 2026 with `gpt-6.3-astra` (`2026-12-11`): the VM edition in `eastus2`, the hosted-agent edition in `swedencentral` with its web front in `northeurope`. The image model was `gpt-image-2.5-flare`, because the test subscription had no free quota for the default `gpt-image-2.5-sunburst`. Versions: CadQuery `2.8.0` (`cadquery-ocp` `7.9.3.1.1`), Azure CLI `2.91.0` and PowerShell `7.7.0` on Windows 11; `infra/*.ps1` were not tested on macOS or Linux. The 20 saved examples were made by GPT-6.3 Astra at reasoning effort `xhigh` on 24 to 26 December 2026.
- The metrics GPT-6.3 prints next to a Track A model are its own estimates. Track B computes volume, mass, bounding box and surface area exactly, but of a solid that GPT-6.3 built from a description: a concept part with no tolerances or drawings, not a checked design.
- In the 20 saved examples, GPT-6.3 wrote the code of every page and every CadQuery script. It did not write three things: the car body and laptop shells that five of the pages load from `studio/static/assets/`, the material and lighting library `studio/static/studio-kit.js` that all pages use, and the small chamfers on the sharp edges of the solids, which the CAD runner adds. The prompt behind every STEP also contains one hand-written script, `studio/cad_examples/coldplate.py`, as a worked example. So judge what the model does from nothing on the mountain bike, the drone or a part of your own, not on the cold plate.
- The self-check is a second look by the same model, helped by measurements of the CAD kernel. It is there to catch a result that is plainly wrong; it does not check dimensions against a drawing, strength or whether the part can be made.
- gpt-image pictures are illustrations; the model may change proportions and details. The engineering render of Track C is the picture that lines up with the STEP.
- **Installed in context** places the part where a web search says such parts are really installed, but the image model still draws the scene: the surroundings show where the part goes, not a specific product. The page lists the search sources under the prompt.
- A live call takes minutes and costs tokens. The VM bills while it runs; in the hosted-agent edition the web front bills while it runs and each visitor's agent session while its compute runs. Browsing the 20 saved examples calls no model.

| Responsibility | Microsoft Foundry | This repository | You |
|---|---|---|---|
| Models | runs GPT-6.3 Astra through the Responses API (its web search tool included), gpt-image-2.5 and, optionally, MAI-Image-2.6 and MAI-Image-2.7 | the prompts, output contracts and check rules; `infra/main.bicep` or `infra/hosted.bicep` creates the model deployments | the quota; you pay for the tokens |
| Running the studio | runs the hosted agent's container, one sandbox per signed-in browser (hosted-agent edition) | app, CAD runner, the deployment that creates the VM and installs the studio, or builds the images and creates the hosted agent and its web front | an Azure subscription in which you can create resources and assign roles; you pay for the VM, or for the web front and the agent sessions, while they run |
| Engineering decisions | — | exact B-rep metrics of each generated solid; the self-check for plainly wrong results | design review, tolerances, release |

<img src="images/architecture-en.png" width="900" alt="Architecture: four tracks across browser, Azure VM and Microsoft Foundry. Track A: the browser runs the three.js page GPT-6.3 wrote; the backend builds the prompt and streams GPT-6.3 Astra's answer; the model then looks at the finished scene and fixes clear faults. Track B: the CAD runner checks and runs GPT-6.3's CadQuery script with OpenCascade, measures the solid and returns STEP; the model fixes errors and checked faults, up to 3 versions. Track C: gpt-image-2.5 redraws a snapshot, while the engineering renderer draws the STEP mesh with no model. Track D: concept images from gpt-image-2.5 or MAI-Image-2.6. Model calls use the VM's managed identity.">

What the figure shows: the four tracks, which code is ours, and which model each track calls; `infra/up.ps1` creates the VM and the Foundry side of it. It is an original explanatory diagram. Not drawn: the web search that runs before an **Installed in context** render (item 3 below).

### How a request moves

1. **Track A, 3D model.** The browser posts the conversation to `/api/generate`. The backend adds the system prompt (output contract plus modeling rules for the scenario) and streams GPT-6.3 Astra's answer back over SSE. GPT-6.3 writes four marked blocks: `<<<SUMMARY>>>`, a complete three.js page in `<<<HTML>>>`, the metrics as JSON in `<<<METRICS>>>`, and three follow-up ideas. When the HTML block closes, the browser starts rendering it in a sandboxed iframe while the metrics are still streaming. The last three model answers stay in the conversation, so "make the channels 8 instead of 6" edits the previous version. If the service breaks an answer off halfway, the backend asks again once in the same request, and the page says so. **Self-check:** once the scene is drawn, the page sends a picture of it to `/api/selfcheck`, where the same model looks at it twice, independently, at reasoning effort `low`. A fault counts only when both looks report one; the page then takes a second picture 4 s later, so that a picture taken too early starts no repair. Faults that remain go back to GPT-6.3 as the next message, at most 2 times, and the version with the fewest faults stays on screen.
2. **Track B, CAD solid.** **Generate STEP** sends the same part to `/api/cad`: your request with its drawing, GPT-6.3's summary, the scene code of the three.js page and points sampled from its surface. GPT-6.3 writes a CadQuery script along the axes of that scene, with 2 to 12 named parts for a component and 12 to 30 for a system. `cad_runner.py` parses it and rejects anything outside an allow-list (only `cadquery`, `math` and a few standard modules; no `open`, `exec` or exporters), runs it in a separate Python process without the server's Azure settings, breaks sharp edges with R0.3–1.2 mm fillets, and exports `model.step` (an assembly with part names), `model.stl`, `model.glb` and `parts.json`. OpenCascade computes volume, mass, bounding box and surface area from the exact solid. If the script fails, the error goes back to GPT-6.3. **Self-check:** when it runs, the server first compares the solid with the points from the page; one that fits them only as a mirror image goes back to GPT-6.3. Then the kernel tests that every body is valid and closed and measures which parts touch no other part; the model compares these facts, the parts list and the overall size with your request, again in two looks. An invalid body or a confirmed fault goes back to GPT-6.3 like an error. Errors, faults and answers the service broke off share 3 attempts.
3. **Track C, images.** **Photoreal render** sends a WebGL snapshot of the 3D view to gpt-image-2.5 (`images.edit`) in the **Style** picked next to it: **Studio product shot**, **Trade-show lighting**, **Exploded-view poster**, **Section illustration** or **Installed in context**. For **Section illustration** the snapshot is taken with the solid already cut open. On a card that shows no physical part (APS scheduling) the styles that need one are greyed out. For **Installed in context** the backend first asks the GPT-6.3 deployment where such a part is really installed, through the Responses API with the `web_search` tool; the short scene it returns goes into the image prompt, and the page shows the scene and its sources. A card can limit where the search looks (`web_search` in `studio/scenarios.py`); if the search fails, the card's own scene is used. With `MAI_RENDER_MODEL` set, an **MAI render** tab sends the same snapshot to MAI-Image-2.7. The engineering render instead draws the STEP's mesh with three.js, from the same camera as the STEP outline, so the two coincide; no image model is involved.
4. **Track D, concept image.** Before any 3D exists, a sentence becomes a concept picture (gpt-image-2.5, or MAI-Image-2.6 which can search the web first); **Build 3D from this image** attaches it to a Track A request.
5. **Proposal.** **Proposal (.docx)** assembles the request, screenshots, metrics and STEP data with python-docx, plus one GPT-6.3 call that writes the key points, risks and next steps.
6. **Sign-in and keys.** Visitors sign in to the studio; every model call uses the server's connection. On the VM the backend gets a Microsoft Entra token with its managed identity, in the hosted agent with the agent's own identity, locally with `az login`; the browser never receives a key or token.

`SELF_CHECK=0` in the server's `.env` turns both self-checks off.

### Two editions: a VM or a Microsoft Foundry hosted agent

Both editions run the same `studio/` code and show the same page. They differ in where the backend runs and how the browser reaches it.

| Edition | VM: `infra/up.ps1` (step 2) | Microsoft Foundry hosted agent: `infra/up-hosted.ps1` (step 2b) |
|---|---|---|
| Where `studio/app.py` runs | under systemd on an Ubuntu 24.04 VM, behind nginx | in a container that Microsoft Foundry Agent Service runs as a hosted agent: one sandbox (4 vCPUs, 8 GiB) per signed-in browser |
| What the browser opens | the VM's HTTPS address | a web front on Azure Container Apps: it serves the page, the sign-in and the saved examples, and relays every live request to the agent |
| Identity of the model calls | the VM's managed identity | the agent's own identity; the web front's identity may only call the agent |
| Files a live run writes (STEP, renders) | the VM's disk | the session's storage |
| How the code gets there | the VM downloads `studio/` from this repository and builds the STEP solids of the 20 saved examples | three images built in your Azure Container Registry: dependencies, data (three.js and the STEP solids of the 20 saved examples), code |
| What bills while nobody uses it | the VM | the web front's one replica; an agent session stops its compute 30 minutes after its last request |

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS, sign-in cookie"| F["Web front<br/>Azure Container Apps<br/>studio/hosted/front_main.py"]
    F -->|"POST invocations, Entra token<br/>role Foundry Agent Consumer<br/>one session per signed-in browser"| A["Hosted agent thermal-3d-studio<br/>Microsoft Foundry Agent Service<br/>studio/hosted/agent_main.py runs studio/app.py"]
    A -->|"Entra token of the agent's identity<br/>role Cognitive Services OpenAI User"| M["Model deployments<br/>gpt-6.3-astra, gpt-image-2.5-sunburst"]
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
| Reasoning effort | how long GPT-6.3 thinks before it answers: `low`, `medium`, `high` or `xhigh` for gpt-6.3-astra. `.env.example` sets `low` as the server default; the selector next to the send button changes it per request. The saved examples were made at `xhigh` |
| Saved example | a scenario's 3D page and STEP solid that GPT-6.3 made earlier and that ship with the studio; opening one calls no model |
| Self-check | the studio's own look at a live result before the visitor has to judge it: the same model, at effort `low`, looks for plain faults twice, and a fault both looks report is repaired in the same task |
| SSE (server-sent events) | the stream that carries tokens, progress and heartbeats from the backend to the browser |
| Bicep | Azure's language for declaring resources; `infra/main.bicep` lists every resource the studio needs |
| Managed identity | an identity Azure gives the VM. The studio exchanges it for Microsoft Entra tokens to call the models, so no key is stored anywhere |
| Run Command | runs a script inside a VM through Azure's control plane; `up.ps1` installs the studio with it, so no SSH connection is needed |
| Hosted agent | a container image that Microsoft Foundry Agent Service runs for you; each session gets its own sandbox and storage, and callers reach it through the Foundry project's endpoint with a Microsoft Entra token |
| Invocations protocol | the hosted agent's protocol for plain HTTP requests: the caller posts a body to the agent's `invocations` endpoint and gets the answer back as it is, a stream included |
| Azure Container Apps | Azure's serverless container service; the hosted-agent edition's web front runs there |

## Results

Seven results:

1. [Four-track output and narrated walkthroughs](#result-1-four-track-output-and-narrated-walkthroughs): the integrated thermal-management module through all four tracks (a STEP solid of 6 parts with 202 bodies; its plate heat exchanger has 20 plates and 2 end plates), and two narrated English videos.
2. [More scenarios](#result-2-more-scenarios): 20 scenarios in three groups; for each one a 3D page and a CadQuery script written by GPT-6.3, saved in Chinese and English.
3. [Working with the solid](#result-3-working-with-the-solid): section planes and part isolation run on the GLB mesh exported from the STEP solid of the 320 × 180 × 12 mm EV battery cold plate.
4. [Automated Azure deployment, verification and offline checks](#result-4-automated-azure-deployment-verification-and-offline-checks): `infra/up.ps1` takes about 18 min for a new VM, and `infra/verify.ps1 -Full` then passed 10 of 10 HTTPS checks; 15 repository offline tests, 104 Python unit tests and 43 Node front-end tests pass.
5. [Render styles and the installed scene](#result-5-render-styles-and-the-installed-scene): the electronic expansion valve in 4 of the 5 render styles; for the installed scene a web search found where such a valve is installed and cited 6 documents.
6. [The studio as a Microsoft Foundry hosted agent](#result-6-the-studio-as-a-microsoft-foundry-hosted-agent): deployed by `infra/up-hosted.ps1` with no VM; through the web front, `infra/verify.ps1 -Full` passed 10 of 10 checks and a seven-step browser walkthrough passed 7 of 7 steps.
7. [The self-check](#result-7-the-self-check): it reported 98 of 120 faults planted for a test and raised 1 false alarm on 40 good results; a real cold plate with one channel instead of six was repaired before it was delivered.

Where they come from: the 20 pages in [`studio/cache/`](studio/cache/) and the 20 scripts in [`studio/cad_saved/`](studio/cad_saved/) were written by `gpt-6.3-astra` (`2026-12-11`) at reasoning effort `xhigh` on 24 to 26 December 2026, 9 of the scripts on 26 December for the reason given in [Result 7](#result-7-the-self-check); the English versions are the same pages and scripts with their words translated by the model, code and numbers unchanged. The screenshots, renders and the architecture figure are in [`images/`](images/) (origins and third-party licenses in [`NOTICE.md`](NOTICE.md)). The deployment, check and self-check figures come from the runs of 26 December 2026 on the two deployments made by [`infra/`](infra/). The SHA-256 values that pin three.js r160 are in [`tools/vendor_three.py`](tools/vendor_three.py), and every test layer is described in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Four-track output and narrated walkthroughs

The integrated thermal-management module, one of the 20 scenarios, as the studio shows it. The screenshots were taken from the saved example with no model call; the gpt-image picture comes from one call through the studio's render path. None of them is retouched.

| Track A: the three.js page GPT-6.3 wrote (saved example) | Track B: the STEP solid from the script GPT-6.3 wrote, quad view |
|---|---|
| <img src="images/track-a-concept-en.jpg" width="440" alt="Studio in English with the integrated thermal-management module opened from its saved example. The source bar reads 'Current model: saved example (no GPT-6.3 call this time)'; the viewport shows the three.js concept model GPT-6.3 wrote: a dark manifold carrying a plate heat exchanger, a valve, a pump and two quick connectors. The model's own panel lists the mass of each part and has the buttons Section View, Exploded View and Auto-Rotate."> | <img src="images/track-b-brep-quad-en.jpg" width="440" alt="The same scenario with the STEP solid in the quad view: top, perspective, front and right. The badge reads 'Pre-generated B-rep solid (matches STEP)'; the outliner lists the plastic manifold, five-way electronic water valve, electronic water pump, plate heat exchanger and the supply and return quick-connect fittings; the overall size is 298 × 150 × 196 mm."> |

| Track C: gpt-image-2.5 redraws a 3D snapshot (illustration) | Track C: engineering render of the STEP mesh, STEP outline and edges in cyan |
|---|---|
| <img src="images/module-gpt-image-render.jpg" width="440" alt="gpt-image-2.5 picture of the integrated module: a photo-style studio shot of a black manifold with two quick connectors on its side, carrying a stainless plate heat exchanger, a ribbed aluminium valve and, behind it, a taller ribbed aluminium pump with an outlet port. The image model redrew it from a 3D snapshot; an illustration, not geometry."> | <img src="images/module-engineering-render-step-lines.jpg" width="440" alt="Engineering render of the integrated module drawn from its STEP mesh on a light studio backdrop, with the STEP outline and edges in cyan lying on the part."> |

**What to look at.** The top row shows one part twice. On the left is the page GPT-6.3 wrote: its shapes and the metrics it prints are the model's own. On the right is the exact solid built from the CadQuery script GPT-6.3 wrote, measured by OpenCascade. In the bottom row, gpt-image-2.5 turns a snapshot of the 3D view into a photograph-like picture, but the model redraws the part, so details can differ from the STEP. The engineering render is drawn from the STEP's own mesh, which is why the cyan STEP outline lies on it.

**Videos.** Two narrated walkthroughs in English, recorded in November 2026 with GPT-6 Astra (`2026-09-03`), before the self-check and the present examples existed. The workflow and the buttons are the same; the parts and the times in the videos are not those of this page. Both are edited screen recordings of the studio with narration and captions added.

*Saved examples.* The architecture, then saved pages and pre-generated STEP solids opened with no model call: the electronic expansion valve as the three.js page and its code, its solid cut by a section, the gpt-image render with the STEP outline laid over it next to the engineering render, the cost comparison for the four-way valve, and a drawing rebuilt in 3D. The architecture figure is cut in between the recordings.

https://github.com/user-attachments/assets/66148365-f3aa-44a7-a129-cef898e68cb3

*Live generation.* One request sent live to the studio on its Azure VM: a variant of the EV battery cold plate. The model streams the three.js page, **Generate STEP** has it write the CadQuery script that OpenCascade builds, and **Photoreal render** calls gpt-image-2.5. The waits are shown in real time, uncut. It is a demonstration, not a measurement.

https://github.com/user-attachments/assets/7ee81aaa-a5f8-46e3-aae7-0410739226ed

### Result 2: More scenarios

Eight of the other scenarios. On the left is the page GPT-6.3 wrote for the scenario card, shown as written: the scene, the panel of figures and the buttons are the model's own. On the right is the STEP solid from the script GPT-6.3 wrote, in the studio's viewport. All 20 open in the studio once it is deployed.

| Scenario | Track A: the page GPT-6.3 wrote (saved example) | Track B: the STEP solid from the script GPT-6.3 wrote |
|---|---|---|
| EV Battery Cold Plate | <img src="images/gallery-coldplate-gpt6-en.jpg" width="360" alt="EV Battery Cold Plate: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-coldplate-brep-en.jpg" width="360" alt="EV Battery Cold Plate: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |
| Electronic Expansion Valve Body | <img src="images/gallery-exv-gpt6-en.jpg" width="360" alt="Electronic Expansion Valve Body: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-exv-brep-en.jpg" width="360" alt="Electronic Expansion Valve Body: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |
| Micro-channel Heat Exchanger | <img src="images/gallery-mchx-gpt6-en.jpg" width="360" alt="Micro-channel Heat Exchanger: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-mchx-brep-en.jpg" width="360" alt="Micro-channel Heat Exchanger: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |
| AIDC Coolant Distribution Unit | <img src="images/gallery-cdu-gpt6-en.jpg" width="360" alt="AIDC Coolant Distribution Unit: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-cdu-brep-en.jpg" width="360" alt="AIDC Coolant Distribution Unit: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |
| Vehicle Thermal Management System | <img src="images/gallery-vehicle_tms-gpt6-en.jpg" width="360" alt="Vehicle Thermal Management System: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-vehicle_tms-brep-en.jpg" width="360" alt="Vehicle Thermal Management System: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |
| Notebook Dual-Fan Thermal Module | <img src="images/gallery-nb_thermal-gpt6-en.jpg" width="360" alt="Notebook Dual-Fan Thermal Module: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-nb_thermal-brep-en.jpg" width="360" alt="Notebook Dual-Fan Thermal Module: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |
| Mountain Bike | <img src="images/gallery-mountain_bike-gpt6-en.jpg" width="360" alt="Mountain Bike: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-mountain_bike-brep-en.jpg" width="360" alt="Mountain Bike: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |
| Octagonal Moka Pot | <img src="images/gallery-moka_pot-gpt6-en.jpg" width="360" alt="Octagonal Moka Pot: the three.js page GPT-6.3 wrote for this scenario card, shown as written (saved example)"> | <img src="images/gallery-moka_pot-brep-en.jpg" width="360" alt="Octagonal Moka Pot: the STEP solid from the script GPT-6.3 wrote, in the studio's 3D viewport"> |

### Result 3: Working with the solid

The viewport shows the B-rep solid through the mesh exported with its STEP, so the viewer's tools act on the real part geometry, not on the three.js scene of Track A.

| Section: a plane normal to Y, quad view | Isolate selection: one part of the solid alone |
|---|---|
| <img src="images/feature-section-en.jpg" width="440" alt="Quad view of the EV battery cold plate solid with Section set to Y: a horizontal plane cuts the plate, and the top and perspective views look into its serpentine coolant channel with six passes; the front and right views show the thin plate edge-on. The outliner lists twelve parts, among them the milled base plate, the brazed cover plate and the inlet and outlet quick-connect plugs."> | <img src="images/feature-isolate-en.jpg" width="440" alt="The EV battery cold plate solid in the perspective view after Isolate selection: only the milled base plate is shown, outlined in orange, with the grooves of the serpentine coolant channel and six holes; in the outliner only the milled base plate is still checked."> |

With **Section** set to Y, a horizontal plane cuts the EV battery cold plate, and the top and perspective views look into its serpentine coolant channel. With **Isolate selection**, the part selected in the outliner, here the milled base plate, is the only one left, so the channel grooves in it are in plain view.

### Result 4: Automated Azure deployment, verification and offline checks

On 26 December 2026, `infra/up.ps1` created the AI resource with its model deployments, the managed identity, the network and an Ubuntu 24.04 VM (`Standard_D4as_v6`) in `eastus2` in 6 min 3 s and installed [`studio/`](studio/) on it in 12 min 21 s. Most of the installation is OpenCascade building the 20 solids: 461 s with Chinese part names and 205 s with English ones (`THERMAL_INSTALL=PASS ... solids_zh=20 solids_en=20 no_edge_break=none`). `infra/verify.ps1 -Full` then passed 10 of 10 checks through the public HTTPS address in 1 min 41 s, among them one live **Generate STEP** (74.8 s) and one concept picture (9.7 s). The commands with their full output are under [Steps](#steps).

What all test layers check (15 repository offline tests under `tests/`, 104 Python unit tests, 43 Node front-end tests, 20 OpenCascade builds, 23 browser checks, engineering renders and the live deployment checks) is in [docs/TESTING.md](docs/TESTING.md), and third-party licenses and image origins are in [NOTICE.md](NOTICE.md).

### Result 5: Render styles and the installed scene

**Photoreal render** turns one WebGL snapshot into a picture in the **Style** picked next to it. The four pictures below show the electronic expansion valve and were made with gpt-image-2.5 through the studio's own render path (`pregen_render_styles.py`). Three of them start from the same snapshot; the section illustration starts from a snapshot of the solid cut open, so the parts in the cut are those of the solid, redrawn by the image model like everything else.

| Studio product shot | Trade-show lighting |
|---|---|
| <img src="images/render-style-exv-studio.jpg" width="440" alt="Studio product shot of the electronic expansion valve by gpt-image-2.5: a black motor housing with a socket on top of a brass valve body, a copper inlet pipe on the side and a copper outlet pipe at the bottom, on a light grey backdrop."> | <img src="images/render-style-exv-exhibition.jpg" width="440" alt="The same valve on a dark plinth under focused light with a blue rim light."> |

| Section illustration | Installed in context |
|---|---|
| <img src="images/render-style-exv-section.jpg" width="440" alt="Section illustration on white: the valve cut open lengthwise. The motor housing shows the rotor shaft and the copper windings on both sides; below, the needle points at the orifice, and the refrigerant passages are coloured blue; the copper pipes leave at the side and at the bottom."> | <img src="images/render-style-exv-installed.jpg" width="440" alt="Installed in context: the valve upright in the opened outdoor unit of an air conditioner, between a black compressor and a finned heat exchanger. Its side pipe runs to the heat exchanger, its bottom pipe to a brass service valve, and a wiring harness leads from the motor to a control board."> |

A fixed scene text cannot know where each kind of part is installed, so for the installed picture the studio first asked a web search. It returned this scene, which went into the image prompt: “Inside the outdoor unit of a split-system air conditioner, the electronic expansion valve stands vertically beside the compressor, with its black stepper motor uppermost. Brazed copper refrigerant lines connect the side inlet to the condenser and the downward outlet to the liquid service valve. A wiring harness runs to the inverter control board. Surrounding components include insulated suction tubing, finned heat exchanger coils and a galvanized steel chassis.” The search took 9.5 s and cited six service and installation manuals of air-conditioning equipment; the studio lists them under the prompt. The image model still draws the scene, so it shows where the part goes, not a specific product. The studio keeps the scene for that card while it runs.

### Result 6: The studio as a Microsoft Foundry hosted agent

On 26 December 2026, `infra/up-hosted.ps1` deployed the studio as a hosted agent in `swedencentral`, with the web front in `northeurope`: Container Apps refused a new environment in Sweden Central that day, so the script moved the front to the next region of its list. Through the web front's public address:

- `infra/verify.ps1 -Full` passed 10 of 10 checks in 4 min 19 s, among them one model call made by the agent (3.2 s), a live **Generate STEP** (218.9 s in three attempts, the second and third started by the studio itself; OpenCascade in the agent 14.5 s) and a concept picture (10.5 s).
- A seven-step browser walkthrough in headless Edge passed 7 of 7 in 205.0 s: sign-in, the saved example, a live cold plate at effort `low` (83.2 s with its self-check), **Generate STEP** (70.9 s with its self-check), **Photoreal render** (16.2 s), the saved example in the Chinese UI, and sign-out, after which the API refused the session.

<img src="images/hosted-live-step-en.jpg" width="900" alt="The studio served by the hosted-agent edition's web front, after Call GPT-6.3 live and Generate STEP in the browser walkthrough of 26 December 2026. The source bar reads 'Current model: this live GPT-6.3 response' with gpt-6.3-astra-2026-12-11, reasoning low and a generation time of 71.6 s; the badge reads 'B-rep solid (matches STEP)'; the conversation panel says 'B-rep solid in the main viewport: 7 parts, 46,836 triangles, identical to STEP'; the viewport shows the aluminium cold plate with its two connectors.">

What the picture shows: step 4 of that walkthrough, a screenshot of the page taken by headless Edge with nothing retouched; only the top bar, which names the Foundry resource of the test subscription, is cropped off. GPT-6.3 wrote the cold plate in the agent, and OpenCascade in the agent built the solid now in the viewport. The counter reads 11 preset scenarios because the page shows the thermal group, 11 of the 20 cards.

The same seven steps took 210.2 s on the VM edition the same evening. Most of both times is the model writing code, and that varies from run to run, so the two totals do not compare the platforms. What the hosted edition itself adds to a request was measured on 13 December 2026: 0.33 s at the median ([studio/hosted/README.md](studio/hosted/README.md)). Not run yet: removing a hosted-agent deployment with `infra/down.ps1`.

### Result 7: The self-check

A model that writes a part in one go sometimes gets it plainly wrong: a missing main part, a component that floats next to the body, an invalid solid. Without a check, the engineer finds it and has to ask for the repair. The studio therefore checks each live result itself and repairs it in the same task; how it works is in [How a request moves](#how-a-request-moves), items 1 and 2.

**What a repair looks like.** The live **Generate STEP** in `infra/verify.ps1 -Full` asks for “An aluminium battery cold plate, 320 x 180 x 12 mm, with six S-shaped coolant channels and two fittings.” In the first check of the VM edition on 26 December 2026 (reasoning effort `low`), GPT-6.3's first version had one channel that runs back and forth six times. The script ran without an error. The self-check reported: “The channel base has one continuous serpentine coolant channel with six passes and five bends, rather than the six requested S-shaped coolant channels.” GPT-6.3 rewrote the script in the same task, and the STEP that was delivered has six separate S-shaped channels between an inlet and an outlet header.

| First version: one channel, never delivered | After the repair: six S-shaped channels |
|---|---|
| <img src="images/selfcheck-before.jpg" width="440" alt="Channel base plate of the first version, seen from above at an angle: a single wide groove runs back and forth six times across the plate."> | <img src="images/selfcheck-after.jpg" width="440" alt="Channel base plate of the delivered version from the same angle: six narrow S-shaped grooves lie side by side, each with three passes, and open into a header groove at both ends of the plate."> |

Both pictures show the base plate without its cover in the studio's viewport, built from the two scripts that the VM kept for this job. The two versions and their checks took 146.5 s together; the same request in the second check of that day needed no repair and took 72.0 s.

**A fault nobody would see in the picture.** The vehicle thermal-management system at reasoning effort `xhigh`, 25 December 2026, **Generate STEP** clicked once:

| Time after the click | What the studio reported |
|---|---|
| 0 s | attempt 1 of 3: GPT-6.3 writes the CadQuery script |
| 574 s | the 1,533-line script runs; OpenCascade exports the STEP |
| 591 s | the self-check of the solid starts |
| 612 s | fault found, sent back to the model: “The solid of part ‘Refrigerant Piping’ is not a valid closed body (self-intersecting or open); rebuild this part.” |
| 894 s | attempt 2 of 3: the repaired script (1,659 lines) runs; GPT-6.3 rebuilt the piping and kept the other 11 parts |
| 949 s | done: 12 parts, all bodies valid; “The self-check found faults, repaired them (1 round(s)) and now passes.” |

Here too the script had run without an error, so without the check the engineer would have received a STEP with a broken body. The run used the Chinese UI; the messages are quoted in the words of the English UI.

**How well it judges.** 160 cases on 26 December 2026, on the VM edition with `gpt-6.3-astra`. The check was shown the 20 examples saved at that time as they were, and copies with one fault planted in the picture or in the measured facts:

| What the check was shown | Cases | Fault reported |
|---|---|---|
| 3D page: the saved page as it is | 20 | 0 |
| 3D page: another product than requested | 20 | 20 |
| 3D page: the picture upside down | 20 | 14 |
| STEP solid: the saved solid as it is | 20 | 1 |
| STEP solid: another product than requested | 20 | 19 |
| STEP solid: a main part 47.8 mm away from everything else | 20 | 18 |
| STEP solid: the largest part missing | 20 | 14 |
| STEP solid: 1.6 times the size | 20 | 13 |

How to read it: another product than requested is almost always caught (39 of 40), and a finished result is rarely held up for nothing (1 of 40: the GPU cold plate, whose added mounting lugs make it 114 mm wide where the request says 90 mm). An upside-down picture, a missing part and a wrong size slip through in about one case in three (19 of 60): a flat plate looks much the same upside down, a missing part is not reported when the request does not name it, and a wrong size cannot be seen when the request gives no overall size. So a passed self-check means that nothing plainly wrong was found, not that the part is right: look at the result before you use it. One check of a page took 4 to 8 s, one of a solid's facts 4.5 s at the median.

**What it missed at first.** The saved notebook fan, made from a drawing, turned out to be the mirror image of that drawing: the third mounting lug sat on the wrong side. Every body was valid, no part was missing and the size was right, so the check had nothing to report. Since 26 December 2026 the request for the script contains the drawing and the scene code and names all three axes (before, only the vertical one), and the server compares the solid with points from the page's model, once turned and once mirrored. The wrong fan fitted the page better as a mirror image (2.2 % of its size away) than as it was (5.3 %); with the new one it is the other way round (4.3 % and 2.4 %). Nine of the 20 saved solids were made again that day. With the scene code in the request, the script also works from the page's own parameters: the fins of the notebook thermal module have 478.8 cm² in both, where the earlier script had 378.7 cm². The comparison works only for a part whose left and right differ, and says nothing when the two models differ in many details.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, step 1: 15 tests | Your machine, standard-library Python; measured with Python 3.12 on Windows 11 | 1.5 s | no Azure charge |
| Deployment with `infra/up.ps1`, step 2 | Your machine → Azure in `eastus2`: a `Standard_D4as_v6` VM with Ubuntu 24.04 | about 18 min: 6 min 3 s for the Azure resources, 12 min 21 s for the installation | no model tokens; the VM bills 0.182 USD per hour from its creation, plus disk and public IP address |
| Check with `infra/verify.ps1 -Full`, step 3 | Your machine → the studio's HTTPS address | 1 min 41 s; 3 min 6 s in the run whose STEP was repaired | 0.19 USD for the tokens of the live **Generate STEP** (4,779 in, 3,325 out), plus one concept picture |
| A live 3D page, step 4 | `gpt-6.3-astra` on Azure, different scenario cards | `low` 46 to 119 s, median 70 s (48 pages); `medium` 93 to 122 s, median 108 s (6); `high` 179 to 211 s, median 198 s (6); `xhigh` 243 to 416 s, median 363 s (20) | at `low` 0.17 USD for a cold plate (2,854 in, 3,268 out); at `xhigh` 0.76 USD on average over the 20 saved pages |
| A live **Generate STEP**, step 4 | `gpt-6.3-astra` on Azure, then OpenCascade on the server | `low` 44 to 262 s, median 103 s (48 solids); `xhigh` median 573 s (20 solids): 19 of them 210 to 1,694 s, one 2,172 s because its first call got no answer and was sent again | at `low` 0.19 USD for a cold plate; at `xhigh` 1.09 USD on average over the 20 saved solids |
| One self-check | the same deployment, effort `low`, two looks | 4 to 8 s for a page | 0.01 to 0.03 USD |
| Removal with `infra/down.ps1`, step 5 | Your machine → Azure | 4 min 23 s (14 November 2026, a step 2 deployment) | — |
| Deployment with `infra/up-hosted.ps1`, step 2b | Your machine → Azure in `swedencentral`, web front in `northeurope` | about 41 min the first time: 11 min 5 s for the Azure resources, of which 6 min 23 s went to the region that refused the web front; 22 min 24 s for the three images, 3 min 36 s for the agent, 3 min 49 s for the web front and the check | no model tokens; the registry, the web front and each agent session bill from their creation, list prices per hour are in [studio/hosted/README.md](studio/hosted/README.md) |
| Check of the hosted-agent edition, step 3 | Your machine → the web front → the agent | 4 min 19 s | 0.29 USD for the tokens of **Generate STEP**, plus one concept picture |

Where these come from: the deployment and check times are from the receipts and reports the scripts wrote on 26 December 2026. That day the first `infra/up.ps1` run made the Azure resources and stopped at the last solid, because its comparison of the English with the Chinese build was stricter than OpenCascade's own repeatability; this version allows for that, and the installation was repeated from an empty application directory. The first `infra/up-hosted.ps1` run was interrupted in step 3 and continued by a later one. The two totals therefore add up the first pass of each step instead of reading one run. The page and STEP times at `low` are the 48 of each from a model comparison on 24 December 2026, those at `medium` and `high` from the VM edition on 26 December 2026, those at `xhigh` the `latency_s` fields of the saved examples. The page times do not include the self-check. The STEP times at `xhigh` include it, and any repair, for the nine solids made on 26 December and leave it out for the other eleven: add 4 to 8 s for a check, and the time of a repair when one is needed.

Prices were read from the Azure Retail Prices API on 26 December 2026. `gpt-6.3-astra` costs 8.80 USD per 1M input and 44 USD per 1M output tokens with Data Zone Standard, which both deployments used, and 8 and 40 USD with Global Standard, which the averages of the saved examples use; reasoning tokens count as output. Image tokens, storage, network and idle time are left out.

**Why the effort menu ends at `xhigh`.** The Responses API also accepts `max`. On 26 December 2026 the same five pages and five solids were made at both: at `max` the pages took 916 to 1,413 s instead of 312 to 540 s and looked no better, and two of the five solids ended in a service timeout after 58 min.

## Steps

Run these steps in order to check your copy offline, deploy the studio into your subscription, verify it over HTTPS, and remove it when finished.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Your machine | Get the code, run the offline tests, sign in to Azure | `git clone ...`, `python -m unittest discover -s tests -v`, `az login` | — |
| 2 | Your machine → Azure | Create every resource, install the studio on a new VM | `./infra/up.ps1 -ResourceGroup <name> -Location <region>` | 18 min |
| 2b | Your machine → Azure | Or, instead of step 2: run the studio as a Foundry hosted agent behind a Container Apps web front | `./infra/up-hosted.ps1 -ResourceGroup <name> -Location <region>` | 41 min |
| 3 | Your machine | Check the deployment through its HTTPS address | `./infra/verify.ps1 -ResourceGroup <name> -Full` | 2 to 4 min |
| 4 | Browser | Sign in, open the saved examples, make a live call | `https://thermal-<hash>.<region>.cloudapp.azure.com/`; step 2b: `https://thermal-studio-web.<suffix>.<region>.azurecontainerapps.io/` | — |
| 5 | Your machine | Remove everything | `./infra/down.ps1 -ResourceGroup <name>` | 4 min |
| 6 | Your machine, optional | Run the studio locally against the deployed models, for development | `python -m uvicorn app:app --env-file .env` | — |

Times vary with the region and the VM size; most of step 2 is the VM building the STEP solids of the 20 saved examples (`-SkipReferenceSolids` skips them). Most of step 2b is the same build inside the data image. A rerun rebuilds only the images whose inputs changed: the data image when `studio/static/`, `studio/cache/`, the saved or reference scripts, `scenarios.py`, `cad_runner.py` or `pregen_cad.py` changed, otherwise only the code image (a 64 s build on 26 December 2026).

**Prerequisites.**

- An Azure subscription in which you can create resource groups and assign roles: Owner, or Contributor plus Role Based Access Control Administrator. The template gives the VM's identity a role on the model resource.
- Quota in the region: `gpt-6.3-astra` 100K tokens per minute (Global Standard or Data Zone Standard; `up.ps1` takes the one with free quota), `gpt-image-2.5-sunburst` 2 units (or another image model with `-ImageModel`, or `-SkipImageModel`, which turns Tracks C and D off), and 4 vCPUs for the VM. `up.ps1` checks all three before it creates anything.
- **Installed in context** uses the `web_search` tool on the GPT-6.3 deployment: it needs no quota, but Web IQ may add costs, and an administrator can turn the tool off for a subscription; the render then uses the card's own scene.
- The Azure CLI (tested with 2.91.0; Bicep is installed on first use), PowerShell 7.3 or later (tested with 7.7.0) and `ssh-keygen` from the OpenSSH client for the VM's key pair. Tested on Windows 11; the scripts use no Windows-only command, but macOS and Linux were not tested.
- Nothing else on your machine: the VM downloads the studio from this repository and builds everything itself.
- For step 2b instead: a region where Foundry hosted agents are offered (`up-hosted.ps1` checks its list and stops otherwise), `gpt-6.3-astra` quota (100K tokens per minute by default), and Python 3.10 or later on your machine: `infra/deploy_agent.py` creates the agent version with `azure-ai-projects`, installed into a virtual environment the script makes. No Docker: the images are built in Azure Container Registry. The same roles as for step 2.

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
Ran 15 tests in 1.5s

OK
```

Expected after `az login`: `az account show -o table` shows the subscription you want to deploy into.

### 2. Deploy

```powershell
./infra/up.ps1 -ResourceGroup rg-thermal-studio -Location eastus2
```

You see output like this, here with `-ImageModel gpt-image-2.5-flare -ImageCapacity 1 -Gpt6Capacity 300` (region, names, times and commit differ in your deployment; the subscription line is left out; `up.ps1` prints your machine's time, the indented lines from the VM are in UTC). “kept” means that the Azure resources exist already, as on a rerun. On your first run, step 1 lists the free quota and the VM size it picked, step 2 says `created in eastus2`, and step 3 takes about 4 minutes.

```text
[17:37:57] 1/5 preflight: Azure CLI, sign-in, model quota
   models offered in eastus2: gpt-6.3-astra 2026-12-11, gpt-image-2.5-flare 2026-09-08
   gpt-6.3-astra already deployed (DataZoneStandard, 300K tokens/min): kept
   VM thermal-vm already exists (Standard_D4as_v6): kept
[17:38:20] 2/5 resource group rg-thermal-studio
   exists in eastus2: kept; the resources go to eastus2
[17:38:24] 3/5 Azure resources (infra/main.bicep): AI resource and models, identity and role, network, VM
   thermal-vm at thermal-<hash>.eastus2.cloudapp.azure.com; models on https://thermal-ai-<hash>.openai.azure.com: gpt-6.3-astra (DataZoneStandard), gpt-image-2.5-flare
[17:43:06] 4/5 install on the VM through Run Command (infra/vm-install.sh): the longest step, silent until it ends
   [09:43:13] install log: /var/log/thermal-install.log
   [09:43:13] 1/7 waiting for the first-boot package jobs
   [09:43:14] 2/7 fetching Agents/Thermal-3D-Modeling-Studio/studio from https://github.com/david-xinyuwei/david-share.git at <branch>
   [09:43:16]    commit <commit>
   [09:43:16] 3/7 host setup: packages, Python venv with pinned packages, nginx, certificate for thermal-<hash>.eastus2.cloudapp.azure.com
   [09:43:52]    Python 3.12.3, cadquery 2.8.0
   [09:43:52] 4/7 settings: /opt/thermal-3d-studio/.env
   [09:43:52] 5/7 code, three.js and the systemd service
   [09:43:56] 6/7 building the STEP solids of the 20 saved examples with OpenCascade (no model call)
   [09:51:37]    Chinese part names: done in 461 s
   [09:55:02]    English part names: done in 205 s
   [09:55:02] 7/7 restart and health checks
   [09:55:04] THERMAL_INSTALL=PASS commit=<commit> solids_zh=20 solids_en=20 no_edge_break=none https_from_vm=200 seconds=711
[17:55:26] 5/5 HTTPS check from this machine: https://thermal-<hash>.eastus2.cloudapp.azure.com/healthz
   {"ok":true,"deployment":"gpt-6.3-astra","uptime_s":23}

Thermal 3D Modeling Studio is running
  Open      https://thermal-<hash>.eastus2.cloudapp.azure.com/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-studio/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-studio
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-studio
  The VM bills while it runs; the model deployments bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-studio/up-20261226-173757.json (PASS)
```

What it creates, all in the one resource group:

| Resource | Name | Why |
|---|---|---|
| Azure AI resource with two model deployments | `thermal-ai-<hash>`: `gpt-6.3-astra` (version 2026-12-11), `gpt-image-2.5-sunburst` (2026-09-08) | the models; Microsoft Entra sign-in only, local keys are disabled |
| User-assigned managed identity and its role | `thermal-vm-identity`, **Cognitive Services OpenAI User** on the AI resource | lets the VM call the models without a key |
| Network | `thermal-vnet`, `thermal-nsg` (inbound 443 and 80 only), `thermal-ip` with the DNS name `thermal-<hash>.<region>.cloudapp.azure.com` | HTTPS from anywhere; port 80 for the Let's Encrypt certificate and the redirect to HTTPS |
| VM | `thermal-vm`: Ubuntu 24.04, 4 vCPUs, 64 GB disk, Trusted Launch | runs nginx and the studio; the size is the first one the region offers you from `Standard_D4as_v5`, `Standard_D4s_v5`, `Standard_D4ads_v5`, `Standard_D4ds_v5`, `Standard_D4as_v6`, `Standard_D4ads_v6`, `Standard_D4s_v6`, `Standard_D4as_v4`, `Standard_D4s_v4` |

On the VM, Run Command runs [`infra/vm-install.sh`](infra/vm-install.sh) as root. It downloads `studio/` from this repository at `-RepoRef` (default `master`), runs `studio/deploy/bootstrap_vm.sh` (packages, the unprivileged `studio` user, a Python environment with the pinned packages, nginx and a Let's Encrypt certificate) and `studio/deploy/remote_install.sh` (the code, three.js and the systemd service), writes `/opt/thermal-3d-studio/.env` from the deployment outputs, and builds the STEP solids of the 20 saved examples in Chinese and English with no model call. If OpenCascade crashes while it breaks the edges of a solid, the install builds that solid again with sharp edges and names it after `no_edge_break=`; on 26 December 2026 none needed it. The full log stays on the VM in `/var/log/thermal-install.log`.

`up.ps1` keeps its state in `~/.thermal-3d-studio/<resource group>/`, outside the repository: `outputs.json` (address and resource names), `portal-password.txt` (the generated sign-in password), the VM's SSH key pair and a receipt of each run. Run it again with the same resource group to update the VM to the current `-RepoRef`; the password and the solids are kept. A failed step stops with its reason; fix it and run the same command again.

| Parameter | Default | Use it to |
|---|---|---|
| `-GptModel`, `-GptModelVersion` | `gpt-6.3-astra`, `2026-12-11` | deploy another model of the family; `gpt-6-astra` (`2026-09-03`) and `gpt-6.2-astra` (`2026-11-17`) work with the same settings |
| `-Gpt6Capacity` | `100` | set the model's capacity in thousands of tokens per minute; 100 carries about one live generation a minute |
| `-ImageModel`, `-ImageCapacity` | `gpt-image-2.5-sunburst`, `2` | take another image model, for example `gpt-image-2.5-flare`, when the default has no free quota |
| `-SkipImageModel` | off | deploy no image model; Tracks C and D are then hidden |
| `-VmSize` | first size offered from the list above | pick a VM size yourself |
| `-PortalPassword` | generated | choose the sign-in password: `-PortalPassword (Read-Host -AsSecureString)` |
| `-AllowSshFrom` | none | open SSH (port 22) to one address, for example `203.0.113.7/32` |
| `-GrantDeployerAccess` | off | give your own account model access too, for step 6 |
| `-RepoUrl`, `-RepoRef` | this repository, `master` | install your own fork or branch |
| `-SkipReferenceSolids` | off | skip building the STEP solids of the 20 saved examples |

### 2b. Or: deploy it as a Microsoft Foundry hosted agent

```powershell
./infra/up-hosted.ps1 -ResourceGroup rg-thermal-hosted -Location swedencentral
```

You see output like this, here with `-ImageModel gpt-image-2.5-flare -ImageCapacity 1` (names, hashes and times differ in your deployment; the subscription line and the Dockerfile lines of the build log are left out). In this example the resource group and the models exist already (“kept”), and the images, the agent and the web front are being made. A rerun skips every image whose inputs did not change and says `already in the registry: not built again`.

```text
[12:20:50] 1/6 preflight: Azure CLI, sign-in, region, model quota, Python
   models offered in swedencentral: gpt-6.3-astra 2026-12-11, gpt-image-2.5-flare 2026-09-08
   gpt-6.3-astra already deployed (DataZoneStandard, 100K tokens/min): kept
   Python: python
[12:21:48] 2/6 resource group rg-thermal-hosted
   exists in swedencentral: kept; the resources go to swedencentral
[12:21:57] 3/6 Azure resources (infra/hosted.bicep, first pass): Foundry resource, project and models, registry, identity, environment, roles
   thermal-ai-<hash>: gpt-6.3-astra (DataZoneStandard), gpt-image-2.5-flare; project https://thermal-ai-<hash>.services.ai.azure.com/api/projects/studio; registry thermalacr<hash>.azurecr.io; web front region northeurope
[12:23:50] 4/6 images, built in the registry: dependencies, data (three.js and the saved solids are built here: the longest part the first time), code
   building thermal3d-base:b-4cba0a11e849 from 4 files, 0.0 MB (log: ~/.thermal-3d-studio/rg-thermal-hosted/build-thermal3d-base-b-4cba0a11e849.log)
   IMPORT_OK cadquery 2.8.0
   building thermal3d-data:d-02cb82e0738c from 180 files, 5.5 MB (log: ~/.thermal-3d-studio/rg-thermal-hosted/build-thermal3d-data-d-02cb82e0738c.log)
   saved solids, Chinese part names: 20 in 495 s
   saved solids, English part names: 20 in 406 s
   BUILD_DATA=PASS three_js_files=15 solids_zh=20 solids_en=20
   building thermal3d-studio:c-412debef1321 from 63 files, 0.8 MB (log: ~/.thermal-3d-studio/rg-thermal-hosted/build-thermal3d-studio-c-412debef1321.log)
   IMPORT_OK studio 22 routes
[12:46:13] 5/6 hosted agent thermal-3d-studio (infra/deploy_agent.py)
   version 1 active
[12:49:49] 6/6 web front (infra/hosted.bicep, second pass) and a check through its public address
   thermal-studio-web at https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io (northeurope)
   healthz: {"ok":true,"deployment":"gpt-6.3-astra","uptime_s":8}
   model call through the agent: {"ok":true,"deployment":"gpt-6.3-astra","endpoint_host":"thermal-ai-<hash>.openai.azure.com","actual_model":"gpt-6.3-astra-2026-12-11","latency_s":4.7}

Thermal 3D Modeling Studio is running as a Microsoft Foundry hosted agent
  Open      https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-hosted/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-hosted
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-hosted
  The web front bills while it runs; each visitor's agent session bills while its compute runs (it stops after
  30 minutes without a request); the models bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-hosted/up-hosted-20261226-122050.json (PASS)
```

What it creates, all in the one resource group:

| Resource | Name | Why |
|---|---|---|
| Microsoft Foundry resource, project and two model deployments | `thermal-ai-<hash>`, project `studio`: `gpt-6.3-astra` (version 2026-12-11), `gpt-image-2.5-sunburst` (2026-09-08) | the models, and the project the agent belongs to; Microsoft Entra sign-in only, local keys are disabled |
| Container registry | `thermalacr<hash>`, Basic, admin user off | the three images; the agent and the web front pull them with their identities |
| Hosted agent | `thermal-3d-studio` in the project `studio`: 4 vCPUs, 8 GiB, Invocations and Responses protocols | runs `studio/app.py` and OpenCascade; a new version is created only when the image or a setting changed |
| Container Apps environment and app | `thermal-env-<region>`, `thermal-studio-web`: 1 vCPU, 2 GiB, one replica, HTTPS only | the web front |
| User-assigned managed identity | `thermal-front-id` | the web front's identity |
| Role assignments | **AcrPull** on the registry for the web front, the project and the Foundry resource; **Foundry Agent Consumer** on the project for the web front; **Cognitive Services OpenAI User** on the Foundry resource for the agent; **Foundry User** on the Foundry resource for you | each part does its one job without a key |

The images are built by `az acr build` from three contexts the script stages: `thermal3d-base` (Python 3.12, the system libraries OpenCascade needs, the pinned packages), `thermal3d-data` (three.js, each file checked against its pinned SHA-256, the 40 saved 3D pages, and the STEP solids of the 20 saved examples in Chinese and English, built inside the image) and `thermal3d-studio` (the code). Each tag is a hash of its context, so a rerun rebuilds only what changed. The full build logs go to the state directory.

`up-hosted.ps1` keeps its state in `~/.thermal-3d-studio/<resource group>/` like `up.ps1`: `outputs.json`, `portal-password.txt`, `session-secret.txt`, the build logs, the virtual environment for `deploy_agent.py` and a receipt of each run. Run it again with the same resource group to deploy the current code; the password is kept. Container Apps sometimes refuses a new environment in a region (`ManagedEnvironmentCapacityHeavyUsageError`; Sweden Central on 13, 14 and 26 December 2026). The script then puts the web front in the next region of its list (`northeurope`, `westeurope`, `francecentral`, `uksouth`, `eastus2`, `eastasia`) and keeps that region for later runs. The front only relays requests, so the other region adds network time, not compute.

| Parameter | Default | Use it to |
|---|---|---|
| `-Location` | `swedencentral` | the region of the Foundry resource, the agent and the registry |
| `-FrontLocation` | `-Location`, then the list above | pick the web front's region yourself |
| `-GptModel`, `-GptModelVersion`, `-GptCapacity` | `gpt-6.3-astra`, `2026-12-11`, `100` | the model deployment and its capacity in thousands of tokens per minute |
| `-ImageModel`, `-ImageCapacity` | `gpt-image-2.5-sunburst`, `2` | take another image model when the default has no free quota |
| `-SkipImageModel` | off | deploy no image model; renders and concept images are then off |
| `-AgentCpu` | `4` | the agent's vCPUs (`1`, `2`, `4` or `8`); memory is twice that in GiB |
| `-PortalPassword` | generated | choose the sign-in password: `-PortalPassword (Read-Host -AsSecureString)` |

### 3. Check it

```powershell
./infra/verify.ps1 -ResourceGroup rg-thermal-studio          # one 64-token model reply, no other model output
./infra/verify.ps1 -ResourceGroup rg-thermal-studio -Full    # plus a live Generate STEP and one concept image
```

With `-Full` you see output like this (times, sizes and token counts differ on every run):

```text
PASS  healthz over HTTPS                 {"deployment":"gpt-6.3-astra","uptime_s":24}
PASS  HTTP redirects to HTTPS            {"status":308,"location":"https://thermal-<hash>.eastus2.cloudapp.azure.com/"}
PASS  wrong password is rejected         {"status":401}
PASS  sign in                            {"user":"studio","role":"visitor"}
PASS  20 scenarios                       {"scenarios":20}
PASS  pre-generated STEP solids (zh)     {"solids":20}
PASS  pre-generated STEP solids (en)     {"solids":20}
PASS  model round trip (managed identity) {"deployment":"gpt-6.3-astra","actual_model":"gpt-6.3-astra-2026-12-11","latency_s":3.7}
PASS  Generate STEP live (model + OCCT)  {"attempts":1,"latency_s":74.8,"occt_s":14.0,"solids":4,"faces":391,"mass_kg":"1.571","step_bytes":1903785,"reasoning_effort":"low","prompt_tokens":4779,"completion_tokens":3325,"reasoning_tokens":74,"saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-live.step"}
PASS  concept image (gpt-image)          {"png_bytes":1261771,"latency_s":9.7,"model":"gpt-image-2.5-flare","saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-concept.png"}

10 of 10 checks passed; report: ~/.thermal-3d-studio/rg-thermal-studio/verify-20261226-175527.json
```

The checks go through the public HTTPS address: health, the redirect from HTTP, a wrong password refused, sign-in, the 20 scenarios, the pre-generated solid of every scenario in both languages, one model call through the VM's managed identity and, with `-Full`, a live **Generate STEP** whose STEP file is downloaded and one gpt-image concept picture. `"attempts":2` in the STEP line means that the first version was repaired, after an error or after the self-check ([Result 7](#result-7-the-self-check)). The report `verify-<time>.json` goes next to the other state files; the exit code is 0 when every check passes. After step 2b the same command checks the web front's address: the model call then runs in the agent with the agent's identity, **Generate STEP** runs OpenCascade in the agent, and Container Apps answers the HTTP request with status 301 instead of 308.

### 4. Use it

1. Open the address from `outputs.json` and sign in with the user `studio` and the password from `portal-password.txt`.
2. Pick a scenario card. The badge says **Pre-generated example**, then **Pre-generated B-rep solid (matches STEP)** once the solid is on screen, and the source bar says "Current model: saved example (no GPT-6.3 call this time)": the saved 3D page and its STEP solid open with no model call.
3. Click **Call GPT-6.3 live**. The source bar switches to the live request ID once the answer arrives. The wait depends on the reasoning effort chosen in the page: `low` (the default, from `.env.example`), `medium`, `high` or `xhigh`, the values gpt-6.3-astra accepts; it does not support `none`. If a deployment refuses the chosen value, the studio sends the next higher value it accepts, and the source bar shows the value applied. A page takes 1 to 2 minutes at `low`, about 2 at `medium`, 3 to 4 at `high` and 4 to 9 at `xhigh`. The progress line then says “Self-check: looking at the scene; faults are repaired automatically”, and the conversation reports the outcome, for example “Self-check passed: no clear fault in the scene.”
4. Click **Generate STEP**. The **CAD solid** tab shows the attempts, the self-check of each version, the OCCT time and the B-rep metrics, with downloads for STEP, STL and the CadQuery script.
5. On the **Render** tab, pick a **Style** and click **Photoreal render**. For **Installed in context** the progress line first reads “Searching the web for where this kind of part is really installed (Responses API · web_search)…” and then shows the scene found and its sources; **Show prompt** shows them again below the prompt sent to gpt-image-2.5.

The VM bills while it runs. `az vm deallocate -g <resource group> -n thermal-vm` stops the billing for its compute and `az vm start` brings it back with the same address; the studio starts by itself. The model deployments bill per token, so an idle studio costs nothing on the model side. After step 2b there is no VM: the web front bills while it runs, and each visitor's agent session bills while its compute runs; that compute stops 30 minutes after the session's last request and starts again with the next one.

### 5. Remove it

```powershell
./infra/down.ps1 -ResourceGroup rg-thermal-studio
```

It asks you to type the resource group name (`-Yes` skips the question), deletes the group, purges the soft-deleted AI resource so that its name and quota are free again, checks that nothing is left, and deletes the password, the session secret and the key pair from the state directory. It is written to remove a step 2b deployment the same way; that removal has not been run yet. Example output, from the removal of a step 2 deployment on 14 November 2026 (with `-Yes`):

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
python pregen_cad.py                        # the STEP solids of the 20 saved examples, no model call
python pregen_cad.py --lang en              # the same solids with English part names
$o = Get-Content ~/.thermal-3d-studio/rg-thermal-studio/outputs.json | ConvertFrom-Json
(Get-Content .env.example) -replace '^AOAI_ENDPOINT=.*', "AOAI_ENDPOINT=$($o.aiEndpoint)" `
  -replace '^AOAI_IMAGE_DEPLOYMENT=.*', "AOAI_IMAGE_DEPLOYMENT=$($o.imageDeployment)" | Set-Content .env
# edit .env: PORTAL_PASSWORD and PORTAL_SESSION_SECRET
python -m uvicorn app:app --host 127.0.0.1 --port 3005 --env-file .env
```

Expected: pip ends with `Successfully installed ... cadquery-2.8.0 ... fastapi-0.141.1 ...`; `three.js 0.160.0: 15/15 files verified in ...`; one `[<id>] OK` line per scenario and `done. failed: none` from each build; then `Uvicorn running on http://127.0.0.1:3005`. If the kernel crashes on one solid while it breaks the edges, build that one with sharp edges (`CAD_EDGE_FINISH=0 python pregen_cad.py <id>`) before the English build. Open `http://127.0.0.1:3005` and use it as in step 4. Without `AZURE_CLIENT_ID` the backend takes its Entra token from your `az login`. `.env` stays out of Git; the browser never receives it. The tests, and what each of them checks, are in [docs/TESTING.md](docs/TESTING.md).

### If a step stops

| You see | Do |
|---|---|
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.` (`infra/up.ps1`) | Sign in with `az login`, select the target subscription with `az account set --subscription <subscription-id>`, and rerun `infra/up.ps1`. |
| `Model <name> version <ver> is not offered in <region>.` (`infra/up.ps1`) | Pick another `-Location` where that model version is offered; for the image model you can also pass `-ImageModel` / `-ImageModelVersion` or `-SkipImageModel` (Tracks C and D off). |
| `No free gpt-6.3-astra quota for 100 K tokens/min in <region>` or `No free gpt-image-2.5-sunburst quota in <region>` (`infra/up.ps1`) | Lower `-Gpt6Capacity`, pick another `-Location`, or request quota; for the image model lower `-ImageCapacity`, pass another `-ImageModel` (for example `gpt-image-2.5-flare`) or `-SkipImageModel`. |
| `None of these VM sizes is offered to this subscription in <region>` (`infra/up.ps1`) | Run `az vm list-skus -l <region> -o table`, pick a 4-vCPU x64 size offered to your subscription, and pass it with `-VmSize`, or choose another `-Location`. |
| `ssh-keygen not found: install the OpenSSH client or pass -SshPublicKeyPath` (`infra/up.ps1`) | Install the OpenSSH client so `ssh-keygen` is on `PATH`, or pass an existing public key file with `-SshPublicKeyPath`. |
| `The password needs 12-128 characters from A-Z a-z 0-9 . _ ~ @ % + = , -` (`infra/up.ps1`) | Pass a `-PortalPassword` within 12–128 characters from that set, or omit `-PortalPassword` to let `up.ps1` generate one. |
| `the install on the VM did not finish` or `THERMAL_INSTALL=FAIL` (`infra/up.ps1`, `infra/vm-install.sh`) | Inspect `/var/log/thermal-install.log` on the VM (open SSH with `-AllowSshFrom <your-ip>/32` if needed), fix the failing step, and rerun the same `up.ps1` command; the saved password and built solids are kept. |
| `failed in the edge-break pass: <id>` (`infra/vm-install.sh`) | Nothing: OpenCascade crashed while it broke the edges of that solid, and the install builds it again with sharp edges. For a local build in step 6, run `CAD_EDGE_FINISH=0 python pregen_cad.py <id>` before `pregen_cad.py --lang en`. |
| `No .../outputs.json: run infra/up.ps1 -ResourceGroup <name> first.` (`infra/verify.ps1`) | Run `infra/up.ps1` on this machine first, or pass `-StateDir` pointing to the directory that holds `outputs.json` and `portal-password.txt`. |
| `Hosted agents are not offered in <region>. Pick -Location from: ...` (`infra/up-hosted.ps1`) | Pick a `-Location` from the list in the message. |
| `Python 3.10 or later not found (python3, python or py -3)` (`infra/up-hosted.ps1`) | Install Python 3.10 or later and run the same command again. |
| `az acr build <image> failed (exit 1); full log: <file>` (`infra/up-hosted.ps1`) | Open the log: its last lines name the Dockerfile step that failed. Run the same command again; images already built are kept. |
| `ManagedEnvironmentCapacityHeavyUsageError` after every region of the list (`infra/up-hosted.ps1`) | Pass `-FrontLocation <region>` with a region where Container Apps can create an environment now, or run again later. |
| `the agent's model call did not succeed within 10 minutes` (`infra/up-hosted.ps1`) | A role assignment can take longer to apply: run the same command again. If it persists, check that the agent's identity holds **Cognitive Services OpenAI User** on the Foundry resource. |
| `still present: group=..., soft-deleted AI resources=...` (`infra/down.ps1`) | Rerun `./infra/down.ps1 -ResourceGroup <name>`, or purge the soft-deleted AI account with `az cognitiveservices account purge` so its name and quota are released. |
