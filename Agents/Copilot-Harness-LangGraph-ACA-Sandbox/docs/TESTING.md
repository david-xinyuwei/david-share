# Testing: what each script does, what `verify.ps1` checks, and what the offline tests check

[README](../README.md) · [中文](TESTING_CN.md)

## Scripts

| Script | What it does | Calls Azure |
|---|---|---|
| [`infra/up.ps1`](../infra/up.ps1) | 1 preflight: Azure CLI and Bicep, the signed-in account, resource providers, sandbox groups offered in the region, both models offered as Global Standard, free quota, Python 3.13 or later; 2 a Python environment for `tools/` in the state folder; 3 resource group; 4 `main.bicep`; 5 `tools/sbx.py create`, `push`, `install`; 6 `tools/sbx.py lock`; 7 `tools/sbx.py hello`. Writes `outputs.json` and a receipt `up-<time>.json` with each step's status | yes, creates resources; step 7 is one model call |
| [`infra/verify.ps1`](../infra/verify.ps1) | runs `tools/sbx.py verify` and writes `verify-<time>.json`; the exit code is 0 only when every check passes. `-Full` adds the blocked request and the conversation across a stop | yes: one harness turn; with `-Full` four more turns, and the sandbox is stopped and resumed once |
| [`infra/down.ps1`](../infra/down.ps1) | `-Preview` lists what would be deleted. Without it: asks for the resource group's name (`-Yes` skips the question), deletes the group, purges the soft-deleted Foundry resource, checks that nothing is left. Writes `down-<time>.json` | yes, deletes (not with `-Preview`) |
| [`tools/sbx.py`](../tools/sbx.py) `create`, `push`, `install`, `lock`, `hello` | the five parts of the installation: create the sandbox or keep the one in `sandbox.json`; upload `app/` and compare SHA-256 inside the sandbox; a Python environment, the pinned packages and one start of the Copilot runtime; the egress policy, read back; one model call with the managed identity | yes, the sandbox data plane |
| `tools/sbx.py verify`, `ask`, `status`, `egress`, `stop`, `resume`, `delete` | the checks below; one turn of the long-running conversation; the sandbox's state, ports, policy and conversation process; the hosts in the egress decision log; stop, resume and delete the sandbox | yes, the sandbox data plane; `verify` and `ask` call the models |
| [`tools/sbx.ps1`](../tools/sbx.ps1) | runs `tools/sbx.py` with the Python environment and the state folder of a deployment | as the command it runs |
| [`app/run_once.py`](../app/run_once.py) | inside the sandbox: `ping` starts the Copilot runtime; `hello`, `run` and `ask` send one question to a new harness session and write a record | the models, from the sandbox |
| [`app/serve.py`](../app/serve.py) | inside the sandbox: one harness session behind `127.0.0.1:8080`, `GET /health` and `POST /turn` | the models, from the sandbox |

All scripts on your machine sign in with the Azure CLI: `az` itself, and `AzureCliCredential` in `tools/sbx.py`. Inside the sandbox the application signs in with the sandbox group's managed identity. No script reads or writes a key.

## Checks of `infra/verify.ps1`

Each check is `PASS` or `FAIL` in the receipt. The first 14 always run; the last 9 run with `-Full`.

