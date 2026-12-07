# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what the offline check proves, what each test class asserts, how the reported numbers map back to source files in this folder, and what has not been tested locally.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3 standard library (plus optional `node` for `node --check`) | directory and bilingual file structure, `scripts/aoai-proxy.js` syntax/defaults/placeholder hygiene and header/path rewrite rules, README-to-source number parity, bilingual structural parity, and relative link/anchor resolution across root and `docs/` pages | live Azure Linux VM provisioning, Docker/k3s sandbox launch, or live Azure OpenAI responses |
| Proxy JavaScript syntax check | `node --check scripts/aoai-proxy.js` | Node.js | `scripts/aoai-proxy.js` parses cleanly with no syntax errors | upstream Azure OpenAI authentication or APIM policy behavior |
| Live Azure VM and AOAI verification | Steps 2 to 4 in [README](../README.md#steps) | Azure Linux VM (Ubuntu 24.04, 4 vCPU, 8 GB RAM, 40 GB+ disk), Docker, Node.js 22.16+, Azure OpenAI endpoint and key | NemoClaw installation, OpenShell sandbox start, `scripts/aoai-proxy.js` forwarding, and OpenClaw agent response via Azure OpenAI GPT-5.4 | enterprise multi-user isolation or production readiness (NemoClaw is Alpha software) |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

The 20 tests use only the Python standard library (`unittest`, `pathlib`, `re`, `shutil`, `subprocess`, `urllib.parse`). They make no network calls, require no Azure credentials, and do not modify any file in the repository.

| Test class | Tests | What it asserts |
|---|---|---|
| `RepositoryStructureTests` | 4 | both `README.md` and `README-CN.md` exist at root (without a competing `README_CN.md`); `docs/GUIDE.md`, `docs/GUIDE_CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` exist with required backlinks (`../README-CN.md` and `../README.md` in Chinese docs); the merged chapter `Pi-Agent-OpenClaw-Architecture/` keeps its three files (`README.md`, `README-CN.md`, `EXTERNAL-SOURCES.md`); `scripts/aoai-proxy.js` exists and decodes as UTF-8 |
| `ProxyScriptStaticTests` | 5 | records that `scripts/aoai-proxy.js` opens with a JSDoc comment (no shebang, invoked with `node scripts/aoai-proxy.js`); checks default constants (`AOAI_BASE` placeholder `https://<your-aoai-resource>.openai.azure.com`, `AOAI_PATH_PREFIX=/openai`, `AOAI_API_VERSION=2025-04-01-preview`, `AOAI_MODEL=gpt-5.4`, `PROXY_PORT=9100`) and confirms no real secret is embedded; checks that only Node.js built-in modules (`http`, `https`, `url`) are required; verifies Bearer-to-`api-key` translation, `authorization`/`connection` header removal, and HTTP 502 error handling; runs `node --check scripts/aoai-proxy.js` when `node` is on `PATH` (falling back to balanced-delimiter checks otherwise) |
| `ProxyRoutingSimulationTests` | 5 | verifies the exact path and header rewrite branches extracted from `scripts/aoai-proxy.js`: `/v1/chat/completions` and `/chat/completions` map to `/openai/deployments/{AOAI_MODEL}/chat/completions?api-version=...`, `/v1/responses` and `/responses` map to `/openai/responses?api-version=...`, `/v1/models` and `/models` map to `/openai/models?api-version=...`, fallback paths strip leading `/v1` and append `api-version` with `?` or `&`, and `Authorization: Bearer <token>` maps to `api-key: <token>` |
| `EvidenceNumberParityTests` | 4 | every multi-digit or decimal number in the numbered Results summary of `README.md` and `README-CN.md` appears in the project's source documents (`docs/GUIDE.md`, `docs/GUIDE_CN.md`, `scripts/aoai-proxy.js`, `Pi-Agent-OpenClaw-Architecture/README.md`, `Pi-Agent-OpenClaw-Architecture/README-CN.md`); key NemoClaw VM/disk/version numbers remain intact in `docs/GUIDE.md`; key Pi/OpenClaw measured numbers remain intact in `Pi-Agent-OpenClaw-Architecture/README.md`; `README.md` and `README-CN.md` match in heading counts, table shapes, and fenced code blocks |
| `DocsBacklinkAndAnchorTests` | 2 | every relative file link and `#anchor` link in `README.md` and `README-CN.md` resolves to an existing file, directory, or heading; every relative link across `docs/GUIDE.md`, `docs/GUIDE_CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` resolves and links back to the root README |

## What is not tested offline

- **Live NemoClaw and OpenShell runtime.** Installing Docker, running `https://www.nvidia.com/nemoclaw.sh`, building the ~3.8 GB sandbox image, starting the k3s OpenShell gateway, and enforcing Landlock/seccomp/netns policies require a Linux VM with root privileges and Docker.
- **Live Azure OpenAI and APIM forwarding.** `ProxyRoutingSimulationTests` checks the translation rules against `scripts/aoai-proxy.js` without opening external HTTPS connections.
- **Live Pi and OpenClaw runs.** The hands-on checks in [`../Pi-Agent-OpenClaw-Architecture/README.md`](../Pi-Agent-OpenClaw-Architecture/README.md) (`257` npm packages, `23` providers, `833` models, GPT-5.4 APIM test, `fibonacci(10) = 55`) are April 2026 recorded evidence and are not re-executed offline.
