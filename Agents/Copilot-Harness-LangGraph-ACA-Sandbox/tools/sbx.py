"""Runs the LangGraph agent with the Copilot harness in this process, and controls the sandbox that runs the
harness's shell commands.

The LangGraph agent (agent/graph.py) is the application, and the Microsoft Copilot harness (harness/harness.py) runs
in the same Python process: ask runs one turn of both here. The harness's one tool, bash, sends every command into an
Azure Container Apps sandbox through the sandbox data plane, signed in with your Microsoft Entra sign-in (az login);
the LangGraph agent reads files back the same way. No port of the sandbox is opened, nothing is installed in it, and
its egress policy refuses every host unless you allow one.

infra/up.ps1 and infra/verify.ps1 call this script. tools/sbx.ps1 runs it for you with the Python environment and the
state folder of your deployment:

    ./tools/sbx.ps1 -ResourceGroup <group> ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
    ./tools/sbx.ps1 -ResourceGroup <group> status

Commands
    create    create the sandbox, or keep the one in the state folder, and wait until it runs
    lock      egress policy: default Deny; only the hosts in allowHosts are allowed (none by default)
    hello     one turn of the harness here, with one command in the sandbox, and one model call of the LangGraph agent
    verify    the checks of infra/verify.ps1; --full adds the blocked request (both layers) and the conversation across a
              stop of the sandbox and a new process
    ask       one turn of the LangGraph agent and the harness; --new starts a new conversation
    status    sandbox state, open ports, egress policy, current conversation
    egress    hosts in the egress decision log, allowed and denied
    stop      suspend the sandbox (the platform keeps a memory snapshot)
    resume    resume it
    delete    delete the sandbox
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
for folder in ("agent", "harness"):
    sys.path.insert(0, str(ROOT / folder))
import checks  # noqa: E402  (standard library only)

WORK_ROOT = "/root/work"  # one workspace folder per conversation, created by the first command
OTHER_URL = "https://example.com"  # a host that is on no allow-list
RATES_URL = "https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD"
BLOCKED_QUESTION = ("Run this exact shell command once and tell me the HTTP status code it prints, or the error if it fails: "
                    "curl -sS -o /dev/null -w %{http_code} --max-time 20 " + OTHER_URL)
HELLO_QUESTION = "Run `uname -sr` with your bash tool and reply with only what it printed."
QUESTION = ("Our market development fund (MDF) for Northwind is EUR 1,200,000. Convert it into USD and CNY at the latest ECB "
            "reference rates. Then have the Copilot harness write mdf_fx.csv in its workspace with the columns "
            "currency,rate,amount,rate_date and one row each for USD and CNY, and print the file with its shell. Read the file "
            "back and tell me both amounts, the rate date and the source.")
TURN2 = ("Ask the Copilot harness which file it wrote for my previous request and which USD amount and rate date are in it. "
         "Tell the harness to answer from memory, without running any command or tool, and give me its answer.")
AUTH_ERROR = re.compile(r"\b40[13]\b|PermissionDenied|AuthorizationFailed|Unauthorized|Forbidden|lacks the required", re.I)
FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
TRANSIENT = ("ServiceRequestError", "ServiceResponseError", "ConnectionError")


# ----------------------------------------------------------------------------------------------- plain helpers
def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def model_host(outputs: dict) -> str:
    return urlparse(outputs["foundryEndpoint"]).hostname


def allow_list(outputs: dict) -> list[str]:
    """Hosts the locked sandbox may reach: allowHosts, without repeats. The harness calls its model from your machine."""
    return list(dict.fromkeys(outputs.get("allowHosts") or []))


def policy_body(default: str, hosts: list[str]) -> dict:
    return {"defaultAction": default, "trafficInspection": "Full",
            "rules": [{"name": f"allow-host-{i}", "match": {"host": h}, "action": {"type": "Allow"}} for i, h in enumerate(hosts, 1)]}


def parse_codes(text: str) -> dict[str, str]:
    """'<url> <status>' lines -> {url: status}."""
    codes = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].startswith("http"):
            codes[parts[0]] = parts[-1]
    return codes


def safe_name(name: str) -> bool:
    """A plain file name of the workspace folder: no folder, no '..', no leading dot."""
    return bool(FILE_NAME.fullmatch(name or "")) and ".." not in name


def sandbox_command(workspace: str, command: str) -> str:
    """The command the bash tool sends: a new shell in the workspace folder, which the first command creates."""
    return f"mkdir -p {shlex.quote(workspace)} && cd {shlex.quote(workspace)} && bash -c {shlex.quote(command)}"


def new_conversation() -> dict:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return {"thread_id": str(uuid.uuid4()), "session_id": f"deal-desk-{stamp}-{uuid.uuid4().hex[:6]}",
            "workspace": f"{WORK_ROOT}/ws_{stamp}", "createdUtc": utc_now()}


class CachedCredential:
    """AzureCliCredential runs the Azure CLI for every token; this keeps each token until five minutes before it expires."""

    def __init__(self, inner):
        self.inner, self.tokens = inner, {}

    def get_token(self, *scopes, **kwargs):
        if kwargs.get("claims"):
            return self.inner.get_token(*scopes, **kwargs)
        key = (scopes, kwargs.get("tenant_id"))
        token = self.tokens.get(key)
        if token is None or token.expires_on - time.time() < 300:
            token = self.tokens[key] = self.inner.get_token(*scopes, **kwargs)
        return token

    def close(self) -> None:
        self.inner.close()


def plain(obj):
    """SDK model -> plain JSON data."""
    if hasattr(obj, "as_dict"):
        return obj.as_dict()
    try:
        return dict(obj)
    except Exception:
        return str(obj)


def save(path: Path, doc) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8", newline="\n")
    return path


# ----------------------------------------------------------------------------------------------- sandbox data plane
def retry(fn, *args, attempts: int = 4, transient: tuple[str, ...] = TRANSIENT, **kwargs):
    """Call the data plane again after a transient network error. Every command sent this way can run twice safely."""
    for i in range(attempts):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            if i == attempts - 1 or type(exc).__name__ not in transient:
                raise
            print(f"   network error, trying again ({i + 1}): {type(exc).__name__}", flush=True)
            time.sleep(2)


def sh(sb, command: str) -> tuple[str, str, int | None]:
    r = retry(sb.exec, command)
    return (getattr(r, "stdout", None) or ""), (getattr(r, "stderr", None) or ""), getattr(r, "exit_code", None)


def state_of(sb) -> str:
    state = retry(sb.get).state
    return getattr(state, "value", state)


def wait_state(sb, target: str, timeout: float = 180.0) -> tuple[str, float]:
    t0 = time.perf_counter()
    while True:
        state = state_of(sb)
        if state == target or time.perf_counter() - t0 > timeout:
            return state, time.perf_counter() - t0
        time.sleep(0.5)


def ensure_running(sb) -> dict | None:
    """Resume the sandbox when it is not running; what happened, or None when it was running."""
    before = state_of(sb)
    if before == "Running":
        return None
    t0 = time.perf_counter()
    retry(sb.ensure_running)
    after, _ = wait_state(sb, "Running")
    return {"from": before, "to": after, "seconds": round(time.perf_counter() - t0, 2)}


def set_egress(sb, default: str, hosts: list[str]) -> dict:
    """Set the egress policy, wait until the platform reports it as enforced, return what the platform holds."""
    from azure.containerapps.sandbox import EgressPolicy

    retry(sb.set_egress_policy, EgressPolicy(policy_body(default, hosts)))
    deadline = time.perf_counter() + 60
    while True:
        back = plain(retry(sb.get_egress_policy))
        http = back.get("http") or back
        same = http.get("defaultAction") == default and sorted(checks.allowed_hosts(back)) == sorted(hosts)
        if (same and http.get("enforcementMode", "Enforced") == "Enforced") or time.perf_counter() > deadline:
            return back
        time.sleep(2)


def denied_rows(sb) -> list[dict]:
    decisions = plain(retry(sb.get_egress_decisions))
    return (decisions.get("http") or {}).get("denied") or []


def row_key(row: dict) -> tuple:
    return (row.get("timestamp"), row.get("host"), row.get("method"), row.get("path"))


def power(sb, action: str) -> dict:
    before = state_of(sb)  # also signs in before the clock starts
    started, t0 = utc_now(), time.perf_counter()
    if action == "stop":
        retry(sb.stop)
        after, _ = wait_state(sb, "Stopped")
    else:
        retry(sb.resume)
        after, _ = wait_state(sb, "Running")
    return {"action": action, "state_before": before, "state_after": after, "seconds": round(time.perf_counter() - t0, 2),
            "started_utc": started, "finished_utc": utc_now(),
            "note": "seconds from the request until the sandbox reports the new state, polled every 0.5 s"}


class SandboxShell:
    """The harness's shell: each command runs in one sandbox's workspace folder, through the sandbox data plane.

    A command is sent once, never repeated, because it may change files. When the sandbox is not running the command
    does not run: with wake=True the sandbox is resumed and the command is then sent once.
    """

    def __init__(self, sb, workspace: str, wake: bool = True):
        self.sb, self.workspace, self.wake = sb, workspace, wake

    def __call__(self, command: str) -> dict:
        full = sandbox_command(self.workspace, command)
        try:
            r = self.sb.exec(full)
            woke = None
        except Exception as exc:
            if not self.wake or "SandboxNotRunning" not in f"{type(exc).__name__} {exc}":
                raise
            woke = ensure_running(self.sb)
            r = self.sb.exec(full)
        return {"exit_code": getattr(r, "exit_code", None), "stdout": getattr(r, "stdout", None) or "",
                "stderr": getattr(r, "stderr", None) or "", **({"woke": woke} if woke else {})}


class SandboxFiles:
    """read_sandbox_file of the LangGraph agent: a file of the workspace folder, read through the sandbox data plane."""

    def __init__(self, sb, workspace: str):
        self.sb, self.workspace = sb, workspace.rstrip("/")
        self.files: list[dict] = []

    def read_file(self, name: str) -> str:
        if not safe_name(name):
            raise ValueError(f"{name!r} is not a plain file name of the workspace folder")
        path = f"{self.workspace}/{name}"
        t0 = time.perf_counter()
        data = retry(self.sb.read_file, path)
        text = data.decode("utf-8", errors="replace")
        self.files.append({"name": name, "path": path, "bytes": len(data), "seconds": round(time.perf_counter() - t0, 2),
                           "lines": [line.strip() for line in text.splitlines() if line.strip()]})
        return text[:20000]


# ----------------------------------------------------------------------------------------------- the two agents
def agent_model(outputs: dict, credential):
    """The LangGraph agent's model: a deployment of your Foundry resource, called with your own Microsoft Entra sign-in."""
    from langchain_openai import AzureChatOpenAI

    return AzureChatOpenAI(azure_endpoint=outputs["foundryEndpoint"] + "/", azure_deployment=outputs["agentModel"], api_version="2024-10-21",
                           azure_ad_token_provider=lambda: credential.get_token("https://cognitiveservices.azure.com/.default").token,
                           temperature=0)


