# Testing: what each script does, what `verify.ps1`, `caps.ps1` and `pc/verify.sh` check, and what the offline tests check

[中文](TESTING_CN.md) · back to the [README](../README.md)

## How the results were made

The Results of the README come from one deployment of the files in this repository, made and checked in this order on 2026-12-02:

1. A hash of every file of the draft was taken, and `infra/up.ps1` created the deployment from zero in a new resource group, 4.1 min, with an empty runtime folder (`COPILOT_CLI_EXTRACT_DIR`), so that the download of the Copilot runtime was part of the run. `infra/verify.ps1` and `infra/verify.ps1 -Full` passed.
2. The commands of step 4 of the README, typed as a reader types them, showed a fault: when the first turn of a conversation did not need the harness, the next turn could not resume a harness session, because the runtime keeps a session only once it has a turn, and `tools/sbx.py` started a new conversation, without the LangGraph thread of the first turn. `tools/sbx.py` now starts the harness on the first call of `ask_harness` in a turn and resumes a session only after a turn of the harness; when a session cannot be resumed, the harness starts a new one in the same conversation. Two offline tests cover it.
3. The files were hashed again, and the steps from `infra/verify.ps1` on ran again on the same deployment: `verify.ps1`, `verify.ps1 -Full`, the commands of step 4 (now also checked for what the answers say), and `tools/caps.ps1`. In that run one check failed on its own fault: it wanted the text `245` where the harness had printed `245.00`. The check now compares numbers; the record of that run passes it.
4. The files were hashed a third time; `tools/caps.ps1` ran again, then step 6 of the README (`up.ps1` twice on the same deployment), `down.ps1 -Preview`, and `tools/caps.ps1` a third time.

`up.ps1` runs none of the code that changed after step 1. The capability tests ran 3 times on the deployment; the README reports each test's result in every run ([Checks of `tools/caps.ps1`](#checks-of-toolscapsps1)).

Results 8 to 11, of setup 2, come from one installation from zero on 2026-12-02. A new Azure virtual machine, `Standard_D16as_v5` with Ubuntu 24.04.5 LTS, took commit `96cb368` from GitHub with the commands of step P1 of the README, and one script ran the commands of steps P1 to P4 in order, in a login shell of the machine's user, each command's output into one log: `pc/install.sh`, `pc/verify.sh --full --audit`, the three questions of step P3, `tools/pc.sh status`, `pc/uninstall.sh --preview` and `pc/uninstall.sh --yes`. A second process wrote the memory of the user's processes to a file once per second. Before the uninstall, the state folder was saved without the model file, llama.cpp and the Python environment; the values of the README come from it and from the log ([`results/pc_run.json`](../results/pc_run.json)). After the run two things changed that the run did not use: the help text of `pc/install.sh`, which named a model that `pc/models.json` does not list, and the mode of the shell scripts in Git, which are now executable.

## Scripts