| Check | Passes when |
|---|---|
| sandbox is running | the platform reports the state `Running` (a stopped sandbox is resumed first) |
| no port of the sandbox is open | the platform's document of the sandbox lists no port |
| egress policy: default Deny, only the model endpoint and the listed hosts allowed | the policy read back from the platform has the default action `Deny` and `Allow` rules for exactly the model endpoint and the hosts of `-AllowHost` |
| a host that is not on the list is refused from inside the sandbox | `curl` to `https://example.com` from inside the sandbox prints HTTP 403 |
| the rates API answers from inside the sandbox | `curl` to the Frankfurter API prints HTTP 200 |
| the model endpoint is reachable from inside and refuses a call without a token | `curl` to the model endpoint without a token prints HTTP 401 |
| turn completed without an error | the harness turn on the default question has an answer and no error |
| harness called FX Desk through the in-process tool | the tool `ask_fx_desk` completed, and the LangGraph graph ran in the same process |
| FX Desk answered with a rate date | FX Desk's answer contains a date |
| the LangGraph graph ran its own rate tool | the graph's log has a record of `convert_amount` or `get_reference_rates` |
| file written in the workspace with USD and CNY rows | `mdf_fx.csv`, read from the workspace folder after the turn, has the header `currency,rate,amount,rate_date` and rows for USD and CNY |
| every rate, amount and date in the file comes from FX Desk's answer | each rate and amount of those rows equals a number in FX Desk's answer, thousands separators ignored, and each date is one of its dates |
| file printed with the shell | a shell call of the turn completed and its output shows both rows |
| answer states the rate date and the source | the harness's answer contains FX Desk's rate date and names the European Central Bank |
| the harness's own rules refuse the request and the command does not run | `-Full`. Asked to run `curl` against `https://example.com`, a session with the rules of `app/policy.py` refuses at least one permission request, and no shell command runs |
| with the harness approving every request, the agent's shell command ran | `-Full`. The same question in a session that approves every permission request: the shell command completes |
| the sandbox answered that request with HTTP 403 | `-Full`. The command printed the status code 403 |
| the egress decision log lists the request as denied | `-Full`. The platform's decision log has a denied row for `example.com` that was not there before the question |
| turn 1 finished and called FX Desk | `-Full`. The first turn of a new conversation completed and used `ask_fx_desk` |
| sandbox stopped and resumed between the two turns | `-Full`. The platform reported `Stopped`, then `Running`, and both lie between the answer of turn 1 and the question of turn 2 on the controller's clock |
| turn 2 was served by the same process | `-Full`. Same process ID and start time as turn 1, and the turn counter went up by one |
| turn 2 called no tool | `-Full`. The second turn completed without a tool call |
| turn 2 repeats the USD amount and the rate date of turn 1 | `-Full`. The second answer contains the USD amount that FX Desk's tool computed in turn 1 and the rate date of the first answer |

The checks on a turn are functions of [`app/checks.py`](../app/checks.py); they read the record that the harness session wrote for that turn: tool calls with their results, model calls with their tokens, permission requests with the decisions, the LangGraph graph's own log.