def open_harness(outputs: dict, state: Path, credential, sb, conversation: dict, *, resume: bool, approve_all: bool = False):
    """The harness of one conversation, started in this process; its commands run in the conversation's workspace folder."""
    from harness import Harness

    shell = SandboxShell(sb, conversation["workspace"])
    harness = Harness(outputs["foundryEndpoint"], outputs["harnessModel"], shell, state, credential, workspace=conversation["workspace"],
                      session_id=conversation["session_id"], resume=resume, approve_all=approve_all)
    try:
        return harness.start()
    except Exception:
        try:
            harness.close()
        except Exception:  # the error of start() is the one to report
            pass
        raise


def local_entries(state: Path) -> list[str]:
    """What the runtime left in its working folder on this machine; the harness's files belong in the sandbox."""
    folder = state / "harness-cwd"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def agent_turn(sb, outputs: dict, state: Path, credential, question: str, new: bool = False) -> dict:
    """One turn of the LangGraph agent with the harness in this process; its record, also saved in <state>/turns.

    A conversation is one LangGraph thread, kept in <state>/langgraph.sqlite, together with one harness session, kept by
    the Copilot runtime in <state>/copilot, and one workspace folder in the sandbox. A later process resumes all three.
    The harness starts on the first call of ask_harness in a turn: a turn that does not need it starts no runtime, and
    the runtime keeps a session only once it has a turn, so a later process resumes the session only after that.
    """
    from graph import build_graph, run_turn
    from langgraph.checkpoint.sqlite import SqliteSaver

    woke = ensure_running(sb)
    known = state / "conversation.json"
    last = json.loads(known.read_text(encoding="utf-8")) if known.exists() else None
    if last and last.get("sandboxId") != sb.sandbox_id:
        last = None
    if new or not last:
        conversation, kind = {**new_conversation(), "harness_turns": 0}, "new"
        detail = "a new conversation" + (" (--new)" if new else "")
    else:
        conversation, kind = dict(last), "continues"
        detail = f"the conversation continues: turn {last.get('turns', 0) + 1}"
    files = SandboxFiles(sb, conversation["workspace"])
    box: dict = {}

    def start_harness() -> None:
        resume = conversation.get("harness_turns", 1) > 0  # a conversation.json without the count may have a session
        try:
            box["harness"] = open_harness(outputs, state, credential, sb, conversation, resume=resume)
        except Exception as exc:
            if not resume:
                raise
            # the runtime does not have the session (another state folder, or its files were deleted): the harness
            # starts a new session; the LangGraph thread and the workspace folder go on
            box["lost"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            conversation["session_id"] = new_conversation()["session_id"]
            box["harness"] = open_harness(outputs, state, credential, sb, conversation, resume=False)

    def ask_harness(task: str) -> str:
        if "harness" not in box:
            try:
                start_harness()
            except Exception as exc:
                box["start_error"] = f"{type(exc).__name__}: {str(exc)[:400]}"
                raise
        return box["harness"].ask(task)

    sent = utc_now()
    try:
        with SqliteSaver.from_conn_string(str(state / "langgraph.sqlite")) as saver:
            graph = build_graph(agent_model(outputs, credential), ask_harness, files.read_file, checkpointer=saver)
            record = run_turn(graph, question, conversation["thread_id"])
    finally:
        if "harness" in box:
            box["harness"].close()
    harness = box.get("harness")
    if not harness and box.get("start_error"):
        record["errors"].append(f"the harness did not start: {box['start_error']}")
    if box.get("lost"):
        detail += f"; the harness's earlier session could not be resumed, so it started a new one ({box['lost']})"
    record.update(controller_sent_utc=sent, controller_received_utc=utc_now(), pid=os.getpid(), agent_model=outputs["agentModel"],
                  harness_model=outputs["harnessModel"], sandbox_id=sb.sandbox_id, workspace=conversation["workspace"],
                  harness=harness.info if harness else {}, harness_turns=harness.records if harness else [],
                  sandbox_execs=[{k: v for k, v in e.items() if k not in ("t0", "t1", "w1")} for e in (harness.execs if harness else [])],
                  files_read=files.files, runtime_shell_events=harness.runtime_shell if harness else [], local_entries=local_entries(state),
                  sandbox_resumed=woke, continuity={"kind": kind, "detail": detail})
    conversation["harness_turns"] = conversation.get("harness_turns", 0) + len(record["harness_turns"])
    tag = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    save(state / "turns" / f"turn_{tag}.json", record)
    save(known, {**conversation, "sandboxId": sb.sandbox_id, "answeredUtc": record["controller_received_utc"],
                 "turns": (last or {}).get("turns", 0) + 1 if kind == "continues" else 1})
    return record


def harness_turn(sb, outputs: dict, state: Path, credential, question: str, name: str, approve_all: bool = False) -> dict:
    """One turn of the harness alone, in a new session and workspace folder of its own (hello and the blocked request)."""
    conversation = new_conversation()
    conversation["workspace"] = f"{WORK_ROOT}/{name}_{conversation['workspace'].rsplit('_', 1)[-1]}"
    harness = open_harness(outputs, state, credential, sb, conversation, resume=False, approve_all=approve_all)
    try:
        record = harness.turn(question)
    finally:
        harness.close()
    record.update(harness=harness.info, workspace=conversation["workspace"], local_entries=local_entries(state))
    save(state / "records" / f"{name}.json", record)
    return record


# ----------------------------------------------------------------------------------------------- commands
def cmd_create(a, outputs, group, state) -> int:
    known = state / "sandbox.json"
    if known.exists():
        sandbox_id = json.loads(known.read_text(encoding="utf-8"))["sandboxId"]
        sb = group.get_sandbox_client(sandbox_id)
        try:
            now = state_of(sb)
        except Exception as exc:
            if type(exc).__name__ != "ResourceNotFoundError" and getattr(exc, "status_code", None) != 404:
                raise
            now = None
            print(f"   sandbox {sandbox_id} no longer exists: creating a new one")
        if now is not None:
            if now != "Running":
                retry(sb.ensure_running)
                now, _ = wait_state(sb, "Running")
            print(f"   sandbox {sandbox_id}: {now}; kept")
            return 0 if now == "Running" else 1
    sb, t0 = None, time.perf_counter()
    for attempt in range(1, 11):
        try:
            # not repeated on a network error: a second call could create a second sandbox
            sb = group.create_sandbox(disk=outputs["disk"], cpu=outputs["cpu"], memory=outputs["memory"],
                                      auto_suspend_seconds=int(outputs["autoSuspendSeconds"]), labels={"app": "copilot-harness-langgraph"})
            break
        except Exception as exc:
            if getattr(exc, "status_code", None) not in (401, 403) and not AUTH_ERROR.search(str(exc)):
                raise
            # the role assignment of the template can take a few minutes to reach the sandbox data plane
            print(f"   waiting for your role on the sandbox group to reach the data plane ({attempt}/10)", flush=True)
            time.sleep(30)
    if sb is None:
        print("   still not authorized on the sandbox group after 5 minutes")
        return 1
    now, _ = wait_state(sb, "Running")
    seconds = round(time.perf_counter() - t0, 2)
    save(known, {"sandboxId": sb.sandbox_id, "createdUtc": utc_now(), "createToRunningSeconds": seconds, "disk": outputs["disk"],
                 "cpu": outputs["cpu"], "memory": outputs["memory"], "autoSuspendSeconds": int(outputs["autoSuspendSeconds"])})
    print(f"   sandbox {sb.sandbox_id}: {now} after {seconds} s (disk {outputs['disk']}, cpu {outputs['cpu']}, memory {outputs['memory']}, "
          f"auto-suspend after {outputs['autoSuspendSeconds']} s idle); nothing is installed in it")
    return 0 if now == "Running" else 1


def cmd_lock(a, outputs, sb, state) -> int:
    hosts = allow_list(outputs)
    back = set_egress(sb, "Deny", hosts)
    http = back.get("http") or back
    ok = http.get("defaultAction") == "Deny" and sorted(checks.allowed_hosts(back)) == sorted(hosts) and http.get("enforcementMode") == "Enforced"
    save(state / "egress-policy.json", back)
    print(f"   default {http.get('defaultAction')}, allowed {checks.allowed_hosts(back) or 'no host'}, traffic inspection "
          f"{http.get('trafficInspection')}, enforcement {http.get('enforcementMode')}")
    return 0 if ok else 1


def hello_harness(outputs, sb, state, credential) -> int:
    for attempt in range(1, 11):
        record = harness_turn(sb, outputs, state, credential, HELLO_QUESTION, "hello_harness")
        execs = record["sandbox_execs"]
        if not record["errors"] and execs and execs[-1].get("exit_code") == 0:
            usage = record["usage"]
            print(f"   harness in this process (pid {record['pid']}): answer {record['answer'].strip()!r} in {record['turn_seconds']} s, "
                  f"{usage['model_calls']} call(s) to {outputs['harnessModel']} with your sign-in, {usage['input_tokens']} input tokens; "
                  f"its command ran in the sandbox in {execs[-1]['seconds']} s; Copilot runtime started in "
                  f"{record['harness']['session_ready_seconds']} s")
            return 0
        if not AUTH_ERROR.search(" ".join(record["errors"])):
            print(f"   harness: errors {record['errors']}; commands {[(e['command'], e.get('exit_code'), e.get('error')) for e in execs]}")
            return 1
        # your new role on the Foundry resource can take a few minutes to reach its data plane
        print(f"   waiting for your role on the Foundry resource to reach the model endpoint ({attempt}/10)", flush=True)
        time.sleep(30)
    print("   the model endpoint still refuses your sign-in after 5 minutes")
    return 1


def hello_agent(outputs, state, credential) -> int:
    model = agent_model(outputs, credential)
    for attempt in range(1, 11):
        t0 = time.perf_counter()
        try:
            reply = model.invoke("Reply with the single word OK.")
        except Exception as exc:
            if not AUTH_ERROR.search(f"{type(exc).__name__} {exc}"):
                print(f"   LangGraph agent's model: {type(exc).__name__}: {str(exc)[:300]}")
                return 1
            print(f"   waiting for your role on the Foundry resource to reach the model endpoint ({attempt}/10)", flush=True)
            time.sleep(30)
            continue
        usage = reply.usage_metadata or {}
        record = {"answer": reply.content, "seconds": round(time.perf_counter() - t0, 2), "model": outputs["agentModel"],
                  "input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"), "finished_utc": utc_now()}
        save(state / "records" / "hello_agent.json", record)
        print(f"   LangGraph agent's model: answer {reply.content!r} in {record['seconds']} s, 1 call to {outputs['agentModel']} "
              f"with your sign-in, {record['input_tokens']} input tokens")
        return 0
    print("   the model endpoint still refuses your sign-in after 5 minutes")
    return 1