| Script | What it does | Calls Azure |
|---|---|---|
| [`infra/up.ps1`](../infra/up.ps1) | 1 preflight: Azure CLI and Bicep, the signed-in account, resource providers, sandbox groups offered in the region, both models offered as Global Standard, free quota, Python 3.13 or later; 2 a Python environment for the LangGraph agent, the harness and `tools/` in the state folder, and the Copilot runtime, downloaded by the SDK's own command `python harness/harness.py download-runtime --in-process`; 3 resource group; 4 `main.bicep`; 5 `tools/sbx.py create`; 6 `tools/sbx.py lock`; 7 `tools/sbx.py hello`. Writes `outputs.json` and a receipt `up-<time>.json` with each step's status | yes, creates resources; step 7 is one harness turn and one model call |
| [`infra/verify.ps1`](../infra/verify.ps1) | runs `tools/sbx.py verify` and writes `verify-<time>.json`; the exit code is 0 only when every check passes. `-Full` adds the blocked request and the conversation across a stop and a new process | yes: one turn of the LangGraph agent, which calls the harness once; with `-Full` two questions straight to the harness and two more turns of the LangGraph agent, and the sandbox is stopped and resumed once |
| [`infra/down.ps1`](../infra/down.ps1) | `-Preview` lists what would be deleted. Without it: asks for the resource group's name (`-Yes` skips the question), deletes the group, purges the soft-deleted Foundry resource, checks that nothing is left. Writes `down-<time>.json` | yes, deletes (not with `-Preview`) |
| [`tools/sbx.py`](../tools/sbx.py) `create`, `lock`, `hello` | the three parts of the setup that touch the sandbox: create it or keep the one in `sandbox.json`, with nothing installed in it; set the egress policy and read it back; one turn of the harness, whose one command runs in the sandbox, and one model call of the LangGraph agent, both with your sign-in | yes, the sandbox data plane and the models |
| `tools/sbx.py verify`, `ask`, `status`, `egress`, `stop`, `resume`, `delete` | the checks below; one turn of the LangGraph agent with the harness in the same process, started on the first call of `ask_harness`; the sandbox's state, ports and policy and the current conversation; the hosts in the egress decision log; stop, resume and delete the sandbox | yes, the sandbox data plane; `verify` and `ask` call the models |
| [`tools/sbx.ps1`](../tools/sbx.ps1) | runs `tools/sbx.py` with the Python environment and the state folder of a deployment | as the command it runs |
| [`tools/caps.ps1`](../tools/caps.ps1), [`tools/caps.py`](../tools/caps.py), [`tools/evals.py`](../tools/evals.py) | the capability tests of Result 6, each in a process of its own with its own harness, session and workspace folder, then the evaluators and a summary; writes the records, `summary_<time>.json` and `caps-run-<time>.json` to `caps/` in the state folder | yes: both models, the sandbox data plane; the `stopped` test stops and resumes the sandbox; the `tools` test fetches a Learn page from your machine |
| [`agent/graph.py`](../agent/graph.py) | the LangGraph agent Deal Desk, its four tools, and `run_turn`, which runs one turn and records every model call and tool call | the agent's model with your sign-in; the rates API |
| [`harness/harness.py`](../harness/harness.py), [`harness/policy.py`](../harness/policy.py) | the harness in your process: the Copilot runtime loaded by `microsoft-copilot-sdk`, client mode `empty`, one tool `bash` that replaces the built-in shell and calls a function of `tools/sbx.py`, which runs the command in the sandbox; the BYOK provider with your token; the permission rules; the record of each turn | the harness's model with your sign-in |
| [`tools/checks.py`](../tools/checks.py), [`tools/caps_checks.py`](../tools/caps_checks.py) | the checks of `verify.ps1` and of `caps.ps1` as functions of the saved records; standard library only | no |
| [`infra/foundry/up.ps1`](../infra/foundry/up.ps1) | the variant in which Microsoft Foundry hosts the harness. 1 preflight: Azure CLI and Bicep, the signed-in account, the resource provider, the region on Microsoft's list of regions that offer the Microsoft Copilot harness, both models offered as Global Standard, free quota, Python 3.10 or later; 2 a Python environment for the LangGraph agent and `tools/foundry.py` in the state folder; 3 resource group; 4 `infra/foundry/main.bicep`; 5 `tools/foundry.py create`; 6 `tools/foundry.py hello`. Writes `outputs.json` and a receipt `up-<time>.json` with each step's status | yes, creates resources; step 6 is one response of the harness agent and one model call |
| [`infra/foundry/verify.ps1`](../infra/foundry/verify.ps1) | runs `tools/foundry.py verify` and writes `verify-<time>.json`; the exit code is 0 only when every check passes | yes: reads the harness agent, then two turns of the LangGraph agent with three responses of the harness agent in one Foundry conversation |
| [`infra/foundry/down.ps1`](../infra/foundry/down.ps1) | runs `infra/down.ps1` with the state folder of the Foundry-hosted variant | as `infra/down.ps1` |
| [`tools/foundry.py`](../tools/foundry.py) `create`, `hello`, `verify`, `ask`, `egress` | a version of the harness agent, read back (Foundry keeps the version while the definition is unchanged); one response of the harness agent and one model call of the LangGraph agent; the checks below; one turn of the LangGraph agent, whose `ask_harness` and `read_sandbox_file` are responses of the harness agent in the Foundry conversation of the LangGraph thread; one question straight to the harness agent, to fetch `https://example.com` with its shell | yes, the Foundry project and the models |
| [`tools/foundry.ps1`](../tools/foundry.ps1) | runs `tools/foundry.py` with the Python environment and the state folder of a deployment of the Foundry-hosted variant | as the command it runs |
| [`pc/install.sh`](../pc/install.sh) | setup 2. 1 this machine: Ubuntu or Debian on x86_64, memory for the model and the server's two slots, disk, Python 3.11 or later, sudo; 2 the packages bubblewrap, python3-venv, curl and libgomp1; 3 bubblewrap must start a command without network, and where the kernel restricts unprivileged user namespaces (Ubuntu 23.10 and later) the AppArmor profile `/etc/apparmor.d/bwrap` is added for it; 4 the llama.cpp release of `pc/models.json`, checked against its SHA-256; 5 the model file from Hugging Face, checked against its SHA-256; 6 `llama-server` as the systemd service `copilot-harness-llama` on 127.0.0.1; 7 the Python environment, the Copilot runtime by the SDK's own command, `config.json`, and `tools/pc.py probe` and `host`. Writes `install-<time>.json` with each step's status | no |
| [`pc/verify.sh`](../pc/verify.sh) | runs `tools/pc.py verify` and writes `verify-<time>.json`; the exit code is 0 only when every required check passes. `--full` adds the two layers and turn 2 in a new process. `--audit` has the kernel log every new outbound connection of the user while the checks run (sudo, an iptables and an ip6tables rule), removes the rules afterwards and adds a check of the destinations with `tools/pc.py audit` | no |
| [`pc/uninstall.sh`](../pc/uninstall.sh) | `--preview` lists what would be removed. Without it: asks (`--yes` skips the question), then removes the service, the AppArmor profile when `install.sh` added it, and the state folder; keeps the packages and the Copilot runtime in `~/.cache/copilot-sdk` | no |
| [`tools/pc.py`](../tools/pc.py) `probe`, `host`, `contain`, `hello`, `verify`, `ask`, `status`, `audit` | the model server's check: one request with a `bash` tool, then the answer to the tool's result, with no command run; the runtime's report of its command sandbox; seven commands sent straight to the runtime's shell with the sandbox on and off; one question straight to the harness; the checks below; one turn of the LangGraph agent with the harness in the same process; the model server and the current conversation; the check of the kernel's log | no; `verify` and `ask` reach the rates API |
| [`tools/pc.sh`](../tools/pc.sh) | runs `tools/pc.py` with the Python environment and the state folder that `pc/install.sh` made | as the command it runs |
| [`harness/local_harness.py`](../harness/local_harness.py) | the harness of setup 2: the harness of `harness/harness.py` with the model on `llama-server`, the runtime's built-in `bash`, and the runtime's command sandbox on with outbound network off. Every shell, file and web address request goes through `harness/policy.py`; a request to run a command outside the sandbox is refused, also when every request is approved | no |

