# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page documents what each check in this repository verifies, what the offline test suite asserts, and what is not covered offline.

## The three checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | every Python file parses; JSON, CSV, `SKILL.md`, slide previews, diagrams, and WAV/transcript artifacts match expected schemas; evaluation outputs and root READMEs preserve redaction boundaries; summary counts and per-tool metrics in the README match the raw evaluation files | that live Azure APIs or `@azure/mcp@latest` accept requests today |
| Live 63-tool MCP evaluation | `node scripts/run_full_value_evaluation.js` | Azure CLI login (`az login`), Node.js 18+ (`npx`), a subscription ID replacing `YOUR-SUBSCRIPTION-ID` in the script | how `@azure/mcp@latest` responds on your subscription for every top-level tool under the read-only safety filter | write or deployment behavior (destructive commands are blocked by design) |
| Diagram regeneration (optional) | `python images/generate_diagrams.py` | Python 3 + `Pillow` | PNG diagrams regenerate cleanly from script | that static diagram labels match newer upstream repository counts |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 18 tests make no network calls, start no MCP server, and require no third-party Python packages. Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the command above took 0.47 s to 0.86 s from start to exit, and unittest reported 0.09 s to 0.45 s.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestPythonSyntax` | 3 | all Python files in the project parse with `ast.parse`; `skill-demos/mcp-builder/evaluation_mcp_server.py` defines the 5 `eval_*` tools with `readOnlyHint: True` and an embedded fallback matching `full_value_evaluation.json`; `skill-demos/sdk-python/07_pydantic_models.py` defines `AgentBase`, `AgentCreate`, `AgentUpdate`, `AgentResponse` and uses `@field_validator` |
| `TestDataAndSkillArtifacts` | 6 | all JSON files parse (or are valid Git LFS pointers); `skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md` carries required YAML frontmatter (`name`, `description` with `USE FOR:` and `DO NOT USE FOR:`, `compatibility`) and required sections; `skill-demos/foundry-source-deploy/agent-code/metadata.json` declares `kind=hosted`, `runtime=python_3_13`, `remote_build`; `evaluation-podcast.wav` is 24 kHz 16-bit mono (~126 s) and its transcript has 10 turns; all 14 slide previews and 5 PNG diagrams exist with valid PNG headers; `full_value_matrix.csv` has 9 expected columns and 63 unique tools |
| `TestRedactionBoundary` | 3 | `evaluation/results/` and `evaluation/cli_baseline/` retain redaction placeholders and contain no unredacted subscription/tenant/object GUIDs (excluding the public Azure built-in RoleDefinition GUID `25fbc0a9-bd7c-42a3-aa1a-3b75d497ee68`); root `README.md` and `README-CN.md` contain no raw GUIDs or legacy 8-hex prefixes; `scripts/*.js` contain no live subscription GUIDs |
| `TestEvidenceParity` | 6 | `full_value_evaluation.json` (`summary` and 63 `records`), `full_value_matrix.csv`, and `full_value_summary.md` all match (`45 EXECUTED`, `9 SCHEMA_VERIFIED`, `5 TOOL_ERROR`, `2 BLOCKED_UNSAFE`, `2 FAILED`); run timestamps match `2026-05-12` and 64 s elapsed time; 12 representative tool latencies and output lengths match both `README.md` and `README-CN.md`; skill demo deliverables match cited counts (5.7/10 audit, 3 issues, 7 KQL queries, 16 learnings, 5 SDK directories); canonical counts and `docs/` links appear in both READMEs; `run_full_value_evaluation.js` retains its destructive-word blocklist and read-only preference list |

## What is not tested offline

- Live Azure MCP Server (`@azure/mcp@latest`) discovery and execution against an Azure subscription (covered by the 2026-05-12 recorded outputs in [docs/RESULTS.md](RESULTS.md) and `evaluation/results/`).
- Execution of `.cs`, `.java`, `.rs`, and `.ts` SDK samples or optional Python third-party imports (`mcp`, `pydantic`, `fastapi`, `azure.*`, `python-pptx`, `Pillow`).
- Foundry Source Code Deploy (`skill-demos/foundry-source-deploy/deploy.sh`), Entra Agent ID Graph `/beta` calls, and Azure OpenAI TTS/Realtime audio synthesis.
