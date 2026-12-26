# Hosted edition: the studio as a Microsoft Foundry hosted agent

The studio normally runs on one VM (nginx, then `uvicorn app:app`). This folder runs the same `app.py`, unchanged, as a
**Microsoft Foundry hosted agent**, with a small web front on Azure Container Apps for the browser. It was built and
measured on 13 December 2026 in one subscription; `infra/up-hosted.ps1` deploys it in yours (main README, Steps).

## Why two parts

A hosted agent's endpoint accepts Microsoft Entra tokens only and forwards no cookie, so a browser cannot open it. The
page, the sign-in and the saved examples therefore stay in a web front; everything that calls a model or runs
OpenCascade moves into the agent.

```mermaid
flowchart LR
    B[Browser] -->|HTTPS, session cookie| F["Web front<br/>Azure Container Apps<br/>app.py + gateway.py"]
    F -->|"POST invocations<br/>Entra token of the front's identity<br/>one agent session per signed-in browser"| G[Foundry gateway]
    O["Another agent, an app,<br/>the Foundry playground"] -->|"POST responses<br/>Entra token"| G
    subgraph S["Hosted agent thermal-3d-studio: one sandbox per session"]
        H["agent_main.py<br/>port 8088<br/>Invocations + Responses"] -->|loopback| A["app.py (unchanged)<br/>port 3005"]
        A --> C["cad_runner.py<br/>CadQuery + OpenCascade<br/>STEP, STL, GLB in $HOME/cad_out"]
    end
    G --> H
    A -->|"Entra token of the agent's own identity"| M["Model deployments<br/>GPT-6.3 Astra, gpt-image-2.5,<br/>MAI-Image"]
```

| Part | Runs | Does |
|---|---|---|
| Web front | Azure Container Apps, `STUDIO_ROLE=front` | serves the page, signs visitors in, serves the saved examples; sends every live route to the agent |
| Hosted agent | Foundry Agent Service, image-based, 4 vCPU / 8 GiB | generation, STEP, renders, concept image, proposal, STEP downloads; each session has its own sandbox |
| Models | Foundry model deployments | called by the agent's own Entra identity; no key anywhere |

## Files

| File | Role |
|---|---|
| `agent_main.py` | the agent host. Invocations: a JSON envelope `{method, path, query, json, user, role}` is replayed against `app.py` on the loopback interface and the answer is streamed back. Responses: one request in plain language runs Track A, then Track B, and leaves the files in the session |
| `studio_boot.py` | starts `app.py` inside the agent: model tokens from the agent's identity, and the signed-in user taken from the relay instead of a cookie |
| `gateway.py`, `front_main.py` | the web front: `app.py` plus a middleware that sends live routes to the agent's Invocations endpoint |
| `start.py` | container entry; `STUDIO_ROLE=front` selects the web front, otherwise the agent |
| `Dockerfile.base`, `Dockerfile.data`, `Dockerfile` | three layers: dependencies (with the GL and X11 libraries OpenCascade needs), shipped data, code |
| `build_data.sh` | runs in the data layer: fetches three.js (every file checked against its pinned SHA-256 by `tools/vendor_three.py`) and builds the STEP solids of the 20 saved examples from `cad_saved/` when the build context lacks them, as a clean clone does |
| `requirements-hosted.txt` | the agent protocol hosts (`azure-ai-agentserver-*`) |

`app.py`, `cad_runner.py`, `scenarios.py` and `proposal.py` are not modified. Two adjustments live in `studio_boot.py`
and would move into `app.py` if this edition replaces the VM: the credential chain and the trusted relay header.

## Deploy

`infra/up-hosted.ps1` creates every resource in one resource group, builds the three images in the registry, creates
the agent version and the web front, and checks one model call through the front. `infra/verify.ps1` checks the
deployment from the outside and `infra/down.ps1` removes it; the main README's Steps give the commands and what you see.

