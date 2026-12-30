# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md) · [How the studio works](HOW_IT_WORKS.md)

Seven layers, from cheapest to most expensive. The first layer needs only Python's standard library; the first four need no Azure account; the browser check and the engineering renders need Microsoft Edge; only the deployment and the live checks create Azure resources or call a model, and cost money.

## What each layer checks

| Layer | Command (in `studio/` unless noted) | Needs | Checks | Does not check |
|---|---|---|---|---|
| Repository offline tests, 15 | `python -m unittest discover -s tests -v` (in the project root) | Python standard library only | Python syntax (`ast.parse`) across `studio/`, `tools/` and `tests/`; the `cad_runner.validate_code` allow-list on the 40 saved and the 32 reference scripts, and on forbidden constructs; no Chinese leftovers in the English scripts; 20 scenarios in 3 groups with 40 saved 3D pages made by `gpt-6.3-astra`; `infra/main.bicep`, `infra/*.ps1`, `.env.example`, pinned `constraints.txt` and `tools/vendor_three.py` (15 SHA-256 hashes); test-count parity (104 Python, 43 Node) and bilingual `docs/` backlinks | FastAPI runtime, real OpenCascade runs, browser rendering, or Azure APIs |
| Python unit and contract tests, 104 | `python -m unittest discover -s tests -p "test_*.py"` | the venv; the solids of the 20 saved examples from `pregen_cad.py` | output contracts and parsing, SSE events and heartbeats, sign-in and sessions, input limits, the server-managed connection (no key reaches the browser), the CAD allow-list, the loop that feeds errors and self-check faults back, the version with the fewest faults delivered when no version is clean, a check that cannot be made never costing the finished solid, a kernel crash told apart from a script error, cancel and kill of the OpenCascade child, saved results served like live ones, the proposal `.docx`, a refused reasoning effort sent as the next accepted value, an answer that runs out of output tokens retried at a lower effort, an answer the service broke off asked again in the same task, a solid that is the mirror image of its page sent back, the render styles, the web search before **Installed in context**, and every live route relayed to the hosted agent | a real model answer (mocked) and a real OpenCascade run (mocked), except that every saved script must pass the same allow-list as model output and have a fresh build |
| Node front-end tests, 43 | `node --test tests/test_connection.cjs tests/test_viewer_bridge.cjs` | Node.js 18+, three.js from `tools/vendor_three.py` | connection dialog in server-managed mode, render-ready detection from real WebGL draw calls, the surface points sent along with it, failure reporting, PNG and GLB export rules, quad-view layout and framing, animation frames that never get a timestamp earlier than the moment they run | real WebGL pixels (the canvas is simulated) |
| Real OpenCascade build, 20 solids | `python pregen_cad.py`, then `python pregen_cad.py --lang en` | the venv | every script GPT-6.3 wrote for a saved example runs through `cad_runner.run_script` and writes STEP, STL, GLB and `parts.json`; the English script builds the same parts, faces and sizes, with volume and area within 0.01 %, under English names | scripts of live requests (those run only live) |
| Browser check, 23 steps | `python tests/check_workspace_browser.py --headless --output <dir>` with the studio on `127.0.0.1:8015` (below) | Edge, the project root's `requirements-dev.txt` | the served files equal the source; a scenario opens with its pre-generated STEP solid; ambient occlusion darkens the part; shading, section, isolation and both exports work; English UI; 390 px narrow screen; a page an earlier model wrote without the studio's material library gets the same look, and one written to the current prompt renders through the same bridge; no request reaches a model endpoint | GPU rendering (it uses software WebGL); a live model result |
| Engineering renders, 20 | `python pregen_engineering.py <ids> --out <dir> --no-install` | Edge, the project root's `requirements-dev.txt`, the solids from `pregen_cad.py` | each STEP mesh renders with no unmatched part, and the silhouette IoU between the picture and the STEP from the same camera | the gpt-image render (that one needs Azure) |
| Deployment, end to end | `./infra/up.ps1`, `./infra/verify.ps1 -Full`, `./infra/down.ps1` in the repository root (README steps 2, 3 and 5) | an Azure subscription with quota (README [Steps](../README.md#steps)), Azure CLI, PowerShell 7.3 | every resource is created from `infra/main.bicep` in a new resource group; the VM installs the studio from the repository and serves HTTPS with a Let's Encrypt certificate; through that address: health, the HTTP redirect, a wrong password refused, sign-in, the 20 scenarios, the pre-generated solid of every scenario in both languages, one model call with the VM's managed identity, a live **Generate STEP** with its STEP file downloaded and one gpt-image concept picture; the removal leaves no resource group and no soft-deleted AI resource | the browser UI on the VM (the browser check covers the same pages locally), a live three.js page, **Photoreal render** and the proposal; the cost |
| Hosted-agent deployment, end to end | `./infra/up-hosted.ps1`, `./infra/verify.ps1 -Full`, `./infra/down.ps1` in the repository root (README steps 2b, 3 and 5) | as above, plus a region with Foundry hosted agents and Python 3.10 or later | every resource is created from `infra/hosted.bicep` in a new resource group; the three images are built in its registry (the solids of the 20 saved examples inside the data image); the agent version runs; the web front answers over HTTPS and one model call succeeds through the agent; then the same checks as above through the web front's address, with the model call and **Generate STEP** running in the agent | the browser UI through the web front (checked by a seven-step walkthrough, README [Result 6](../README.md#result-6-the-studio-as-a-microsoft-foundry-hosted-agent)), the Responses protocol; load; the cost |
| Live checks, manual | **Call GPT-6.3 live**, **Photoreal render** in each **Style** (**Installed in context** also searches the web), **Proposal (.docx)** in the UI | a deployment (README step 2) | the real model path end to end, the self-check of a page included | not automated; each click costs tokens. `verify.ps1 -Full` covers **Generate STEP** with its self-check and the concept picture |

Versions used for the two deployments of 26 December 2026: CadQuery `2.8.0` (`cadquery-ocp` `7.9.3.1.1`), Azure CLI `2.91.0` and PowerShell `7.7.0` on Windows 11.

How often the self-check judges right was measured on a deployment, not by these tests: README [Result 7](../README.md#result-7-the-self-check).

### Repository offline tests

Run from the project root (`Agents/Thermal-3D-Modeling-Studio`), with standard-library Python only:

```powershell
python -m unittest discover -s tests -v
```

Expected: `Ran 15 tests in ...s` and `OK`.

| Test class | Tests | What it asserts |
|---|---|---|
| `PythonSyntaxAndAllowListTests` | 4 | every `.py` file under `studio/`, `tools/` and `tests/` parses with `ast.parse`; the 16 Chinese and 16 English reference scripts pass `cad_runner.validate_code`; forbidden imports and calls (`os`, `open`, `exec`, `exporters`, `__class__`) are rejected and `extract_code` strips sentinels and fences; `cad_examples_en/*.py` carry no Chinese fragments and its JSON tables parse |
| `ScenarioAndCacheParityTests` | 4 | `studio/scenarios.py` defines 20 unique scenarios in 3 groups (`thermal`, `notebook`, `general`); `studio/cache/` holds 40 valid `gpt-6.3-astra` pages (Chinese and English per scenario) and the page names that model; `cad_saved/` and `cad_saved_en/` hold a script and its record for every scenario, each script passes the allow-list; the reference scripts belong to scenarios, `coldplate.py` defines `320 × 180 × 12` mm with 6 channels, `module.py` defines 20 heat-exchanger plates, and the cold-plate fixture holds 4 parts |
| `InfraAndConfigTests` | 4 | `infra/main.bicep` enforces `disableLocalAuth: true`, `gpt-6.3-astra` `2026-12-11`, `gpt-image-2.5-sunburst` `2026-09-08`, Cognitive Services OpenAI User RBAC, Trusted Launch and ports 443/80; `infra/hosted.bicep` keeps local auth off, the registry's admin user off, the web front HTTPS-only and the AcrPull, Foundry Agent Consumer and Cognitive Services OpenAI User roles; `infra/` scripts (including `up-hosted.ps1`, `deploy_agent.py` and `requirements-deploy.txt` with pinned `azure-ai-projects` and `azure-identity`) and defaults (`Gpt6Capacity = 100`, `ImageCapacity = 2`) are present; `.env.example` and `constraints.txt` match documented pins; `tools/vendor_three.py` pins 15 files of three.js `0.160.0` matching `studio/deploy/vendor_three.sh` |
| `StudioTestsAndDocsParityTests` | 3 | `studio/tests/test_*.py` contains 104 unit test methods (37 + 58 + 9) and `studio/tests/*.cjs` contains 43 Node tests (17 + 26); every `docs/*.md` has its `_CN.md` twin and links back to the README; `README.md` and `README_CN.md` carry the verified project counts |

### Browser check

```powershell
python -m pip install -r ../requirements-dev.txt
$env:PORTAL_USERNAME = 'preview'; $env:PORTAL_PASSWORD = 'local-ui-test-only'
$env:AOAI_ENDPOINT = 'https://example.invalid'; $env:AOAI_REASONING_EFFORT = 'low'
Start-Process python -ArgumentList '-m','uvicorn','app:app','--host','127.0.0.1','--port','8015'
python tests/check_workspace_browser.py --headless --output $env:TEMP\studio-browser-check
```

Expected: 23 `PASS <step>` lines and `{"status": "PASS", "checks": 23, ...}`. The check fails if any request reaches `/api/generate`, `/api/cad`, `/api/render`, `/api/concept` or `/api/proposal` (the one `/api/cad` it needs is answered inside the browser from `tests/fixtures/`). Stop the server afterwards.

### Engineering renders

```powershell
python pregen_engineering.py (Get-ChildItem cad_saved/*.py).BaseName --out $env:TEMP\studio-engineering --no-install
```

Expected: one JSON line per scenario with `"ok": true` and an `iou_pct`. Then open `<id>_engineering_cad.png`: the cyan STEP outline must lie on the part. `iou_pct` compares that outline with the part area a script cuts out of the picture. For a light part on the light backdrop, or an open one such as a bicycle, the cut-out is rough and the value low (17.6 for the cold plate, 52.8 for the mountain bike) although the part is in the right place. On a machine without a GPU one picture takes minutes; `--spp 48` is enough for this check. Without `--no-install` the pictures also go to `render_cache/<id>/`, where the studio's render tab picks them up.