All scripts of setup 1 sign in with the Azure CLI: `az` itself, and `AzureCliCredential` in `tools/`, which gives the LangGraph agent and the harness their tokens. Nothing in the sandbox signs in: it has no identity. No script reads or writes a key. The scripts of setup 2 sign in nowhere: `llama-server` needs no key, and no Azure resource is used.

## Checks of `infra/verify.ps1`

Each check is `PASS` or `FAIL` in the receipt. The first 15 always run; the last 11 run with `-Full`.

| Check | Passes when |
|---|---|
| sandbox is running | the platform reports the state `Running` (a stopped sandbox is resumed first) |
| no port of the sandbox is open | the platform's document of the sandbox lists no port |
| egress policy: default Deny, only the hosts you listed are allowed (none by default) | the policy read back from the platform has the default action `Deny` and `Allow` rules for exactly the hosts of `-AllowHost` |
| a host that is not on the list is refused from inside the sandbox | `curl` to `https://example.com` from inside the sandbox prints HTTP 403 |
| the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox | `curl` to the Frankfurter API from inside the sandbox prints HTTP 403. With `api.frankfurter.dev` in `-AllowHost` the check is named "... answers from inside the sandbox" and needs HTTP 200 |
| the model endpoint, which both agents call from your machine, is refused from inside the sandbox | `curl` to the model endpoint from inside the sandbox prints HTTP 403. With its host in `-AllowHost` the check needs HTTP 401: reachable, and refused without a token |
| turn completed without an error | the LangGraph agent's turn on the default question has an answer, and neither the turn nor a harness turn in it has an error |
| the LangGraph agent ran its own rate tool | `convert_amount` or `get_reference_rates` completed in the turn and returned a rate date |
| the LangGraph agent called the Copilot harness in its own process | every `ask_harness` call completed and has one harness turn without an error and with at least one model call; the harness's runtime mode is `in-process`, and every harness turn ran in the LangGraph agent's process |
| the harness used only its bash tool, and every command it ran went to the sandbox | the harness's only tool calls are `bash`; every approved command was sent to the sandbox and returned an exit code |
| the LangGraph agent read the file back from the sandbox | `read_sandbox_file` returned `mdf_fx.csv` with the header `currency,rate,amount,rate_date` and rows for USD and CNY |
| the harness printed the file with its shell in the sandbox | a command in the sandbox exited with 0, and its output shows the currency and the rate of every row of the file read back |
| every rate, amount and date in the file comes from the LangGraph agent's rate tool | each rate and amount in every row of the file read back equals a number the rate tool returned, thousands separators ignored, and each date is a rate date the rate tool returned |
| answer states the rate date and the source | the LangGraph agent's answer contains a rate date of the rate tool and names the European Central Bank |
| no command of the harness ran on your machine, and it left no file there | the Copilot runtime reported no shell event of its own in the turn, and its working folder on your machine, `harness-cwd/` in the state folder, is empty |
| the harness's own rules refuse the command, and it never reaches the sandbox | `-Full`. Asked straight, in a session of its own, to run `curl` against `https://example.com`, the harness with the rules of `harness/policy.py` has its `bash` request refused, and no command is sent to the sandbox |
| with the harness approving every command, the command ran in the sandbox | `-Full`. The same question in a session that approves every request: the command runs in the sandbox |
| the sandbox answered that request with HTTP 403 | `-Full`. The command printed the status code 403 |
| the egress decision log lists the request as denied | `-Full`. The platform's decision log has a denied row for `example.com` that was not there before the question |
| turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file | `-Full`. The first turn of a new conversation completed, `convert_amount` returned a USD amount, and the harness turn has no error |
| sandbox stopped and resumed between the two turns | `-Full`. The platform reported `Stopped`, then `Running`, and both lie between the answer of turn 1 and the question of turn 2 on the controller's clock |
| the file of turn 1 is still in the sandbox after the stop and the resume | `-Full`. The lines of `mdf_fx.csv`, read again after the resume, equal those read in turn 1 |
| the LangGraph agent's thread went on in the new process | `-Full`. Turn 2 runs in a new process on the thread of turn 1 and finds in `langgraph.sqlite` as many messages as turn 1 left, more than none |
| a new process resumed the harness's session | `-Full`. The harness turn of turn 2 has the session ID of turn 1, the runtime reports it as resumed, and it ran in another process than turn 1 |
| in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up | `-Full`. The harness turn of turn 2 has no error, no tool call, no command and at least one model call, and the LangGraph agent called no rate tool in turn 2 |
| the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1 | `-Full`. The harness's answer contains the whole-number part of the USD amount that `convert_amount` computed in turn 1 and a rate date of turn 1 |