## What was measured (13 December 2026, one run each unless stated)

| Question | Result |
|---|---|
| Does CadQuery run in a hosted agent? | Code-based deployment: no, `import cadquery` fails with `libGL.so.1: cannot open shared object file`. Image-based deployment: yes; the reference cold plate builds in 14.8 s (STEP 1,210,133 bytes, 283 faces) |
| How long can one response stream? | 665.8 s completed normally (the longest tried) |
| How large a request does the gateway carry? | 16 MiB accepted (the largest tried); the studio's own limit is 11.5 million characters |
| How large a response? | 32 MiB binary and one 12 MiB SSE event, both intact (the largest tried) |
| Does the gateway pass the studio's status codes and headers? | Yes: 401, 404, 422, 500 and `Content-Disposition` arrive unchanged; `Cookie` and other request headers do not (`x-client-*` do) |
| Which identity calls the models? | The agent's own instance identity; it needs `Cognitive Services OpenAI User` on the model resource |
| Browser run, same seven steps as on the VM | 7 of 7 passed in 191.1 s: live generation 95.0 s, Generate STEP 55.7 s (OpenCascade 7.3 s), photoreal render 19.3 s |
| One request on the Responses endpoint | completed in 200.3 s; STEP of 987,730 bytes downloaded through the Session Files API |
| The live routes the browser run does not click | 5 of 5 passed through the front: concept image with gpt-image (23.3 s) and with MAI (23.5 s), MAI render (21.7 s), the "installed" render with a live web search for its scene (33.0 s, search 10.5 s), the .docx proposal (18.2 s, 38,511 bytes) |
| Can another identity use a visitor's session? | No. A session the front's identity created, with its compute still running, answered 403 `session_not_accessible` to a second identity that holds Foundry User, for an invocation and for a file listing; that identity's own session answered 200 |
| Can mainland China carriers reach the front? | Public test nodes, one HTTPS request each, 13 December 22:35 (UTC+8): China Mobile 4 of 4, China Unicom 3 of 3, China Telecom 3 of 3 answered. The VM edition's `cloudapp.azure.com` name in East Asia at the same time: China Mobile 0 of 4, Unicom 3 of 3, Telecom 3 of 3 |
| What do the compute parts cost at list price? | Agent session (4 vCPU / 8 GiB): 0.54 USD per hour while its compute runs, so a 10-minute visit plus the 30-minute idle timeout is 0.36 USD. Front (1 vCPU / 2 GiB, always on): 23 to 78 USD per 720-hour month (idle rate to active rate). The VM (D4as v5, East Asia): 171 USD per month. Azure Retail Prices API, read 13 December 2026; model tokens are the same in both editions |
| What does the extra hop cost per request? | 0.33 s: median 0.38 s for a request relayed to the agent against 0.05 s for one the front answers itself (15 alternating pairs, no model call, front in East Asia, agent in Sweden Central) |

## Limits and what was not tested

- One browser run and one Responses run; no load test. Each signed-in browser opens its own agent session (4 vCPU / 8 GiB
  while active), which isolates visitors and bills per active session.
- A session's compute stops after 30 minutes without a call. Checked once: after 1,913 s idle the next call answered in
  4.9 s (the platform reported `resume`, the studio process inside was new) and the STEP file written before the pause
  came back byte for byte (987,730 bytes, same SHA-256).
- The first call of a new session took 5.1 s (probe) and 6.1 s (through the front) before the studio answered.
- East Asia is not in the documented list of regions for hosted agents (Microsoft Learn, read 13 December 2026); the agent
  runs in Sweden Central and the front in East Asia. A new Container Apps environment could not be created in Sweden
  Central that evening ("unavailable at this time due to high demand in the current region").
- The front's `/api/me` statistics count nothing: the counters live in each agent session.
- Publishing to Teams or Microsoft 365 Copilot and the Activity and A2A protocols were not tried.
