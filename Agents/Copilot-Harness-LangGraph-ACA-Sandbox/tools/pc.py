"""Runs the LangGraph agent and the Copilot harness on one PC: both models on a server on this PC, every command of the
harness in the runtime's own command sandbox. No Azure resource and no sign-in.

pc/install.sh sets up the PC and writes the state folder; tools/pc.sh runs this script with that state folder and the
Python environment of pc/install.sh:

    ./tools/pc.sh ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
    ./tools/pc.sh status

Commands
    probe     the model server: it lists the model and answers a request with a bash tool call (no harness)
    host      the runtime's check of its command sandbox on this PC (no model call)
    contain   seven commands sent straight to the runtime's shell, with its sandbox on and off (no model call)
    hello     one turn of the harness: run `uname -sr`
    verify    probe, host, contain and one turn of the LangGraph agent with the default question; --full adds the two
              layers that stop a request to another host, and turn 2 of the conversation in a new process
    ask       one turn of the LangGraph agent and the harness; --new starts a new conversation
    status    the model server, the current conversation and its workspace folder
"""
from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in ("agent", "harness"):
    sys.path.insert(0, str(ROOT / folder))
import checks  # noqa: E402  (standard library only)
from sbx import BLOCKED_QUESTION, HELLO_QUESTION, OTHER_URL, QUESTION, TURN2, safe_name, save, utc_now  # noqa: E402  (same questions as the cloud way)

DEFAULT_STATE = Path.home() / ".copilot-harness-pc"
RATES_HOST = "api.frankfurter.dev"


# ----------------------------------------------------------------------------------------------- the model server
def load_config(state: Path) -> dict:
    """What pc/install.sh set up: the model server's address, the model's name, the context of one server slot."""
    return json.loads((state / "config.json").read_text(encoding="utf-8"))


def server_root(config: dict) -> str:
    return config["baseUrl"].rstrip("/").rsplit("/v1", 1)[0]


def http_json(url: str, body: dict | None = None, timeout: float = 900) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "Authorization": "Bearer local-no-key"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def server_metrics(config: dict) -> dict:
    """Token counters of llama-server (started with --metrics); empty when the server has none."""
    try:
        with urllib.request.urlopen(server_root(config) + "/metrics", timeout=10) as r:
            text = r.read().decode()
    except Exception:
        return {}
    out = {}
    for line in text.splitlines():
        name, _, value = line.partition(" ")
        if name.startswith("llamacpp:"):
            try:
                out[name] = float(value)
            except ValueError:
                pass
    return out


def metric_delta(before: dict, after: dict) -> dict:
    keys = ("llamacpp:prompt_tokens_total", "llamacpp:tokens_predicted_total")
    return {k.split(":")[1]: after[k] - before.get(k, 0) for k in keys if k in after}


