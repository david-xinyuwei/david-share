# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

Seven layers, from cheapest to most expensive. The first layer needs only Python's standard library; the first four need no Azure account; the browser check and the engineering renders need Microsoft Edge; only the deployment and the live checks create Azure resources or call a model, and cost money.

## What each layer checks

| Layer | Command (in `studio/` unless noted) | Needs | Checks | Does not check |
|---|---|---|---|---|
| Repository offline tests, 14 | `python -m unittest discover -s tests -v` (in the project root) | Python standard library only | Python syntax (`ast.parse`) across `studio/`, `tools/` and `tests/`; `cad_runner.validate_code` static allow-list on all 15 Chinese and 15 English reference scripts and forbidden constructs; no Chinese leftovers in `cad_examples_en/`; 15 scenarios across 2 industry groups and 30 cached GPT-6 JSON responses; `infra/main.bicep`, `infra/*.ps1`, `.env.example`, pinned `constraints.txt` and `tools/vendor_three.py` (15 SHA-256 hashes); test-count parity (88 Python, 39 Node) and bilingual `docs/` backlinks | FastAPI runtime, real OCCT execution, browser rendering, or Azure APIs |
| Python unit and contract tests, 88 | `python -m unittest discover -s tests -p "test_*.py"` | the venv; the 15 reference solids from `pregen_cad.py` | output contracts and parsing, SSE events and heartbeats, sign-in and sessions, input limits, the server-managed connection (no key reaches the browser), the CAD allow-list, the retry loop that feeds errors back, cancel and kill of the OCCT child, cached results served like live ones, the proposal `.docx`, a reasoning effort the deployment refuses (the 400 of 2026-11-14) sent as the next higher accepted value, a STEP answer that runs out of output tokens retried at a lower effort, the render styles and the presets of each style, the styles a card switches off, and the web search before **Installed in context** (a forced `web_search` call, a card's site limits, the scene and sources passed to the page, the card's own scene when the search fails) | a real model answer (mocked) and a real OCCT run (mocked), except that every reference script must pass the same allow-list as model output and have a fresh build |
| Node front-end tests, 39 | `node --test tests/test_connection.cjs tests/test_viewer_bridge.cjs` | Node.js 18+, three.js from `tools/vendor_three.py` | connection dialog in server-managed mode, render-ready detection from real WebGL draw calls, failure reporting, PNG and GLB export rules, quad-view layout and framing, animation frames that never get a timestamp earlier than the moment they run | real WebGL pixels (the canvas is simulated) |
| Real OCCT build, 15 solids | `python pregen_cad.py`, then `python pregen_cad.py --lang en` | the venv | every reference script runs through `cad_runner.run_script` and writes STEP, STL, GLB and `parts.json`; the English build has the same solids under English names | CadQuery scripts written by GPT-6 (those only run live) |
| Browser check, 23 steps | `python tests/check_workspace_browser.py --headless --output <dir>` with the studio on `127.0.0.1:8015` (below) | Edge, `requirements-dev.txt` | the served files equal the source; a scenario opens with its pre-generated STEP solid; ambient occlusion darkens the part; shading, section, isolation and both exports work; English UI; 390 px narrow screen; a scene written to the current prompt renders through the same bridge; no request reaches a model endpoint | GPU rendering (it uses software WebGL); a live model result |
| Engineering renders, 15 | `python pregen_engineering.py <ids> --out <dir> --no-install` | Edge, `requirements-dev.txt`, the solids from `pregen_cad.py` | each STEP mesh renders with no unmatched part, and the silhouette IoU between the picture and the STEP from the same camera | the gpt-image render (that one needs Azure) |
| Deployment, end to end | `./infra/up.ps1`, `./infra/verify.ps1 -Full`, `./infra/down.ps1` in the repository root (README steps 2, 3 and 5) | an Azure subscription with quota (README [Steps](../README.md#steps)), Azure CLI, PowerShell 7.3 | every resource is created from `infra/main.bicep` in a new resource group; the VM installs the studio from the repository and serves HTTPS with a Let's Encrypt certificate; through that address: health, the HTTP redirect, a wrong password refused, sign-in, the 15 scenarios, the pre-generated solid of every scenario in both languages, one GPT-6 call with the VM's managed identity, a live **Generate STEP** with its STEP file downloaded and one gpt-image concept picture; the removal leaves no resource group and no soft-deleted AI resource | the browser UI on the VM (the browser check covers the same pages locally), a live three.js page, **Photoreal render** and the proposal; the cost |
| Hosted-agent deployment, end to end | `./infra/up-hosted.ps1`, `./infra/verify.ps1 -Full`, `./infra/down.ps1` in the repository root (README steps 2b, 3 and 5) | as above, plus a region with Foundry hosted agents and Python 3.10 or later | every resource is created from `infra/hosted.bicep` in a new resource group; the three images are built in its registry (the 15 reference solids inside the data image); the agent version runs; the web front answers over HTTPS and one GPT-6 call succeeds through the agent; then the same checks as above through the web front's address, with the GPT-6 call and **Generate STEP** running in the agent | the browser UI through the web front (checked by a seven-step walkthrough, README [Result 6](../README.md#result-6-the-studio-as-a-microsoft-foundry-hosted-agent)), the Responses protocol; load; the cost |
| Live checks, manual | **Call GPT-6 live**, **Photoreal render** in each **Style** (**Installed in context** also searches the web), **Proposal (.docx)** in the UI | a deployment (README step 2) | the real model path end to end | not automated; each click costs tokens. `verify.ps1 -Full` covers **Generate STEP** and the concept picture |

### Repository offline tests

Run from the project root (`Agents/Thermal-3D-Modeling-Studio`), with standard-library Python only:

```powershell
python -m unittest discover -s tests -v
```

Expected: `Ran 14 tests in ...s` and `OK`.

| Test class | Tests | What it asserts |
|---|---|---|
| `PythonSyntaxAndAllowListTests` | 4 | every `.py` file under `studio/`, `tools/` and `tests/` parses with `ast.parse`; all 15 Chinese and 15 English reference scripts pass `cad_runner.validate_code`; forbidden imports/calls (`os`, `open`, `exec`, `exporters`, `__class__`) are rejected and `extract_code` strips sentinels/fences; `cad_examples_en/*.py` carry no Chinese fragments and its JSON tables parse |
| `ScenarioAndCacheParityTests` | 3 | `studio/scenarios.py` defines 15 unique scenarios in 2 industry groups (`thermal`, `notebook`); `studio/cache/` holds 30 valid `gpt-6-astra` JSON files (Chinese and English per scenario); `cad_examples/` and `cad_examples_en/` match those 15 IDs, `coldplate.py` defines `320 × 180 × 12` mm with 6 channels, `module.py` defines 20 heat-exchanger plates, and the cold-plate fixture holds 4 parts |
| `InfraAndConfigTests` | 4 | `infra/main.bicep` enforces `disableLocalAuth: true`, `gpt-6-astra` `2026-09-03`, `gpt-image-2.5-sunburst` `2026-09-08`, Cognitive Services OpenAI User RBAC, Trusted Launch and ports 443/80; `infra/hosted.bicep` keeps local auth off, the registry's admin user off, the web front HTTPS-only and the AcrPull, Foundry Agent Consumer and Cognitive Services OpenAI User roles; `infra/` scripts (including `up-hosted.ps1`, `deploy_agent.py` and `requirements-deploy.txt` with pinned `azure-ai-projects` and `azure-identity`) and defaults (`Gpt6Capacity = 100`, `ImageCapacity = 2`) are present; `.env.example` and `constraints.txt` match documented pins; `tools/vendor_three.py` pins 15 files of three.js `0.160.0` matching `studio/deploy/vendor_three.sh` |
| `StudioTestsAndDocsParityTests` | 3 | `studio/tests/test_*.py` contains 88 unit test methods (24 + 55 + 9) and `studio/tests/*.cjs` contains 39 Node tests (17 + 22); every `docs/*.md` has its `_CN.md` twin and links back to the README; `README.md` and `README_CN.md` carry the verified project counts |

### Browser check

```powershell
$env:PORTAL_USERNAME = 'preview'; $env:PORTAL_PASSWORD = 'local-ui-test-only'
$env:AOAI_ENDPOINT = 'https://example.invalid'; $env:AOAI_REASONING_EFFORT = 'low'
Start-Process python -ArgumentList '-m','uvicorn','app:app','--host','127.0.0.1','--port','8015'
python tests/check_workspace_browser.py --headless --output $env:TEMP\studio-browser-check
```

Expected: 23 `PASS <step>` lines and `{"status": "PASS", "checks": 23, ...}`. The check fails if any request reaches `/api/generate`, `/api/cad`, `/api/render`, `/api/concept` or `/api/proposal` (the one `/api/cad` it needs is answered inside the browser from `tests/fixtures/`). Stop the server afterwards.

### Engineering renders

```powershell
python pregen_engineering.py aidc aps cdu coldplate drawing2d exv fourway mchx module nb_assembly_line nb_chassis_mold nb_packing nb_thermal thermal_sim vehicle_tms --out $env:TEMP\studio-engineering --no-install
```

Expected: one JSON line per scenario with `"ok": true` and an `iou_pct`. Without `--no-install` the pictures also go to `render_cache/<id>/`, where the studio's render tab picks them up.