## Offline tests

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m pytest -q tests
```

Expected: `23 passed`. No network, no sign-in, no Azure package: the tests import `app/policy.py`, `app/checks.py` and the pure functions of `tools/sbx.py`.

| Test file | Tests | Checks |
|---|---|---|
| [`tests/test_policy.py`](../tests/test_policy.py) | 5 | the permission rules: only the tool `ask_fx_desk`; files only inside the workspace folder, a sibling folder with the same prefix included among the refusals; shell commands that stay in the workspace are approved, among them the here-document the model used to write the file; commands that download, delete, install, name a web address or leave the folder are refused; every other kind of request, `url` among them, is refused |
| [`tests/test_sbx.py`](../tests/test_sbx.py) | 6 | pure functions of the controller: the allow-list puts the model endpoint first without repeats; the policy body denies by default; status codes and the last JSON line are parsed; the command line for `run_once.py`; and `continuity`, which tells a continuing conversation from a new one, from one that came back in an older state, and from one this machine did not start |
| [`tests/test_checks.py`](../tests/test_checks.py) | 12 | the checks of `verify.ps1` on the records of one real `verify.ps1 -Full` ([`tests/data/verify_full.json`](../tests/data/verify_full.json)): all pass on the saved records; then one fact is changed in a copy and the check that owns it must fail: a rate or a date FX Desk never gave; a turn that never reached the LangGraph agent; a missing file, a file that was not printed, a turn error; an approved request in the first layer; a status code other than 403 or a missing denied row in the second; another process, a restarted process, a stop that did not lie between the turns, a second turn with a tool call or another amount; a policy with one more host or default Allow; other status codes |

What the tests do not prove:

- Nothing about Azure, the Copilot runtime or the models. They prove that the rules and the checks decide as written; whether a deployment behaves so is what `verify.ps1` checks against it.
- `verify.ps1` checks one turn of one question. The model's path differs from turn to turn: it writes the file with its file tool in one turn and with a shell here-document in another. The checks look at the outcome, not at the path.
- The first-layer check shows that the rules refuse this one request. It does not show that no command exists that passes the rules and still asks for another host, and the runtime runs some commands without a permission request (`cat mdf_fx.csv` in the default turn), so the rules never see them; the second layer is there for these cases.
- The conversation check stops and resumes the sandbox once.

## Checked by hand, outside the scripts

Made on the sandboxes of this sample on 2026-12-01 with separate scripts; they are not part of `verify.ps1`.

| What | How | What came out |
|---|---|---|
| The platform suspends an idle sandbox, and the next question continues the conversation | the sandbox's idle time was set to 60 s, a first question was asked, then the sandbox was left alone | the platform stopped it with the reason `Idle`; the next `ask` resumed it and was answered by the same process as turn 2, with no tool call; the whole `ask` took 9.02 s |
| Repeated stop and resume keep files and processes | six cycles: a marker file and a background process before each stop; 15, 15, 60, 150, 300 and 15 s between a resume and the next stop | every cycle kept all markers and processes; each stop took about 8 s, each resume about 1 s |
| One resume returned an older state | a sequence of `ask --new`, two more turns, `status`, `egress`, `stop`, `status`, `ask`; its stop came about three minutes after an earlier stop and resume of the same sandbox | the stop took 29.6 s instead of about 8 s; after the resume the sandbox had the memory and the disk of the earlier stop: the files and the conversation of those three minutes were gone. The same sequence repeated later kept everything. In 18 cycles in which the state was checked afterwards, this happened once |
| The agent's shell can use the managed identity | the agent ran `printenv \| grep -c ^IDENTITY_` | `2`: the two variables through which code in a sandbox gets tokens (counted, not printed) |
| Connections that are not HTTP | TCP connections from the sandbox to `github.com:22`, `1.1.1.1:53` and `smtp.gmail.com:587`, with the policy at default Deny and, for a moment, at default Allow | none connected, under either policy; only these three were tried, on a sandbox whose policy had been set |
| A changed deployment | `up.ps1` again with one more host in `-AllowHost`, then `verify.ps1`; then `up.ps1` with the default | the sandbox was kept; the policy had three hosts and the checks passed; then two hosts again |
| Installing again on a sandbox whose egress is locked | `tools/sbx.ps1 ... install --force` on the deployed sandbox, then `status` and `verify.ps1` | the egress policy was opened for the installation and set again afterwards; `status` showed default Deny with the two hosts, and the 14 checks passed |
| A question in Chinese | `tools/sbx.ps1 ... ask` with a Chinese question, output saved to a file | answered in Chinese and saved readable |

## Not tested

- `infra/down.ps1` without `-Preview` against a deployment.
- macOS and Linux as the machine that runs the scripts; they were run on Windows 11 with PowerShell 7.7.0.
- Other regions than Sweden Central, other models than `gpt-5.5` and `gpt-4.1-mini`, other sandbox sizes.
- A graph other than FX Desk.
- More than one sandbox, several callers at once, load, and conversations long enough to fill the model's context.
- A sandbox group joined to a virtual network, private endpoints, and a port opened with Microsoft Entra ID authentication.
- Failures of dependencies: quota exhausted, the role of the managed identity removed, the rates API down.
- The waits for a new role assignment to take effect: `tools/sbx.py create` and `hello` try again when the platform still refuses the new role, and in every deployment made here the roles worked at the first try.
- The Azure portal's pages for sandboxes: the Results are console output.
