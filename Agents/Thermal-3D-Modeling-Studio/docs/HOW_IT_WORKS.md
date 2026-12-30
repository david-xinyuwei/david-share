# How the studio works: from one sentence to a STEP solid

[中文](HOW_IT_WORKS_CN.md) · Back to the [README](../README.md) · [Testing](TESTING.md)

This page explains the problem the studio solves, the steps of one request, who is responsible for what, what the repository holds and the terms the pages use. The measured results and the deployment commands are in the README, under [Results](../README.md#results) and [Steps](../README.md#steps).

## The problem

A thermal-management engineer often starts a new part from one sentence or a 2D drawing: "a 320 × 180 × 12 mm aluminium cold plate with six S-shaped channels", an electronic expansion valve body, a manifold module with pumps and valves. Before anyone opens SolidWorks, the team wants to turn the idea around, check its mass and heat-transfer area, compare two versions and show it in a review. Text-to-image and text-to-mesh models return a picture or a mesh with no dimensions, no mass and no STEP file.

The studio asks **GPT-6.3 Astra** for code, and the browser and the CAD kernel compute the geometry from it; image models only make presentation pictures.

## How a request moves

1. **Track A, 3D model.** The browser posts the conversation to `/api/generate`. The backend adds the system prompt (output contract plus modeling rules for the scenario) and streams GPT-6.3 Astra's answer back over SSE. GPT-6.3 writes four marked blocks: `<<<SUMMARY>>>`, a complete three.js page in `<<<HTML>>>`, the metrics as JSON in `<<<METRICS>>>`, and three follow-up ideas. When the HTML block closes, the browser starts rendering it in a sandboxed iframe while the metrics are still streaming. The last three model answers stay in the conversation, so "make the channels 8 instead of 6" edits the previous version. If the service breaks an answer off halfway, the backend asks again once in the same request, and the page says so.

   **Self-check:** once the scene is drawn, the page sends a picture of it to `/api/selfcheck`, where the same model looks at it twice, independently, at reasoning effort `low`. A fault counts only when both looks report one; the page then takes a second picture 4 s later, so that a picture taken too early starts no repair. Faults that remain go back to GPT-6.3 as the next message, at most 2 times, and the version with the fewest faults stays on screen.
2. **Track B, CAD solid.** **Generate STEP** sends the same part to `/api/cad`: your request with its drawing, GPT-6.3's summary, the scene code of the three.js page and points sampled from its surface. GPT-6.3 writes a CadQuery script along the axes of that scene, with 2 to 12 named parts for a component and 12 to 30 for a system. `cad_runner.py` parses it and rejects anything outside an allow-list (only `cadquery`, `math` and a few standard modules; no `open`, `exec` or exporters), runs it in a separate Python process without the server's Azure settings, breaks sharp edges with R0.3–1.2 mm fillets, and exports `model.step` (an assembly with part names), `model.stl`, `model.glb` and `parts.json`. OpenCascade computes volume, mass, bounding box and surface area from the exact solid. If the script fails, the error goes back to GPT-6.3.

   **Self-check:** when it runs, the server first compares the solid with the points from the page; one that fits them only as a mirror image goes back to GPT-6.3. Then the kernel tests that every body is valid and closed and measures which parts touch no other part; the model compares these facts, the parts list and the overall size with your request, again in two looks. An invalid body or a confirmed fault goes back to GPT-6.3 like an error. Errors, faults and answers the service broke off share 3 attempts.
3. **Track C, images.** **Photoreal render** sends a WebGL snapshot of the 3D view to gpt-image-2.5 (`images.edit`) in the **Style** picked next to it: **Studio product shot**, **Trade-show lighting**, **Exploded-view poster**, **Section illustration** or **Installed in context**. For **Section illustration** the snapshot is taken with the solid already cut open. On a card that shows no physical part (APS scheduling) the styles that need one are greyed out. For **Installed in context** the backend first asks the GPT-6.3 deployment where such a part is really installed, through the Responses API with the `web_search` tool; the short scene it returns goes into the image prompt, and the page shows the scene and its sources.

   A card can limit where the search looks (`web_search` in `studio/scenarios.py`); if the search fails, the card's own scene is used. With `MAI_RENDER_MODEL` set, an **MAI render** tab sends the same snapshot to MAI-Image-2.7. The engineering render instead draws the STEP's mesh with three.js, from the same camera as the STEP outline, so the two coincide; no image model is involved.
4. **Track D, concept image.** Before any 3D exists, a sentence becomes a concept picture (gpt-image-2.5, or MAI-Image-2.6 which can search the web first); **Build 3D from this image** attaches it to a Track A request.
5. **Proposal.** **Proposal (.docx)** assembles the request, screenshots, metrics and STEP data with python-docx, plus one GPT-6.3 call that writes the key points, risks and next steps.
6. **Sign-in and keys.** Visitors sign in to the studio; every model call uses the server's connection. On the VM the backend gets a Microsoft Entra token with its managed identity, in the hosted agent with the agent's own identity, locally with `az login`; the browser never receives a key or token.

`SELF_CHECK=0` in the server's `.env` turns both self-checks off.

## Who is responsible for what

| Responsibility | Microsoft Foundry | This repository | You |
|---|---|---|---|
| Models | runs GPT-6.3 Astra through the Responses API (its web search tool included), gpt-image-2.5 and, optionally, MAI-Image-2.6 and MAI-Image-2.7 | the prompts, output contracts and check rules; `infra/main.bicep` or `infra/hosted.bicep` creates the model deployments | the quota; you pay for the tokens |
| Running the studio | runs the hosted agent's container, one sandbox per signed-in browser (hosted-agent edition) | app, CAD runner, the deployment that creates the VM and installs the studio, or builds the images and creates the hosted agent and its web front | an Azure subscription in which you can create resources and assign roles; you pay for the VM, or for the web front and the agent sessions, while they run |
| Engineering decisions | — | exact B-rep metrics of each generated solid; the self-check for plainly wrong results | design review, tolerances, release |

## What the repository holds

| Deliverable | Where | Use it to |
|---|---|---|
| Deployment automation | `infra/`: `main.bicep`, `up.ps1`, `verify.ps1`, `down.ps1`, `vm-install.sh` | create every Azure resource and the VM, install the studio and serve it over HTTPS, check it from outside, remove it |
| Hosted-agent edition | `infra/`: `hosted.bicep`, `up-hosted.ps1`, `deploy_agent.py`; `studio/hosted/` | run the same studio as a Microsoft Foundry hosted agent behind an Azure Container Apps web front, with no VM; [studio/hosted/README.md](../studio/hosted/README.md) explains the two parts and what was measured |
| The studio | `studio/`: FastAPI backend, browser front end | the application itself; 20 scenario cards in three groups (thermal components, notebook and electronics manufacturing, general products), English and Chinese UI |
| Prompts, output contracts and check rules | `studio/scenarios.py`; `CAD_PROMPT`, `CHECK_RULES` and `SOLID_RULES` in `studio/app.py` | see exactly what GPT-6.3 is told: four marked blocks for the three.js page, `PARTS` / `MATERIALS` for the CadQuery script, and what counts as a fault in the self-check |
| CAD runner | `studio/cad_runner.py` | run model-written CadQuery safely: allow-list check, separate process, STEP / STL / GLB export, automatic edge break, measurements for the self-check |
| 40 saved 3D pages | `studio/cache/` | open every scenario instantly without calling Azure: the 20 pages GPT-6.3 wrote in Chinese, and the same 20 pages with their words translated into English |
| 20 saved CadQuery scripts in both languages | `studio/cad_saved/`, `studio/cad_saved_en/` | build the STEP solids of the saved examples with no model call; the scripts are what GPT-6.3 wrote, and the `.json` next to each Chinese script records its effort, attempts, time and tokens |
| 16 reference scripts in both languages, 15 of them hand-written | `studio/cad_examples/`, `studio/cad_examples_en/` | build a reference solid instead of the saved one (`pregen_cad.py --reference`); `coldplate.py` is also the worked example inside the model's prompt; `nb_drawing2d.py` is an earlier answer of GPT-6.2, not hand-written |
| VM setup scripts | `studio/deploy/` | the host setup and install scripts, nginx and systemd files that `infra/vm-install.sh` runs on the VM; `deploy.ps1` pushes a local working copy to an existing VM over SSH |
| Tests | `tests/test_offline.py`, `studio/tests/` | check your copy offline; [TESTING.md](TESTING.md) says what each test layer checks |

## Terms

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