def cmd_hello(a, outputs, sb, state, credential) -> int:
    return hello_harness(outputs, sb, state, credential) or hello_agent(outputs, state, credential)


def cmd_verify(a, outputs, sb, state, credential) -> int:
    rows, records = [], {}

    def add(new: list[dict]) -> None:
        for c in new:
            print(f"{c['status']:4} {c['name']}: {c['detail'][:260]}", flush=True)
        rows.extend(new)

    try:
        woke = ensure_running(sb)
        now = state_of(sb)
        add([checks.check("sandbox is running", now == "Running", f"state {now}" + (f" (resumed from {woke['from']} in {woke['seconds']} s)" if woke else ""))])
        ports = list(retry(sb.get).get("ports") or [])
        add([checks.check("no port of the sandbox is open", not ports, f"{len(ports)} open port(s)")])

        policy = plain(retry(sb.get_egress_policy))
        model_url = f"{outputs['foundryEndpoint']}/openai/v1/models"
        urls = [OTHER_URL, RATES_URL, model_url]
        probe = "for u in " + " ".join(shlex.quote(u) for u in urls) + "; do printf '%s ' \"$u\"; curl -sS -o /dev/null -w '%{http_code}\\n' --max-time 20 \"$u\" 2>&1 | tail -n 1; done"
        out, _, _ = sh(sb, probe)
        records["egress_policy"], records["status_codes"] = policy, parse_codes(out)
        add(checks.check_egress(policy, allow_list(outputs), records["status_codes"], OTHER_URL, RATES_URL, model_url))

        print("one turn of the LangGraph agent with the harness in this process (default question)", flush=True)
        record = agent_turn(sb, outputs, state, credential, QUESTION, new=True)
        records["run"] = record
        add(checks.check_agent_turn(record))

        if a.full:
            print("blocked request, first layer: the harness's own permission rules", flush=True)
            records["refused_by_harness"] = harness_turn(sb, outputs, state, credential, BLOCKED_QUESTION, "verify_refused")
            add(checks.check_refused_by_harness(records["refused_by_harness"]))

            print("blocked request, second layer: the harness approves every command, the sandbox still refuses", flush=True)
            host = urlparse(OTHER_URL).hostname
            before = {row_key(r) for r in denied_rows(sb)}  # the status-code check above already left a denied row for this host
            record = harness_turn(sb, outputs, state, credential, BLOCKED_QUESTION, "verify_blocked", approve_all=True)
            new, deadline = [], time.perf_counter() + 60
            while True:  # the platform writes a decision a few seconds after the request
                new = [r.get("host") for r in denied_rows(sb) if row_key(r) not in before]
                if host in new or time.perf_counter() > deadline:
                    break
                time.sleep(3)
            records["blocked"] = {"record": record, "new_denied_hosts": new}
            add(checks.check_blocked_request(record, host, new))

            print("conversation: turn 1 here, stop the sandbox, resume it, turn 2 in a new process", flush=True)
            turn1 = agent_turn(sb, outputs, state, credential, QUESTION, new=True)
            stop = power(sb, "stop")
            resume = power(sb, "resume")
            try:
                after = SandboxFiles(sb, turn1["workspace"]).read_file(checks.FILE_NAME)
                file_after = [line.strip() for line in after.splitlines() if line.strip()]
            except Exception as exc:  # the check below fails and names what was found
                file_after = None
                print(f"   the file of turn 1 could not be read after the resume: {type(exc).__name__}: {str(exc)[:200]}")
            out_file = state / "records" / f"verify_turn2_{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
            child = subprocess.run([sys.executable, str(Path(__file__).resolve()), "ask", "--state", str(state), "--record", str(out_file), TURN2],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            turn2 = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else {"errors": [f"exit {child.returncode}: {child.stdout[-400:]}"]}
            records["conversation"] = {"turn1": turn1, "stop": stop, "resume": resume, "file_after_resume": file_after, "turn2": turn2}
            add(checks.check_conversation(turn1, turn2, stop, resume, file_after))
    except Exception as exc:
        add([checks.check("verify ran to the end", False, f"{type(exc).__name__}: {str(exc)[:400]}")])
    status = checks.status_of(rows)
    out_file = Path(a.out) if a.out else state / f"verify-checks-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    save(out_file, {"status": status, "full": bool(a.full), "finishedUtc": utc_now(), "checks": rows, "records": records})
    print(f"VERIFY={status} checks={len(rows)} file={out_file}")
    return 0 if status == "PASS" else 1


def cmd_ask(a, outputs, sb, state, credential) -> int:
    if not a.text:
        print("ask needs a question, for example: ask \"Convert EUR 5,000 into JPY at the latest ECB reference rate.\"")
        return 2
    doc = agent_turn(sb, outputs, state, credential, " ".join(a.text), new=a.new)
    if a.record:
        save(Path(a.record), doc)
    usage = doc.get("usage") or {}
    tools = ", ".join(f"{t.get('name')} {t.get('seconds')} s" for t in doc.get("tool_calls") or []) or "none"
    turns = doc.get("harness_turns") or []
    print(f"conversation {doc['thread_id'][:8]}, message {(doc.get('messages_before') or 0) + 1} of the LangGraph thread: {doc['continuity']['detail']}")
    print(doc.get("answer") or "")
    errors = (doc.get("errors") or []) + [e for t in turns for e in t.get("errors") or []]
    for err in errors:
        print(f"error: {err}")
    print(f"{doc.get('turn_seconds')} s; LangGraph agent: {usage.get('model_calls')} call(s) to {doc.get('agent_model')}, {usage.get('input_tokens')} input and "
          f"{usage.get('output_tokens')} output tokens; tools: {tools}")
    for t in turns:
        h = t.get("usage") or {}
        print(f"   harness turn {t.get('turn')} in this process ({t.get('pid')}): {t.get('turn_seconds')} s, {h.get('model_calls')} call(s) to "
              f"{doc.get('harness_model')}, {h.get('input_tokens')} input tokens; tools {[c.get('name') for c in t.get('tool_calls') or []]}")
    cmds = doc.get("sandbox_execs") or []
    if cmds:
        print(f"   commands in the sandbox: {len(cmds)}, {round(sum(e.get('seconds') or 0 for e in cmds), 2)} s in all")
    return 1 if errors else 0


def cmd_status(a, outputs, sb, state) -> int:
    doc = retry(sb.get)
    now = getattr(doc.state, "value", doc.state)
    print(f"sandbox {sb.sandbox_id}: {now}; lifecycle {json.dumps(plain(doc.get('lifecycle') or {}), default=str)}")
    ports = list(doc.get("ports") or [])
    print(f"open ports: {json.dumps(plain(ports), default=str) if ports else 'none'}")
    policy = plain(retry(sb.get_egress_policy))
    http = policy.get("http") or policy
    print(f"egress: default {http.get('defaultAction')}, allowed {checks.allowed_hosts(policy) or 'no host'}, enforcement {http.get('enforcementMode')}")
    known = state / "conversation.json"
    if known.exists():
        last = json.loads(known.read_text(encoding="utf-8"))
        print(f"conversation on this machine: LangGraph thread {last.get('thread_id')}, harness session {last.get('session_id')}, "
              f"{last.get('turns')} turn(s), workspace {last.get('workspace')} in the sandbox, last answered {last.get('answeredUtc')}")
    else:
        print("conversation on this machine: none yet; the next ask starts one")
    return 0


def cmd_egress(a, outputs, sb, state) -> int:
    decisions = plain(retry(sb.get_egress_decisions))
    http = decisions.get("http") or {}
    for verdict in ("allowed", "denied"):
        rows = http.get(verdict) or []
        counts = Counter(r.get("host") for r in rows)
        last = max((str(r.get("timestamp", "")) for r in rows), default="-")
        print(f"{verdict}: {len(rows)} request(s), latest {last}")
        for host, n in counts.most_common():
            print(f"   {n:4d}  {host}")
    print("The platform keeps the latest requests only, so earlier ones are not listed.")
    save(state / "egress-decisions.json", decisions)
    return 0


def cmd_power(a, outputs, sb, state) -> int:
    if a.cmd == "delete":
        retry(sb.delete)
        known = state / "sandbox.json"
        known.rename(known.with_name(f"sandbox.deleted-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"))
        print(f"sandbox {sb.sandbox_id}: deleted")
        return 0
    record = power(sb, a.cmd)
    print(f"sandbox {sb.sandbox_id}: {record['state_before']} -> {record['state_after']} in {record['seconds']} s")
    return 0 if record["state_after"] == ("Stopped" if a.cmd == "stop" else "Running") else 1


COMMANDS = {"create": cmd_create, "lock": cmd_lock, "hello": cmd_hello, "verify": cmd_verify, "ask": cmd_ask,
            "status": cmd_status, "egress": cmd_egress, "stop": cmd_power, "resume": cmd_power, "delete": cmd_power}


def connect(state: Path):
    """(outputs, credential, sandbox group client) of the deployment in the state folder."""
    outputs = json.loads((state / "outputs.json").read_text(encoding="utf-8-sig"))
    from azure.containerapps.sandbox import SandboxGroupClient, endpoint_for_region
    from azure.identity import AzureCliCredential

    credential = CachedCredential(AzureCliCredential(tenant_id=outputs.get("tenantId") or "", process_timeout=90))
    group = SandboxGroupClient(endpoint_for_region(outputs["location"]), credential, subscription_id=outputs["subscriptionId"],
                               resource_group=outputs["resourceGroup"], sandbox_group=outputs["sandboxGroup"])
    return outputs, credential, group


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=list(COMMANDS))
    ap.add_argument("text", nargs="*", help="the question of ask")
    ap.add_argument("--state", required=True, help="state folder of the deployment, written by infra/up.ps1")
    ap.add_argument("--new", action="store_true", help="ask: start a new conversation")
    ap.add_argument("--full", action="store_true", help="verify: add the blocked request and the conversation across a stop and a new process")
    ap.add_argument("--out", help="verify: file for the checks")
    ap.add_argument("--record", help=argparse.SUPPRESS)  # ask: also write the record of the turn to this file (verify --full)
    a = ap.parse_intermixed_args()  # the question may come before or after the options
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)  # each line shows at once, also when a script pipes the output
    state = Path(a.state)
    if not (state / "outputs.json").exists():
        print(f"{state / 'outputs.json'} not found: run ./infra/up.ps1 -ResourceGroup <group> first")
        return 2
    outputs, credential, group = connect(state)
    try:
        if a.cmd == "create":
            return cmd_create(a, outputs, group, state)
        known = state / "sandbox.json"
        if not known.exists():
            print(f"{known} not found: no sandbox was created for this deployment; run ./infra/up.ps1 again")
            return 2
        sb = group.get_sandbox_client(json.loads(known.read_text(encoding="utf-8"))["sandboxId"])
        if a.cmd in ("hello", "verify", "ask"):  # these run the models with your sign-in
            return COMMANDS[a.cmd](a, outputs, sb, state, credential)
        return COMMANDS[a.cmd](a, outputs, sb, state)
    except Exception as exc:  # one line instead of a page of traceback
        print(f"ERROR {a.cmd}: {type(exc).__name__}: {str(exc)[:500]}")
        return 2
    finally:
        group.close()


if __name__ == "__main__":
    sys.exit(main())