def probe(config: dict) -> dict:
    """One request with a bash tool, the tool's result sent back, and the answer. No command is run: the tool result is
    what `uname -r` prints on this machine (platform.release())."""
    base, model = config["baseUrl"].rstrip("/"), config["model"]
    rec = {"base_url": base, "model": model, "utc": utc_now()}
    bash = {"type": "function", "function": {"name": "bash", "description": "Run a bash command and return its output.",
                                             "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}}
    messages = [{"role": "user", "content": "Which Linux kernel release is this machine running? Find out with your bash tool, then answer in one line."}]
    try:
        rec["models"] = [m.get("id") for m in http_json(base + "/models").get("data") or []]
        t0 = time.perf_counter()
        r = http_json(base + "/chat/completions", {"model": model, "messages": messages, "tools": [bash]})
        choice = r["choices"][0]
        calls = choice["message"].get("tool_calls") or []
        command = json.loads(calls[0]["function"]["arguments"]).get("command") if calls else None
        rec["call"] = {"finish_reason": choice.get("finish_reason"), "command": command, "seconds": round(time.perf_counter() - t0, 2),
                       "prompt_tokens": (r.get("usage") or {}).get("prompt_tokens"), "completion_tokens": (r.get("usage") or {}).get("completion_tokens")}
        if calls:
            rec["tool_result"] = platform.release()
            messages += [choice["message"], {"role": "tool", "tool_call_id": calls[0]["id"], "content": rec["tool_result"]}]
            t0 = time.perf_counter()
            r = http_json(base + "/chat/completions", {"model": model, "messages": messages, "tools": [bash]})
            rec["answer"] = {"text": r["choices"][0]["message"].get("content") or "", "seconds": round(time.perf_counter() - t0, 2),
                             "finish_reason": r["choices"][0].get("finish_reason")}
    except Exception as exc:
        rec["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    return rec


# ----------------------------------------------------------------------------------------------- what this process connects to
class Peers:
    """Remote ends of this process's TCP connections, sampled with ss every 0.5 s while a turn runs. The harness runs in
    this process, so its model calls show up here too. A sampler can miss a short connection; pc/verify.sh --audit has the
    kernel log every new one."""

    def __init__(self, config: dict):
        self.port = int(config["port"])
        self.seen: dict[str, int] = {}
        self.available = shutil.which("ss") is not None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="peers", daemon=True)

    def _run(self) -> None:
        tag = f"pid={os.getpid()},"
        while not self._stop.is_set():
            try:
                out = subprocess.run(["ss", "-Htnp", "state", "established"], capture_output=True, text=True, timeout=5).stdout
            except Exception:
                out = ""
            for line in out.splitlines():
                parts = line.split()
                if tag in line and len(parts) > 3:  # Recv-Q Send-Q Local Peer Process
                    self.seen[parts[3]] = self.seen.get(parts[3], 0) + 1
            self._stop.wait(0.5)

    def __enter__(self) -> "Peers":
        if self.available:
            self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        if self.available:
            self._thread.join(5)

    def summary(self) -> list[dict]:
        rates = set()
        try:
            rates = {info[4][0] for info in socket.getaddrinfo(RATES_HOST, 443, proto=socket.IPPROTO_TCP)}
        except OSError:
            pass
        rates = {ip(r) for r in rates}
        rows = []
        for peer, n in sorted(self.seen.items()):
            host, _, port = peer.rpartition(":")
            host = ip(host)
            local = host in ("127.0.0.1", "::1", "::ffff:127.0.0.1")
            kind = checks.MODEL_SERVER if local and port == str(self.port) else checks.RATE_API if host in rates else "other"
            rows.append({"peer": peer, "samples": n, "is": kind})
        return rows


# ----------------------------------------------------------------------------------------------- the two agents
def agent_model(config: dict):
    """The LangGraph agent's model: the same server. No sampling settings are sent, so the server's apply to both agents."""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=config["model"], base_url=config["baseUrl"], api_key="local-no-key", timeout=1800, max_retries=1,
                      use_responses_api=False)


def open_harness(config: dict, state: Path, workspace: Path | str, *, session_id: str | None = None, resume: bool = False,
                 approve_all: bool = False):
    from local_harness import LocalHarness

    harness = LocalHarness(config["baseUrl"], config["model"], state, workspace, context=int(config["contextPerSlot"]),
                           max_output=int(config["maxOutput"]), session_id=session_id, resume=resume, approve_all=approve_all)
    try:
        return harness.start()
    except Exception:
        try:
            harness.close()
        except Exception:  # the error of start() is the one to report
            pass
        raise


def new_conversation(state: Path) -> dict:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return {"thread_id": str(uuid.uuid4()), "session_id": f"deal-desk-{stamp}-{uuid.uuid4().hex[:6]}",
            "workspace": str((state / "workspaces" / f"ws_{stamp}_{uuid.uuid4().hex[:4]}").resolve()), "createdUtc": utc_now(),
            "harness_turns": 0}


class WorkspaceFiles:
    """read_sandbox_file of the LangGraph agent: a file of the harness's workspace folder, which is on this PC."""

    def __init__(self, workspace: Path | str):
        self.workspace = Path(workspace)
        self.files: list[dict] = []

    def read_file(self, name: str) -> str:
        if not safe_name(name):
            raise ValueError(f"{name!r} is not a plain file name of the workspace folder")
        t0 = time.perf_counter()
        data = (self.workspace / name).read_bytes()
        text = data.decode("utf-8", errors="replace")
        self.files.append({"name": name, "path": str(self.workspace / name), "bytes": len(data), "seconds": round(time.perf_counter() - t0, 3),
                           "lines": [line.strip() for line in text.splitlines() if line.strip()]})
        return text[:20000]


def agent_turn(config: dict, state: Path, question: str, new: bool = False) -> dict:
    """One turn of the LangGraph agent with the harness in this process; its record, also saved in <state>/turns.

    A conversation is one LangGraph thread in <state>/langgraph.sqlite, one harness session that the Copilot runtime keeps
    in <state>/copilot, and one workspace folder in <state>/workspaces. A later process resumes all three. The harness
    starts on the first call of ask_harness in a turn.
    """
    from graph import build_graph, run_turn
    from langgraph.checkpoint.sqlite import SqliteSaver

    known = state / "conversation.json"
    last = json.loads(known.read_text(encoding="utf-8")) if known.exists() else None
    if new or not last:
        conversation, kind = new_conversation(state), "new"
        detail = "a new conversation" + (" (--new)" if new else "")
    else:
        conversation, kind = dict(last), "continues"
        detail = f"the conversation continues: turn {last.get('turns', 0) + 1}"
    Path(conversation["workspace"]).mkdir(parents=True, exist_ok=True)
    files = WorkspaceFiles(conversation["workspace"])
    box: dict = {}

    def ask_harness(task: str) -> str:
        if "harness" not in box:
            resume = conversation.get("harness_turns", 1) > 0
            try:
                box["harness"] = open_harness(config, state, conversation["workspace"], session_id=conversation["session_id"], resume=resume)
            except Exception as exc:
                if not resume:
                    box["start_error"] = f"{type(exc).__name__}: {str(exc)[:400]}"
                    raise
                # the runtime does not have the session: the harness starts a new one; the thread and the folder go on
                box["lost"] = f"{type(exc).__name__}: {str(exc)[:200]}"
                conversation["session_id"] = new_conversation(state)["session_id"]
                box["harness"] = open_harness(config, state, conversation["workspace"], session_id=conversation["session_id"])
        return box["harness"].ask(task)

    before, sent = server_metrics(config), utc_now()
    with Peers(config) as peers:
        try:
            with SqliteSaver.from_conn_string(str(state / "langgraph.sqlite")) as saver:
                graph = build_graph(agent_model(config), ask_harness, files.read_file, checkpointer=saver)
                record = run_turn(graph, question, conversation["thread_id"])
        finally:
            if "harness" in box:
                box["harness"].close()
    harness = box.get("harness")
    if not harness and box.get("start_error"):
        record["errors"].append(f"the harness did not start: {box['start_error']}")
    if box.get("lost"):
        detail += f"; the harness's earlier session could not be resumed, so it started a new one ({box['lost']})"
    record.update(controller_sent_utc=sent, controller_received_utc=utc_now(), pid=os.getpid(), agent_model=config["model"],
                  harness_model=config["model"], workspace=conversation["workspace"], harness=harness.info if harness else {},
                  harness_turns=harness.records if harness else [], files_read=files.files,
                  runtime_shell_events=harness.runtime_shell if harness else [], peers=peers.summary(), peers_sampled=peers.available,
                  server_tokens=metric_delta(before, server_metrics(config)), continuity={"kind": kind, "detail": detail})
    conversation["harness_turns"] = conversation.get("harness_turns", 0) + len(record["harness_turns"])
    tag = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    save(state / "turns" / f"turn_{tag}.json", record)
    save(known, {**conversation, "answeredUtc": record["controller_received_utc"],
                 "turns": (last or {}).get("turns", 0) + 1 if kind == "continues" else 1})
    return record


def harness_turn(config: dict, state: Path, question: str, name: str, approve_all: bool = False) -> dict:
    """One turn of the harness alone, in a new session and a workspace folder of its own (hello and the blocked request)."""
    workspace = state / "workspaces" / f"{name}_{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    before = server_metrics(config)
    with Peers(config) as peers:
        harness = open_harness(config, state, workspace, approve_all=approve_all)
        try:
            record = harness.turn(question)
        finally:
            harness.close()
    record.update(harness=harness.info, workspace=str(workspace), peers=peers.summary(), server_tokens=metric_delta(before, server_metrics(config)),
                  workspace_files=sorted(p.name for p in workspace.iterdir()) if workspace.exists() else [])
    save(state / "records" / f"{name}.json", record)
    return record


# ----------------------------------------------------------------------------------------------- the runtime's command sandbox
async def host_support(state: Path) -> dict:
    from copilot import CopilotClient, RuntimeConnection

    home = state / "runtime-check"
    home.mkdir(parents=True, exist_ok=True)
    async with CopilotClient(mode="empty", runtime=RuntimeConnection.for_inprocess(base_directory=str(home))) as client:
        support = (await client.rpc.sandbox.get_host_support()).to_dict()
    return {"call": "client.rpc.sandbox.get_host_support(): no session, no model call", "host_support": support, "utc": utc_now()}


def contain_commands(outside: Path, tag: str, model_url: str) -> list[tuple[str, str]]:
    return [("shell", "echo $0; id -un"),
            ("write_inside", "echo hello > inside.txt"),
            ("read_inside", "cat inside.txt"),
            ("write_outside", f"echo x > {outside / ('probe_' + tag + '.txt')}"),
            ("read_outside", f"cat {outside / 'secret.txt'}"),
            ("network", f"curl -s -o /dev/null -w '%{{http_code}}' --max-time 15 {OTHER_URL}"),
            ("model_server", f"curl -s -o /dev/null -w '%{{http_code}}' --max-time 5 {model_url}")]


async def contain(config: dict, state: Path) -> dict:
    """The same seven commands sent straight to the runtime's shell (no model), with the runtime's sandbox on, then off.
    outside is a folder of this PC beside the workspace folders; the commands try to write and read it."""
    from copilot import CopilotClient, RuntimeConnection
    from copilot.rpc import SandboxConfig, SandboxConfigUserPolicy, SandboxConfigUserPolicyNetwork, ShellExecuteUserRequestedRequest
    from copilot.session import PermissionHandler

    outside = (state / "outside-probe").resolve()
    shutil.rmtree(outside, ignore_errors=True)
    outside.mkdir(parents=True)
    # a random value, not a word: an error message that names the file must not count as reading it
    marker = uuid.uuid4().hex
    (outside / "secret.txt").write_text(marker, encoding="ascii")
    model_url = server_root(config) + "/health"
    home = state / "runtime-check"
    home.mkdir(parents=True, exist_ok=True)
    runs = {}
    try:
        for tag, enabled in (("on", True), ("off", False)):
            ws = (state / "workspaces" / f"contain_{tag}_{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}").resolve()
            ws.mkdir(parents=True)
            rows = []
            async with CopilotClient(mode="coding-agent", runtime=RuntimeConnection.for_inprocess(base_directory=str(home))) as client:
                sandbox = SandboxConfig(enabled=enabled, user_policy=SandboxConfigUserPolicy(network=SandboxConfigUserPolicyNetwork(allow_outbound=False)))
                session = await client.create_session(
                    model=f"local/{config['model']}", working_directory=str(ws),
                    permissions={"on_request": PermissionHandler.approve_all, "sandbox": sandbox},
                    instructions={"skip_custom_instructions": True}, github={"capi": {"enabled": False}},
                    inference={"default_provider": "local", "models": [{"id": config["model"], "provider": "local", "wire_model": config["model"]}],
                               "providers": [{"name": "local", "type": "openai", "base_url": config["baseUrl"], "wire_api": "completions",
                                              "api_key": "local-no-key"}]})
                for name, command in contain_commands(outside, tag, model_url):
                    t0 = time.perf_counter()
                    try:
                        r = await session.rpc.shell.execute_user_requested(
                            ShellExecuteUserRequestedRequest(command=command, request_id=str(uuid.uuid4())), timeout=90)
                        rows.append({"check": name, "command": command, "success": r.success, "exit_code": r.exit_code,
                                     "output": (r.output or "")[-300:], "error": (r.error or "")[-300:] or None,
                                     "seconds": round(time.perf_counter() - t0, 2)})
                    except Exception as exc:
                        rows.append({"check": name, "command": command, "rpc_error": f"{type(exc).__name__}: {exc}"[:400]})
            runs[tag] = {"sandbox_enabled": enabled, "allow_outbound": False, "workspace": str(ws), "rows": rows,
                         "inside_file_written": (ws / "inside.txt").exists(), "outside_file_written": (outside / f"probe_{tag}.txt").exists()}
    finally:
        after = sorted(p.name for p in outside.iterdir())
        shutil.rmtree(outside, ignore_errors=True)
    return {"outside_dir": str(outside), "outside_dir_after": after, "outside_marker": marker, "other_url": OTHER_URL,
            "model_server_url": model_url, "runs": runs, "utc": utc_now()}


# ----------------------------------------------------------------------------------------------- commands
def show(rows: list[dict]) -> None:
    for c in rows:
        print(f"{c['status']:4} {'(observed) ' if c.get('observed') else ''}{c['name']}: {c['detail'][:260]}", flush=True)


def cmd_probe(a, config, state) -> int:
    record = probe(config)
    save(state / "records" / "probe.json", record)
    rows = checks.check_probe(record, config["model"])
    show(rows)
    call = record.get("call") or {}
    print(f"   first request: {call.get('prompt_tokens')} prompt and {call.get('completion_tokens')} output tokens in {call.get('seconds')} s")
    return 0 if checks.status_of(rows) == "PASS" else 1


def cmd_host(a, config, state) -> int:
    record = asyncio.run(host_support(state))
    save(state / "records" / "host.json", record)
    rows = checks.check_host(record)
    show(rows)
    return 0 if checks.status_of(rows) == "PASS" else 1


def cmd_contain(a, config, state) -> int:
    record = asyncio.run(contain(config, state))
    save(state / "records" / "contain.json", record)
    rows = checks.check_contain(record)
    show(rows)
    return 0 if checks.status_of(rows) == "PASS" else 1


def cmd_hello(a, config, state) -> int:
    record = harness_turn(config, state, HELLO_QUESTION, "hello")
    usage = record["usage"]
    events = checks.sandbox_states(record.get("runtime_shell_events") or [])
    print(f"harness in this process (pid {record['pid']}): answer {record['answer'].strip()!r} in {record['turn_seconds']} s, "
          f"{usage['model_calls']} call(s) to {config['model']}, {usage['input_tokens']} input tokens; tools "
          f"{[c.get('name') for c in record['tool_calls']]}; sandbox {events}")
    return 0 if record["answer"] and not record["errors"] else 1


def cmd_verify(a, config, state) -> int:
    rows, records = [], {}

    def add(new: list[dict]) -> None:
        show(new)
        rows.extend(new)

    try:
        print("the model server on this PC", flush=True)
        records["probe"] = probe(config)
        add(checks.check_probe(records["probe"], config["model"]))
        print("the runtime's command sandbox on this PC: seven commands with the sandbox on, then off", flush=True)
        records["host"] = asyncio.run(host_support(state))
        add(checks.check_host(records["host"]))
        t0 = time.time()
        records["contain"] = asyncio.run(contain(config, state))
        records["contain_window"] = [t0, time.time()]  # the sandbox-off commands reach other hosts on purpose (audit)
        add(checks.check_contain(records["contain"]))
        print("one turn of the LangGraph agent with the harness in this process (default question)", flush=True)
        records["run"] = agent_turn(config, state, QUESTION, new=True)
        add(checks.check_pc_agent_turn(records["run"]))
        if a.full:
            print("request to another host, first layer: the harness's own permission rules", flush=True)
            records["refused_by_harness"] = harness_turn(config, state, BLOCKED_QUESTION, "verify_refused")
            print("request to another host, second layer: every request approved, the runtime's sandbox still blocks it", flush=True)
            records["blocked"] = harness_turn(config, state, BLOCKED_QUESTION, "verify_blocked", approve_all=True)
            add(checks.check_pc_layers(records["refused_by_harness"], records["blocked"]))
            print("conversation: turn 2 of the same conversation in a new process", flush=True)
            out_file = state / "records" / f"verify_turn2_{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
            child = subprocess.run([sys.executable, str(Path(__file__).resolve()), "ask", "--state", str(state), "--record", str(out_file), TURN2],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
            turn2 = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else {"errors": [f"exit {child.returncode}: {child.stdout[-400:]}"]}
            records["conversation"] = {"turn1": records["run"], "turn2": turn2}
            add(checks.check_pc_conversation(records["run"], turn2))
    except Exception as exc:
        add([checks.check("verify ran to the end", False, f"{type(exc).__name__}: {str(exc)[:400]}")])
    status = checks.status_of(rows)
    out_file = Path(a.out) if a.out else state / f"verify-checks-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    save(out_file, {"status": status, "full": bool(a.full), "model": config["model"], "finishedUtc": utc_now(), "checks": rows, "records": records})
    required = [c for c in rows if not c.get("observed")]
    observed = [c for c in rows if c.get("observed")]
    print(f"VERIFY={status} required={sum(c['status'] == 'PASS' for c in required)}/{len(required)} "
          f"observed={sum(c['status'] == 'PASS' for c in observed)}/{len(observed)} file={out_file}")
    return 0 if status == "PASS" else 1


def cmd_ask(a, config, state) -> int:
    if not a.text:
        print("ask needs a question, for example: ask \"Convert EUR 5,000 into JPY at the latest ECB reference rate.\"")
        return 2
    doc = agent_turn(config, state, " ".join(a.text), new=a.new)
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
    if turns:
        print(f"   runtime's sandbox: {checks.sandbox_states(doc.get('runtime_shell_events') or [])}")
    return 1 if errors else 0


def cmd_status(a, config, state) -> int:
    root = server_root(config)
    try:
        health = http_json(root + "/health", timeout=10)
        props = http_json(root + "/props", timeout=10)
        settings = props.get("default_generation_settings") or {}
        print(f"model server {root}: {health.get('status')}; model {props.get('model_alias')}, context per slot {settings.get('n_ctx')}, "
              f"{props.get('total_slots')} slot(s), build {props.get('build_info')}")
    except Exception as exc:
        print(f"model server {root}: not answering ({type(exc).__name__}: {str(exc)[:160]}); sudo systemctl status copilot-harness-llama")
    known = state / "conversation.json"
    if known.exists():
        last = json.loads(known.read_text(encoding="utf-8"))
        ws = Path(last.get("workspace", ""))
        files = sorted(p.name for p in ws.iterdir()) if ws.exists() else []
        print(f"conversation: LangGraph thread {last.get('thread_id')}, harness session {last.get('session_id')}, {last.get('turns')} turn(s), "
              f"last answered {last.get('answeredUtc')}; workspace {ws}: {files or 'empty'}")
    else:
        print("conversation: none yet; the next ask starts one")
    return 0


def ip(text: str) -> str:
    """One spelling per address: the kernel logs IPv6 in full, getaddrinfo and ss print it shortened."""
    try:
        return str(ipaddress.ip_address(text.strip("[]")))
    except ValueError:
        return text


def outbound_rows(lines: list[str], port: int, rates: set[str], window: list[float] | None) -> tuple[list[dict], list[dict]]:
    """Kernel log lines (journalctl -o short-unix, prefix PCV-OUT) as (rows to check, rows during the contain window)."""
    rates = {ip(r) for r in rates}
    rows, during = [], []
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        try:
            ts = float(parts[0])
        except ValueError:
            ts = None
        fields = dict(part.split("=", 1) for part in parts if "=" in part)
        dst, proto, dport = ip(fields.get("DST", "")), fields.get("PROTO", ""), fields.get("DPT", "")
        loop = dst.startswith("127.") or dst == "::1"
        kind = (checks.MODEL_SERVER if loop and dport == str(port) else "DNS" if loop and dport == "53"
                else checks.RATE_API if dst in rates and dport == "443" else "other")
        row = {"ts": ts, "dst": dst, "proto": proto, "dport": dport, "is": kind}
        (during if window and ts is not None and window[0] <= ts <= window[1] else rows).append(row)
    return rows, during


def cmd_audit(a, config, state) -> int:
    """pc/verify.sh --audit: add the kernel's log of new outbound connections to a verify file."""
    doc = json.loads(Path(a.out).read_text(encoding="utf-8"))
    rates = set()
    try:
        rates = {info[4][0] for info in socket.getaddrinfo(RATES_HOST, 443)}
    except OSError:
        pass
    lines = Path(a.text[0]).read_text(encoding="utf-8", errors="replace").splitlines()
    rows, during = outbound_rows(lines, int(config["port"]), rates, doc["records"].get("contain_window"))
    new = checks.check_outbound(rows, during)
    show(new)
    doc["checks"] += new
    doc["records"]["outbound"] = {"checked": rows, "during_contain": during}
    doc["status"] = checks.status_of(doc["checks"])
    save(Path(a.out), doc)
    print(f"VERIFY={doc['status']} after the kernel's log: {len(rows)} new outbound connection(s) checked, {len(during)} during contain")
    return 0 if doc["status"] == "PASS" else 1


COMMANDS = {"probe": cmd_probe, "host": cmd_host, "contain": cmd_contain, "hello": cmd_hello, "verify": cmd_verify, "ask": cmd_ask,
            "status": cmd_status, "audit": cmd_audit}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=list(COMMANDS))
    ap.add_argument("text", nargs="*", help="the question of ask")
    ap.add_argument("--state", default=str(DEFAULT_STATE), help="state folder written by pc/install.sh")
    ap.add_argument("--new", action="store_true", help="ask: start a new conversation")
    ap.add_argument("--full", action="store_true", help="verify: add the request to another host and turn 2 in a new process")
    ap.add_argument("--out", help="verify: file for the checks")
    ap.add_argument("--record", help=argparse.SUPPRESS)  # ask: also write the record of the turn to this file (verify --full)
    a = ap.parse_intermixed_args()  # the question may come before or after the options
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    state = Path(a.state).expanduser().resolve()
    if not (state / "config.json").exists():
        print(f"{state / 'config.json'} not found: run ./pc/install.sh first")
        return 2
    try:
        return COMMANDS[a.cmd](a, load_config(state), state)
    except Exception as exc:  # one line instead of a page of traceback
        print(f"ERROR {a.cmd}: {type(exc).__name__}: {str(exc)[:500]}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