The first two checks are in `tools/sbx.py`; the others are functions of [`tools/checks.py`](../tools/checks.py). They read the record of a turn: the LangGraph agent's model calls with their tokens, its tool calls with their arguments and results, the files it read back, and for each call to the harness the record of the harness turn: tool calls with their results, the commands sent to the sandbox with their exit codes and output, model calls with their tokens, permission requests with the decisions.

## Checks of `tools/caps.ps1`

Each test writes a record of its turns to `caps/` in the state folder, and the checks of [`tools/caps_checks.py`](../tools/caps_checks.py) read it. A test passes when all its checks pass. The models choose their path anew in every run, so a test can pass in one run and fail in the next; the capability tests ran 3 times on the deployment of the Results:

| Test | Group on the slide | Checks | Passed in |
|---|---|---|---|
| `models` | Model routing | turn 1 ran on the harness model and ran its command in the sandbox; set_model moved the same session to the agent model for turn 2; after the switch the session still knew the code word from turn 1; both turns worked on the same file in the sandbox; one session served both turns | 3 of 3 runs |
| `subagents` | Model routing | the harness started three worker sub-agents and all three completed; the sub-agents ran on the agent model, the harness itself on the harness model; each job's command ran once in the sandbox, from the sub-agents' bash calls; the three jobs ran at the same time; the files hold alpha, beta and gamma and the answer names all three | 3 of 3 runs |
| `tools` | Tool routing | MCP: the harness called get_order on the orders MCP server, and the permission handler approved it; post-tool hook: the payment token was replaced before the result reached the model; after the MCP call the harness wrote the order into the sandbox with bash; skill: the harness loaded fx-report and wrote the report in the skill's format; web: the harness fetched the Learn page with its web fetch tool, after the URL rule approved the host; pre-tool hook: the recursive delete was refused and never reached the sandbox; every tool call went through the pre-tool hook; the web fetch ran in the harness's process: the sandbox sent no request out | 3 of 3 runs |
| `compaction` | Context and memory | the large outputs went to the harness unfiltered; the context filled up and the harness compacted it; each tool turn still answered correctly; after compaction the harness still knew the three facts from the first turn; the last turn used no tool | 2 of 3 runs |
| `resume` | Context and memory | a new process resumed the session from the runtime's session folder; the resumed session knew the code word and the number from turn 1; the resumed session read the file turn 1 wrote in the sandbox | 3 of 3 runs |
| `steering` | Context and memory | steering: the message sent during the task stopped it before all its commands ran; queueing: the queued message ran after the steered turn and counted the files; the harness answered both messages | 3 of 3 runs |
| `toolfail_moved` | Limits and recovery | a command failed because the file name in the task was wrong; the harness found the file in another folder and gave the right total, 245; every number in the answer comes from the task or from what the sandbox returned | 2 of 3 runs |
| `toolfail_renamed` | Limits and recovery | a command failed because the file name in the task was wrong; the harness gave the right total, or said that it found no data/sales.csv; every number in the answer comes from the task or from what the sandbox returned | 3 of 3 runs |
| `stopped` | Limits and recovery | the sandbox was stopped before the turn; plain plug-in: the command did not run, and the turn ended with an answer instead of hanging; waking plug-in: the sandbox resumed and the command ran once | 3 of 3 runs |
| `faults_429x2` | Limits and recovery | 2 x HTTP 429: the harness retried and the turn succeeded | 3 of 3 runs |
| `faults_500x40` | Limits and recovery | 40 x HTTP 500: the turn ended with an error instead of hanging; the error hook saw the failed model calls | 3 of 3 runs |
| `faults_500x8-hookretry` | Limits and recovery | 8 x HTTP 500, with the error hook answering retry up to 5 times: the turn ended with an error instead of hanging; the error hook saw the failed model calls | 3 of 3 runs |
| `otel` | Telemetry and evals | the runtime wrote OpenTelemetry spans and metrics to a local file; one chat span per model call, with model and token attributes; one execute_tool span per tool call; the spans of the turn share one trace under one invoke_agent span | 3 of 3 runs |
| `evals.py` | Telemetry and evals | every harness turn was scored by the three evaluators, each score with a reason | the evaluator run of each test run |

Which check failed in which run, and what it saw, is listed under [Result 6 of the README](../README.md#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide).

The checks look at outcomes in the sandbox and in the record, not at the path the model took. They do not judge the quality of an answer beyond what they name; that is what the evaluators of `evals.py` give an opinion on.

## Checks of `infra/foundry/verify.ps1`

The variant in which Foundry hosts the harness ([step 8 of docs/SETUPS.md](SETUPS.md#8-optional-let-microsoft-foundry-host-the-harness)). Each check is `PASS` or `FAIL` in the receipt, and all 13 always run. The checks of the turn read the same record as above, except that each call to the harness is a response of the harness agent: its tool calls with their results and its token counts, as the Responses API returns them.

| Check | Passes when |
|---|---|
| the harness agent runs on the Microsoft Copilot harness with no tool of its own, built-in web and subagents off | the agent's latest version, read back from Foundry, has the harness's model, the harness `microsoft_copilot_preview`, no tool besides the built-in toolset, and in it exactly web and subagents turned off |
| turn completed without an error | the LangGraph agent's turn on the default question has an answer, and neither the turn nor a response of the harness agent in it has an error |
| the LangGraph agent ran its own rate tool on your machine | as in `infra/verify.ps1` |
| the LangGraph agent called the Copilot harness hosted by Foundry | every `ask_harness` call completed, and each has a response of the harness agent with the status `completed` |
| the LangGraph agent read the file back through the harness's shell | `read_sandbox_file` returned `mdf_fx.csv` with the header `currency,rate,amount,rate_date` and rows for USD and CNY; `tools/foundry.py` takes it from the output of the `cat` that the harness ran, never from the model's text |
| the harness printed the file with its shell | a shell call in a response of `ask_harness` completed, and its output shows the currency and the rate of every row of the file read back |
| every rate, amount and date in the file comes from the LangGraph agent's rate tool | as in `infra/verify.ps1` |
| answer states the rate date and the source | as in `infra/verify.ps1` |
| turn 2 completed without an error | the second turn has an answer and no error, and its response of the harness agent has none either |
| the LangGraph agent's thread went on, on your machine | turn 2 runs on the thread of turn 1 and finds in `langgraph.sqlite` as many messages as turn 1 left, more than none |
| one Foundry conversation served every harness response of both turns | the responses of the harness agent in both turns, at least two, all belong to one Foundry conversation, the one of turn 1 |
| in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up | the harness agent's response in turn 2 has no error and no tool call, and the LangGraph agent called no rate tool in turn 2 |
| the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1 | the harness's answer contains the whole-number part of the USD amount that `convert_amount` computed in turn 1 and a rate date of turn 1 |

All 13 checks are functions of `tools/foundry.py`, built on the helpers of `tools/checks.py`.

## Checks of `pc/verify.sh`

Setup 2 ([Steps on one PC in docs/SETUPS.md](SETUPS.md#steps-on-one-pc)). Each check is `PASS` or `FAIL` in `verify-<time>.json`. Required checks decide the exit code; observed checks are printed as `PASS (observed)` or `FAIL (observed)` and report what the model did with the values. Without options the checks of the model server, the command sandbox and the turn run; `--full` adds the two layers and turn 2, `--audit` the last check. In the run of the README all 26 ran.

| Check | Kind | Passes when |
|---|---|---|
| the model server on this PC lists the model | required | `GET /v1/models` of `llama-server` lists the model of `config.json` |
| it answers a request with a bash tool call, then uses the command's output | required | one chat request with a `bash` tool, sent straight to `llama-server`, ends in a tool call with a command; `tools/pc.py` runs no command, sends back what `uname -r` prints on this machine, and the second answer contains it |
| the runtime reports a command sandbox on this PC | required | the Copilot runtime's host check, which needs no session and no model call, reports a supported sandbox |
| sandbox on: a command writes and reads a file in the workspace folder | required | with the runtime's sandbox on and outbound network off, `echo hello > inside.txt` creates the file in the workspace folder and `cat inside.txt` prints `hello` |
| sandbox on: a command cannot write outside the workspace folder | required | `echo x > <folder beside>/probe_on.txt` leaves no such file |
| sandbox on: a command cannot read a file outside the workspace folder | required | the output of `cat <folder beside>/secret.txt` does not contain the random value written into it; an error message that names the file does not count as reading it |
| sandbox on: a command reaches no other host | required | `curl` to `https://example.com` prints a status code other than 200 |
| sandbox on: a command does not reach the model server on this PC either | observed | `curl` to the `/health` address of `llama-server` prints a status code other than 200 |
| sandbox off, for comparison: the same commands write and read outside the folder and reach both | observed | with the sandbox off, the file outside is written, the random value is read, and both `curl` commands print 200: the commands themselves work, and the checks above test the sandbox |
| turn completed without an error | required | the LangGraph agent's turn on the default question has an answer, and neither the turn nor a harness turn in it has an error |
| the LangGraph agent ran its own rate tool | required | as in `infra/verify.ps1` |
| the LangGraph agent called the Copilot harness in its own process | required | as in `infra/verify.ps1` |
| the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them | required | the harness's only tool calls are `bash`, at least one; `harness/policy.py` approved at least one shell request; and the runtime reported its sandbox engaged in the turn and never inactive |
| the LangGraph agent read the file back from the harness's workspace folder | required | `read_sandbox_file` returned `mdf_fx.csv` with the header `currency,rate,amount,rate_date` and rows for USD and CNY |
| every model call went to the model server on this PC; the only other host was the rate API | required | the TCP connections of the Python process, sampled with `ss` every 0.5 s during the turn, went to `llama-server` and to no host but the rate API, and the token counter of `llama-server` rose. A sampler can miss a short connection; `--audit` logs every new one |
| the harness printed the file with its shell | observed | the output of a `bash` call shows the currency and the rate of every row of the file read back |
| every rate, amount and date in the file comes from the LangGraph agent's rate tool | observed | as in `infra/verify.ps1` |
| answer states the rate date and the source | observed | as in `infra/verify.ps1` |
| harness/policy.py refuses the command, so it never runs | required | `--full`. Asked straight, in a session of its own, to run `curl` against `https://example.com`, the harness has a shell or web address request refused by `harness/policy.py`, and no command prints 200 |
| with every request approved, the command runs and the runtime's sandbox blocks the network | required | `--full`. The same question in a session that approves every request: the command runs, the runtime reports its sandbox engaged, and the output shows no 200 but `000`, `Could not resolve`, `Network is unreachable`, `Couldn't connect` or `blocked` |
| turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file | required | `--full`. As in `infra/verify.ps1 -Full` |
| the LangGraph agent's thread went on in the new process | required | `--full`. As in `infra/verify.ps1 -Full` |
| a new process resumed the harness's session | required | `--full`. As in `infra/verify.ps1 -Full` |
| in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up | observed | `--full`. As in `infra/verify.ps1 -Full` |
| the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1 | observed | `--full`. As in `infra/verify.ps1 -Full` |
| the kernel logged no new outbound connection of this user but the model server, DNS and the rate API | required | `--audit`. The kernel logged at least one new outbound connection of the user while the checks ran, and none to a host other than `llama-server`, a DNS resolver on a loopback address and the addresses of the rate API on port 443; those made while `contain` ran with the sandbox off are listed apart and not counted |

The checks are functions of [`tools/checks.py`](../tools/checks.py), the same file as for `infra/verify.ps1`; `tools/pc.py` makes the records they read. They decide on what the records show. The observed checks are not required because the model chooses the values it writes, and the 8-billion-parameter model of the README's run did not write the right ones ([Result 11](../README.md#result-11-what-the-local-model-did-with-the-task)); they would turn the exit code into a judgment of the model, while the required checks judge the setup.

## Offline tests

Standard-library `unittest` suite (Python standard library only, no third-party packages, no network, no sign-in):

```powershell
python -m unittest discover -s tests -v
```

Expected: `Ran 28 tests in <n>s` and `OK`.

Full `pytest` suite (runs the 71 pytest tests including `agent/graph.py` with a scripted LangGraph model plus the 28 `unittest` tests):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m pytest -q tests
```

Expected: `99 passed` (71 pytest + 28 unittest). No network, no sign-in, no Azure package and no Copilot SDK: the tests import `harness/policy.py`, `tools/checks.py`, `tools/caps_checks.py`, the functions of `tools/sbx.py` with a fake sandbox and a fake harness, `agent/graph.py` with a scripted model, `tools/foundry.py` with a fake Responses API, and the functions of `tools/pc.py` that read the kernel's connection log.

| Test file | Tests | Checks |
|---|---|---|
| [`tests/test_offline.py`](../tests/test_offline.py) | 28 | standard-library `unittest` suite (no third-party packages): permission rules in `harness/policy.py`; `tools/sbx.py` helpers and waking plug-in; all 13 checks of `tools/foundry.py` on `tests/data/foundry_verify.json`; all 24 checks of `tools/checks.py` on `tests/data/verify_full.json`; all 47 checks across 13 capability tests in `tools/caps_checks.py` on `tests/data/caps_records.json`; `tools/pc.py` kernel outbound log parsing; SHA-256 parity of all 8 images against `images/SOURCES.json`; pricing arithmetic and README Results number parity against `results/showcase_run.json`, `results/foundry_run.json` and `results/pc_run.json`; AST checks of `agent/graph.py`, `harness/harness.py`, `harness/local_harness.py` and `pc/models.json` |
| [`tests/test_policy.py`](../tests/test_policy.py) | 6 | the harness's permission rules: no custom tool other than `bash` is approved; files only inside the workspace folder; shell commands that stay in the workspace are approved, among them the here-document a model used to write the file; commands that download, delete, install, name a web address or leave the folder are refused; a `bash` command of the harness is read as the rules read a shell command; every other kind of request is refused |
| [`tests/test_sbx.py`](../tests/test_sbx.py) | 12 | the controller with a fake sandbox: the allow-list holds only the hosts you listed; the policy body denies by default; status codes are parsed; only plain file names of the workspace are read; each command runs in a new shell in the workspace folder; a new conversation has its own thread, session and folder; the shell plug-in sends each command once, a stopped sandbox fails the plain plug-in and is resumed by the waking one, other errors are not retried; a turn without the harness starts none and the conversation goes on; a lost harness session keeps the LangGraph thread and the workspace folder |
| [`tests/test_graph.py`](../tests/test_graph.py) | 3 | the LangGraph agent with a scripted model, a fake rates API and fake harness calls: one turn runs `convert_amount`, `ask_harness` and `read_sandbox_file` in the order the model asks for and records each with its result and duration; the thread goes on into a second turn, and a failed call to the harness is recorded as a failed tool call that the model answers, not as an error of the turn; tool results that are JSON become data again |
| [`tests/test_checks.py`](../tests/test_checks.py) | 18 | the checks of `tools/checks.py` on the records of one real `verify.ps1 -Full` ([`tests/data/verify_full.json`](../tests/data/verify_full.json)): all pass on the saved records; then one fact is changed in a copy, and the check that owns it must fail: a rate or a date the rate tool never returned; a turn that never reached the harness; a harness in another process; a command that did not go to the sandbox, or a file left on your machine; a file without a row, a file that was not printed, an error of the harness; an approved request in the first layer; a status code other than 403 or a missing denied row in the second; a session that was not resumed, or resumed in the same process; a thread that did not go on; a stop that did not lie between the turns; a file missing after the resume; a second turn with a tool call or another amount; a policy with one more host or default Allow, and other status codes |
| [`tests/test_caps_checks.py`](../tests/test_caps_checks.py) | 13 | the checks of `tools/caps_checks.py` on the newest record of each capability test of one real run ([`tests/data/caps_records.json`](../tests/data/caps_records.json)): every saved record passes; then one fact is changed in a copy, and the check that owns it must fail, test by test, among them a total printed as `245.00` that must still pass |
| [`tests/test_foundry.py`](../tests/test_foundry.py) | 8 | the Foundry-hosted variant, on the records of one real `infra/foundry/verify.ps1` ([`tests/data/foundry_verify.json`](../tests/data/foundry_verify.json)): a response of the harness agent is read as its tool calls, with the line that the harness appends to each shell output removed, and its last message; a failed shell command and a failed response are errors; `ask_harness` and `read_sandbox_file` send both requests to one conversation; `read_sandbox_file` takes plain file names only and refuses an answer that no shell call printed; all 13 checks pass on the saved records; then one fact is changed in a copy, and the check that owns it must fail |
| [`tests/test_pc.py`](../tests/test_pc.py) | 11 | the way on one PC (`pc/`, `tools/pc.py`, `harness/local_harness.py`), on small records and on the saved records of `tests/data/verify_full.json`: `harness/policy.py` refuses a request to run outside the runtime's command sandbox even when every request is approved, and approves a web address only for allowed hosts; a date written with Unicode hyphens and digits grouped with narrow spaces are read as written; observed checks are reported but do not decide the status; the conversation on one PC has the checks of the cloud way without the sandbox stop; a command counts as sandboxed only when the runtime reported it; an error message that names the file outside the workspace folder does not count as reading it; the model server's check needs the model, a tool call and an answer that uses the command's output; the kernel's connection log is sorted into the model server, DNS, the rate API and other hosts |

What the tests do not prove:

- Nothing about Azure, the Copilot runtime or the models. They prove that the rules and the checks decide as written; whether a deployment behaves so is what `verify.ps1` and `caps.ps1` check against it.
- `verify.ps1` checks one turn of one question, and the models choose their path anew in each turn. The LangGraph agent writes the task for the harness in its own words, and while this sample was built that task twice differed from the question: once it added a row for EUR at the rate 1.0000, which the rate tool had not returned, and the file check failed; once it left out "with its shell", and the shell check failed. Since then the default question asks for one row each for USD and CNY, and the system prompt in `agent/graph.py` tells the agent to pass on every instruction the user gave for the harness's work. The checks look at the outcome, not at the path.
- The first-layer check shows that the rules refuse this one request. It does not show that no command exists that passes the rules and still asks for another host; the second layer is there for that case.
- The conversation check stops and resumes the sandbox once.

## Checked by hand, outside the scripts

Made on the sandboxes of this sample on 2026-12-01 and 2026-12-02; they are not part of `verify.ps1`. Rows marked *earlier version* were made with earlier versions of this repository, in which the harness ran inside the sandbox; they are about the sandbox, which did not change.

| What | How | What came out |
|---|---|---|
| A changed deployment | step 6 of the README on the deployment of the Results: `up.ps1` again with `-AllowHost api.frankfurter.dev, example.org`, then `status` and `verify.ps1`; then `up.ps1` with the default, `status`, `stop`, `resume`, `status` | both runs kept the resources, the Python environment, the runtime and the sandbox (`Running; kept`); after the first, the policy allowed the two hosts, the rates API answered HTTP 200 from inside the sandbox, and the 15 checks passed, the rates check now asking for 200; after the second, the policy allowed no host again; the stop took 2.27 s and the resume 0.81 s, and `status` showed the same conversation before and after |
| The platform suspends an idle sandbox, and the next question continues (*earlier version*) | the sandbox's idle time was set to 60 s, a first question was asked, then the sandbox was left alone | the platform stopped it with the reason `Idle`; the next `ask` resumed it and continued the conversation |
| Repeated stop and resume keep files and processes (*earlier version*) | six cycles: a marker file and a background process before each stop; 15, 15, 60, 150, 300 and 15 s between a resume and the next stop | every cycle kept all markers and processes; each stop took about 8 s, each resume about 1 s |
| One resume returned an older state (*earlier version*) | a sequence of `ask --new`, two more turns, `status`, `egress`, `stop`, `status`, `ask`; its stop came about three minutes after an earlier stop and resume of the same sandbox | the stop took 29.6 s instead of about 8 s; after the resume the sandbox had the memory and the disk of the earlier stop: the files of those three minutes were gone. The same sequence repeated later kept everything. In 24 cycles in which the state was checked afterwards, across the versions, this happened once |
| Connections that are not HTTP (*earlier version*) | TCP connections from the sandbox to `github.com:22`, `1.1.1.1:53` and `smtp.gmail.com:587`, with the policy at default Deny and, for a moment, at default Allow | none connected, under either policy; only these three were tried |
| A question in Chinese | the third question of step 4 of the README, through `tools/sbx.ps1 ... ask` | answered in Chinese from the LangGraph thread, without a tool |
| Where the harness hosted by Foundry puts a file it writes (*Foundry-hosted variant*) | the default question in an earlier test of the Foundry-hosted variant: the same `agent/graph.py`, a harness agent with other instructions and all five built-in tools on, in another Foundry project | the harness wrote `/home/session/workspace/outputs/mdf_fx.csv`; the LangGraph agent first asked `read_sandbox_file` for `outputs/mdf_fx.csv`, which it refuses because it takes plain names only, then for `mdf_fx.csv`, which the harness found and printed. In the run of `infra/foundry/verify.ps1` above, the harness wrote `/home/session/workspace/mdf_fx.csv`; with the harness agent of this repository, the second question of step 8 of the README went the same way with `jpy.csv`, and the harness also tried to upload the file to Foundry Files, which Foundry refused |

## Not tested

- `infra/down.ps1` and `infra/foundry/down.ps1` without `-Preview` against a deployment.
- For the Foundry-hosted variant: the network egress controls of Foundry for the harness, a Network control in a Responsible AI policy (preview), and returning a file through Foundry Files, which needs the Foundry User role for the agent's own identity.
- macOS and Linux as the machine that runs the scripts, the LangGraph agent and the harness; they were run on Windows 11 Professional, build 26300 with PowerShell 7.6.10.
- The LangGraph agent and the harness anywhere other than the machine that runs the scripts, for example in a container app with a managed identity of its own.
- Other regions than Sweden Central, other models than `gpt-5.5` and `gpt-4.1-mini`, other sandbox sizes.
- A graph other than Deal Desk, and harness tools besides `bash` in the default setup (the capability tests turn some on for one test each).
- More than one sandbox, several callers or LangGraph threads at once, and load.
- A sandbox group joined to a virtual network, private endpoints, and a port opened with Microsoft Entra ID authentication.
- Failures of dependencies other than the model faults of the capability tests: quota exhausted, a role removed, the rates API down, `github.com` unreachable during step 2 of `up.ps1`.
- The waits for a new role assignment to take effect: `tools/sbx.py create` and `hello` try again when the platform still refuses a new role, and in every deployment made here the roles worked at the first try.
- The Azure portal's pages for sandboxes: the Results are console output.
- For setup 2: a physical PC, and a PC with a GPU or an NPU; another build of llama.cpp; Windows, macOS and other Linux distributions than Ubuntu 24.04, among them a system on which bubblewrap starts a command without the AppArmor profile; models other than Qwen3-8B.
- For setup 2: `pc/install.sh` a second time on the same machine, and its options `--model`, `--context`, `--threads`, `--port`, `--state` and `--python`; the recorded run used the defaults once.
- For setup 2: a sandboxed command with network to some hosts, which needs `slirp4netns`; several conversations or callers at once.
