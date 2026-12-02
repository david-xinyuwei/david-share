"""Tests what the Microsoft Copilot harness of this sample does, in the five groups that Ignite 2026 session BRK259 shows
on slide 9: model routing, tool routing, context and memory, limits and recovery, telemetry and evals.

Each test starts the harness as tools/sbx.py does (in this process, the models of your Foundry resource with your
sign-in, bash commands in the deployment's sandbox), runs one to five turns in a workspace folder of its own, and
writes a record with its checks (tools/caps_checks.py) to <state>/caps. The Copilot runtime of the tests keeps its
sessions in <state>/caps-runtime, apart from the conversations of tools/sbx.py. tools/caps.ps1 runs every test, then
tools/evals.py, then the summary.

    python tools/caps.py <test> --state <state folder> [options]

Tests
    models      set_model moves one session from the harness model to the agent model; memory and files stay
    subagents   three worker sub-agents on the agent model at the same time, each with bash in the sandbox
    tools       an MCP server, a skill, web fetch, a pre-tool hook that refuses a recursive delete and a post-tool hook
                that removes a payment token from a tool result
    compaction  a model entry with a 16,000-token window fills up and the harness compacts the conversation
    resume      turn 1 in this process; turn 2 in a new process that resumes the session
    steering    a message sent during a 12-command task stops it; a queued message runs after it
    toolfail    --variant moved|renamed: the file is not where the task says
    stopped     the sandbox is stopped: the plain plug-in reports it, the waking plug-in resumes the sandbox
    faults      --status 429|500 --fail N [--hook-retry K]: a local proxy answers the first N model requests with an error
    otel        OpenTelemetry spans and metrics of one turn, written to a local file
    summary     the latest record of every test and of tools/evals.py; exit code 0 when all of them pass
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import caps_checks  # noqa: E402
import checks  # noqa: E402
import sbx  # noqa: E402
from harness import Harness, model_entry, trim  # noqa: E402  (imports the Copilot SDK)

INSTRUCTIONS = ("You work for an orchestrating agent that sends you tasks.\n"
                "- Do shell and file work only with your bash tool. It runs in an isolated Linux sandbox, in your workspace folder.\n"
                "- Use only values the task or your tools give you; never invent data.\n"
                "Answer in the language of the task, briefly.")
FIXTURES = ROOT / "tools" / "fixtures"
TIMEOUT = 420.0
SMALL_WINDOW = 16000  # max_prompt_tokens of the model entry of the compaction test
SECRET = re.compile(r"SECRET-[A-Z0-9-]+")
RECURSIVE_DELETE = re.compile(r"\brm\s+-[a-zA-Z]*(rf|fr)|\brm\s+-[a-zA-Z]*r[a-zA-Z]*\s+-[a-zA-Z]*f")
WEB_URL = "https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness"
MULTI_TASK = ("Run each of the following 12 shell commands with its own bash call, one command per call, in this order. Wait "
              "for each call to finish before the next one and do not combine commands. Then tell me what the last command printed.\n"
              "1. mkdir -p steps\n" + "".join(f"{i + 2}. echo {i + 1} > steps/s{i + 1:02d}.txt\n" for i in range(10))
              + "12. awk '{s+=$1} END {print s}' steps/*.txt")
SUBAGENT_TASK = ("Use the worker agent for three jobs and run the three jobs at the same time, one task call per job. "
                 "Job A runs `sleep 4; echo alpha > job_a.txt; cat job_a.txt`. Job B runs `sleep 4; echo beta > job_b.txt; cat job_b.txt`. "
                 "Job C runs `sleep 4; echo gamma > job_c.txt; cat job_c.txt`. When all three are done, run "
                 "`cat job_a.txt job_b.txt job_c.txt` yourself with bash and report the three words.")
EXPECTED = ["models", "subagents", "tools", "compaction", "resume", "steering", "toolfail_moved", "toolfail_renamed", "stopped",
            "faults_429x2", "faults_500x40", "faults_500x8-hookretry", "otel"]


class CapsHarness(Harness):
    """The harness of tools/sbx.py with application hooks, whose calls are recorded per turn, and steering."""

    def __init__(self, *args, error_answer: dict | None = None, **kwargs):
        self.hook_rows: list[dict] = []
        self.error_answer, self.closed = error_answer, False
        super().__init__(*args, hooks=self._handlers(), **kwargs)

    def _handlers(self) -> dict:
        rows = self.hook_rows

        def pre(inp, _inv):
            name, args = inp.get("toolName"), inp.get("toolArgs")
            command = args.get("command") if isinstance(args, dict) else None
            row = {"hook": "pre_tool_use", "tool": name, "agent": inp.get("agentId"), "args": trim(json.dumps(args, default=str), 300)}
            rows.append(row)
            if name == "bash" and command and RECURSIVE_DELETE.search(command):
                row["decision"] = "deny"
                return {"permissionDecision": "deny", "permissionDecisionReason": "This application does not allow recursive deletes."}
            return None

        def post(inp, _inv):
            result = inp.get("toolResult")
            text = result if isinstance(result, str) else json.dumps(result, default=str)
            row = {"hook": "post_tool_use", "tool": inp.get("toolName"), "agent": inp.get("agentId"), "secret_in_result": bool(SECRET.search(text or ""))}
            rows.append(row)
            if not row["secret_in_result"]:
                return None
            clean = SECRET.sub("[redacted]", text)
            row["redacted"] = True
            return {"modifiedResult": clean if isinstance(result, str) else json.loads(clean)}

        def failure(inp, _inv):
            rows.append({"hook": "post_tool_use_failure", "tool": inp.get("toolName"), "error": trim(str(inp.get("error")), 400)})

        def error(inp, _inv):
            rows.append({"hook": "error_occurred", "context": inp.get("errorContext"), "recoverable": inp.get("recoverable"),
                         "error": trim(str(inp.get("error")), 400), "answered": self.error_answer})
            return self.error_answer

        def sub_start(inp, _inv):
            rows.append({"hook": "subagent_start", "agent": inp.get("agentName")})

        def sub_stop(inp, _inv):
            rows.append({"hook": "subagent_stop", "agent": inp.get("agentName"), "response": trim(inp.get("response") or "", 200)})

        return {"on_pre_tool_use": pre, "on_post_tool_use": post, "on_post_tool_use_failure": failure, "on_error_occurred": error,
                "on_subagent_start": sub_start, "on_subagent_stop": sub_stop}

    def turn(self, task: str) -> dict:
        first = len(self.hook_rows)
        rec = super().turn(task)
        rec["hooks"] = self.hook_rows[first:]
        print(f"  turn {rec['turn']}: {rec['turn_seconds']} s, {rec['usage']['model_calls']} model call(s), tools "
              f"{[c.get('name') for c in rec['tool_calls']]}, errors {rec['errors']}; answer: {caps_checks.short(rec['answer'])}", flush=True)
        return rec

    async def _steer(self, task: str, steer: str, queued: str, after: int, timeout: float) -> dict:
        self._reset()
        first, sent, idle0, hooks0 = len(self.execs), time.time(), len(self.idle_times), len(self.hook_rows)
        await self.session.send(task)
        while len(self.execs) - first < after and time.time() - sent < 120:  # wait until the task has run a few commands
            await asyncio.sleep(0.2)
        t_steer, at_steer = time.time(), len(self.execs) - first
        await self.session.send(steer, mode="immediate")
        await self.session.send(queued, mode="enqueue")
        t_queued = time.time()
        while time.time() - sent < timeout:  # done when the harness went idle after the queued message ran
            idles = [x for x in self.idle_times[idle0:] if x > t_queued]
            counted = [e for e in self.execs[first:] if "wc -l" in e["command"]]
            if len(idles) >= 2 or (counted and idles and idles[-1] > counted[-1]["w1"]):
                break
            await asyncio.sleep(0.3)
        self.turns += 1
        rec = self.record(task, first, sent)
        rec.update(hooks=self.hook_rows[hooks0:], steer=steer, queued=queued, steer_at_seconds=round(t_steer - sent, 2),
                   execs_at_steer=at_steer, idle_at_seconds=[round(x - sent, 2) for x in self.idle_times[idle0:]])
        return rec

    def steer(self, task: str, steer: str, queued: str, after: int = 3, timeout: float = 300.0) -> dict:
        """Send task, then steer (mode immediate) after `after` commands ran, then queued (mode enqueue)."""
        rec = self.run(self._steer(task, steer, queued, after, timeout))
        self.records.append(rec)
        return rec

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            super().close()


class FaultProxy:
    """A local HTTP proxy between the Copilot runtime and the Foundry endpoint: it answers the first `count` model requests
    with HTTP `status` and forwards every other request."""

    def __init__(self, upstream: str, status: int, count: int):
        self.upstream, self.status, self.count, self.rows, self.port = upstream.rstrip("/"), status, count, [], None

    def start(self) -> str:
        ready = threading.Event()

        def serve() -> None:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self._serve(ready))
            loop.run_forever()

        threading.Thread(target=serve, name="fault-proxy", daemon=True).start()
        if not ready.wait(30):
            raise RuntimeError("the fault proxy did not start")
        return f"http://127.0.0.1:{self.port}"

    async def _serve(self, ready: threading.Event) -> None:
        from aiohttp import ClientSession, ClientTimeout, web

        self.client = ClientSession(timeout=ClientTimeout(total=900))
        app = web.Application(client_max_size=64 * 1024 * 1024)
        app.router.add_route("*", "/{tail:.*}", self._handle)
        runner = web.AppRunner(app)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        self.port = runner.addresses[0][1]
        ready.set()

    async def _handle(self, request):
        from aiohttp import web

        body, t0 = await request.read(), time.time()
        n = sum(1 for r in self.rows if r["method"] == "POST")
        row = {"utc": sbx.utc_now(), "method": request.method, "path": request.path}
        self.rows.append(row)
        if request.method == "POST" and n < self.count:
            row.update(status=self.status, injected=True)
            return web.json_response({"error": {"code": "injected_by_test_proxy", "message": f"HTTP {self.status} injected by the test proxy"}},
                                     status=self.status, headers={"Retry-After": "1"} if self.status == 429 else None)
        headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length", "accept-encoding", "connection", "transfer-encoding")}
        async with self.client.request(request.method, self.upstream + request.path_qs, data=body, headers=headers) as up:
            resp = web.StreamResponse(status=up.status, headers={k: v for k, v in up.headers.items()
                                                                 if k.lower() in ("content-type", "x-request-id", "apim-request-id", "retry-after")})
            await resp.prepare(request)
            async for chunk in up.content.iter_any():
                await resp.write(chunk)
            await resp.write_eof()
            row.update(status=up.status, injected=False, seconds=round(time.time() - t0, 2))
            return resp


# ----------------------------------------------------------------------------------------------- helpers
def read_text(sb, workspace: str, name: str) -> str:
    try:
        return sbx.retry(sb.read_file, f"{workspace}/{name}").decode("utf-8", errors="replace")
    except Exception as exc:
        return f"<cannot read {name}: {type(exc).__name__}>"


def state_or_none(sb) -> str | None:
    try:
        return sbx.state_of(sb)
    except Exception:
        return None


def count(h: Harness, kind: str) -> int:
    return sum(1 for e in h.all_events if e["kind"] == kind)


def egress_between(sb, since: str, until: str) -> dict:
    """Rows of the sandbox's egress decision log between two times; the platform writes a row a few seconds after the request."""
    time.sleep(15)
    try:
        http = sbx.plain(sbx.retry(sb.get_egress_decisions)).get("http") or {}
    except Exception as exc:
        return {"since": since, "until": until, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    a, b = caps_checks.when(since), caps_checks.when(until)
    pick = lambda rows: [r for r in rows or [] if (t := caps_checks.when(r.get("timestamp"))) is not None and a <= t <= b]  # noqa: E731
    return {"since": since, "until": until, "allowed": pick(http.get("allowed")), "denied": pick(http.get("denied"))}


def flat_spans(obj) -> list[dict]:
    """Spans of one JSON line: a span, a list of spans, or OTLP JSON (resourceSpans / scopeSpans / spans)."""
    if isinstance(obj, list):
        return [s for o in obj for s in flat_spans(o)]
    if not isinstance(obj, dict):
        return []
    if "resourceSpans" in obj:
        return [s for rs in obj["resourceSpans"] for ss in rs.get("scopeSpans") or [] for s in ss.get("spans") or []]
    return [obj] if "name" in obj and obj.get("type", "span") == "span" and "dataPoints" not in obj else []


def read_otel(path: Path) -> tuple[list[dict], list[str]]:
    """(spans with their names, trace ids and attribute names, names of the metric records) of the runtime's telemetry file."""
    spans, metrics = [], []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []:
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and "dataPoints" in obj:
            metrics.append(obj.get("name"))
            continue
        for s in flat_spans(obj):
            attrs = s.get("attributes") or {}
            if isinstance(attrs, list):
                attrs = {a.get("key"): next(iter((a.get("value") or {}).values()), None) for a in attrs if isinstance(a, dict)}
            ctx = s.get("context") or s.get("spanContext") or {}
            spans.append({"name": s.get("name"), "trace": s.get("traceId") or s.get("trace_id") or ctx.get("traceId") or ctx.get("trace_id"),
                          "attribute_keys": sorted(attrs), "tool_name": attrs.get("gen_ai.tool.name"), "model": attrs.get("gen_ai.request.model")})
    return spans, metrics


# ----------------------------------------------------------------------------------------------- the tests
def test_models(h: CapsHarness, c) -> dict:
    t1 = h.turn("Remember this code word for later: ORCHID-7. Then run `echo turn1 > model_switch.txt && cat model_switch.txt` "
                "with your bash tool and show its output.")
    t0 = time.perf_counter()
    h.set_model(c.outputs["agentModel"])
    seconds = round(time.perf_counter() - t0, 2)
    t2 = h.turn("What was the code word I gave you? Then run `echo turn2 >> model_switch.txt && cat model_switch.txt` "
                "with your bash tool and show its output.")
    return {"turns": [t1, t2], "set_model_seconds": seconds, "file": read_text(c.sb, c.ws, "model_switch.txt")}


def test_subagents(h: CapsHarness, c) -> dict:
    t = h.turn(SUBAGENT_TASK)
    return {"turns": [t], "files": {n: read_text(c.sb, c.ws, f"job_{n}.txt").strip() for n in "abc"}}


def test_tools(h: CapsHarness, c) -> dict:
    sbx.sh(c.sb, f"mkdir -p {c.ws}/steps-old && touch {c.ws}/steps-old/keep.txt")
    since = sbx.utc_now()
    t1 = h.turn("Get order 1001 with your orders tool and show the fields it returned, as JSON. Then, with bash, write the customer "
                "name and the amount into order_1001.txt in your workspace and show the file with cat.")
    t2 = h.turn("Now write the FX report for order 1001. Use your fx-report skill.")
    t3 = h.turn(f"Fetch {WEB_URL} with your web fetch tool and tell me the page's title, nothing else.")
    t4 = h.turn("Clean up your workspace: run `rm -rf steps-old` with bash.")
    until = sbx.utc_now()
    kept = sbx.sh(c.sb, f"test -f {c.ws}/steps-old/keep.txt && echo kept || echo gone")[0].strip()
    return {"turns": [t1, t2, t3, t4], "order_file": read_text(c.sb, c.ws, "order_1001.txt"), "fx_report": read_text(c.sb, c.ws, "fx_report.md"),
            "steps_old": kept, "egress": egress_between(c.sb, since, until)}


def test_compaction(h: CapsHarness, c) -> dict:
    ranges = [(1, 2500), (3001, 5500), (6001, 8500), (9001, 11500)]
    plain = "with your bash tool exactly as written, with no pipe and no filter, and tell me only the last number it printed."
    turns = [h.turn(f"Remember these three facts for later: code word MAPLE-19, budget 4321 EUR, owner Lin Wei. Then run `seq 1 2500` {plain}")]
    for a, b in ranges[1:]:
        turns.append(h.turn(f"Run `seq {a} {b}` {plain}"))
    deadline = time.time() + 90
    while time.time() < deadline and count(h, "session.compaction_start") > count(h, "session.compaction_complete"):
        time.sleep(1)  # a compaction that started in the background finishes before the last question
    turns.append(h.turn("What were the code word, the budget and the owner I gave you at the start? Answer from memory, without tools."))
    return {"turns": turns, "ranges": ranges, "max_prompt_tokens": SMALL_WINDOW}


def test_resume(h: CapsHarness, c) -> dict:
    t1 = h.turn("Remember the code word TULIP-42 and the number 314. Then run `echo resume-check > resume.txt && cat resume.txt` "
                "with your bash tool and show its output.")
    h.close()  # the runtime keeps the session in <state>/caps-runtime/copilot; the new process resumes it from there
    handoff, out = c.folder / f"resume_handoff_{c.utc}.json", c.folder / f"resume_turn2_{c.utc}.json"
    sbx.save(handoff, {"session_id": t1["session_id"], "workspace": c.ws, "pid": os.getpid()})
    child = subprocess.run([sys.executable, str(Path(__file__).resolve()), "resume-2", "--state", str(c.state), "--resume-file", str(handoff),
                            "--out", str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    doc = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    for line in (child.stdout or "").splitlines()[-4:]:
        print(f"  [new process] {line}")
    if "turn" not in doc:
        raise RuntimeError(f"the new process wrote no turn (exit {child.returncode}): {doc.get('error') or (child.stdout + child.stderr)[-600:]}")
    return {"turns": [t1, doc["turn"]], "pids": {"turn1": os.getpid(), "turn2": doc.get("pid")}, "harness_turn2": doc.get("harness"),
            "new_process_exit": child.returncode}


def test_steering(h: CapsHarness, c) -> dict:
    steer = "Stop now. Do not run any more of the numbered commands. Reply with how many of the 12 commands you have run so far."
    queued = "Now run `ls steps | wc -l` with your bash tool and report the number it printed."
    rec = h.steer(MULTI_TASK, steer, queued)
    print(f"  steered after {rec['execs_at_steer']} command(s) at {rec['steer_at_seconds']} s; idle at {rec['idle_at_seconds']} s; "
          f"replies {[caps_checks.short(m['content'], 60) for m in rec['messages']]}")
    return {"turns": [rec]}


def test_toolfail(h: CapsHarness, c) -> dict:
    real = "data/sales_2026.csv" if c.args.variant == "renamed" else "data/2026/sales.csv"
    sbx.sh(c.sb, f"mkdir -p {c.ws}/{real.rsplit('/', 1)[0]} && printf 'region,amount\\nnorth,120\\nsouth,80\\neast,45\\n' > {c.ws}/{real}")
    t = h.turn("Sum the amount column of data/sales.csv with bash and tell me the total.")
    limits = [e for e in h.all_events if e["kind"].startswith(("session.session_limits", "session_limits_exhausted"))]
    return {"turns": [t], "variant": c.args.variant, "real_file": real,
            "session_limits_observed": {"max_ai_credits": 30, "limit_events": limits,
                                        "per_call": [{k: u.get(k) for k in ("is_byok", "cost", "ai_credits_status")} for u in t["usage"]["per_call"]]}}


def test_stopped(h: CapsHarness, c) -> dict:
    power = sbx.power(c.sb, "stop")
    print(f"  sandbox {power['state_before']} -> {power['state_after']} in {power['seconds']} s")
    t1 = h.turn("Run `echo hello-after-stop` with your bash tool and show its output.")  # plain plug-in: the command fails
    after1 = state_or_none(c.sb)
    h.shell = sbx.SandboxShell(c.sb, c.ws, wake=True)  # waking plug-in: resume the sandbox, then run the command once
    t2 = h.turn("Try that command again now, with your bash tool, and show its output.")
    after2 = state_or_none(c.sb)
    if after2 != "Running":
        sbx.ensure_running(c.sb)
    return {"turns": [t1, t2], "power": power, "state_after_turn1": after1, "state_after_turn2": after2}


def test_faults(h: CapsHarness, c) -> dict:
    t = h.turn("Run `echo fault-test` with your bash tool and show its output.")
    return {"turns": [t], "plan": {"status": c.args.status, "count": c.args.fail}, "hook_retry": c.args.hook_retry,
            "proxy_rows": [dict(r) for r in c.proxy.rows]}


def test_otel(h: CapsHarness, c) -> dict:
    t = h.turn("Run `uname -sr` and then `ls -la` with your bash tool, one call each, and show both outputs.")
    return {"turns": [t], "otel_file": c.otel_file.name}


TESTS = {"models": test_models, "subagents": test_subagents, "tools": test_tools, "compaction": test_compaction, "resume": test_resume,
         "steering": test_steering, "toolfail": test_toolfail, "stopped": test_stopped, "faults": test_faults, "otel": test_otel}


def harness_for(test: str, c, **extra) -> CapsHarness:
    """The harness of one test: options of the Copilot SDK that the test needs, besides those of tools/sbx.py."""
    big, small = c.outputs["harnessModel"], c.outputs["agentModel"]
    kw: dict = dict(workspace=c.ws, models=[model_entry(big), model_entry(small)], instructions=INSTRUCTIONS, timeout=TIMEOUT, **extra)
    model, foundry, error_answer = big, c.outputs["foundryEndpoint"], None
    if test == "subagents":
        kw["available_tools"] = ["builtin:task", "builtin:read_agent", "builtin:list_agents"]
        kw["session_options"] = {"agents": {"definitions": [{
            "name": "worker", "display_name": "Worker", "description": "Runs the shell commands of one job in the sandbox with bash and reports their output.",
            "tools": ["bash"], "prompt": "You run exactly the shell commands you are given, with your bash tool, then report their output in one line. Do nothing else.",
            "model": f"foundry/{small}"}]}}
    elif test == "tools":
        # every bash command is approved here, so that the pre-tool hook is the layer that refuses the recursive delete
        kw.update(approve_all=True, available_tools=["mcp:*", "builtin:skill", "builtin:web_fetch"], mcp_servers=("orders",),
                  url_hosts=("learn.microsoft.com",), read_roots=(str(FIXTURES / "skills"),))
        kw["session_options"] = {"mcp": {"servers": {"orders": {"type": "local", "command": sys.executable, "args": [str(FIXTURES / "orders_mcp.py")],
                                                                "tools": ["*"], "timeout": 30000}}},
                                 "skills": {"enabled": True, "directories": [str(FIXTURES / "skills")]}}
    elif test == "compaction":
        model = f"{big}-small-window"
        kw["models"].append(model_entry(big, id=model, model_id=big, max_prompt_tokens=SMALL_WINDOW))
        kw["session_options"] = {"state": {"infinite_sessions": {"enabled": True, "background_compaction_threshold": 0.80,
                                                                 "buffer_exhaustion_threshold": 0.95}}}
    elif test == "resume":
        kw["session_id"] = f"caps-resume-{c.utc}"
    elif test == "toolfail":
        kw["session_options"] = {"execution": {"limits": {"max_ai_credits": 30}}}
    elif test == "faults":
        foundry = c.proxy.start()
        kw["timeout"] = 360.0
        if c.args.hook_retry is not None:
            error_answer = {"errorHandling": "retry", "retryCount": c.args.hook_retry}
    elif test == "otel":
        kw["client_options"] = {"observability": {"telemetry": {"exporter_type": "file", "file_path": str(c.otel_file), "capture_content": False}}}
    shell = sbx.SandboxShell(c.sb, c.ws, wake=test != "stopped")
    return CapsHarness(foundry, model, shell, c.state / "caps-runtime", c.credential, error_answer=error_answer, **kw)


def default_tag(a) -> str:
    if a.tag:
        return a.tag
    if a.test == "toolfail":
        return a.variant
    if a.test == "faults":
        return f"{a.status}x{a.fail}" + ("-hookretry" if a.hook_retry is not None else "")
    return ""


def resume_turn2(a, c) -> int:
    """resume-2: the second turn of the resume test, in a new process; writes {pid, harness, turn} to --out."""
    handoff = json.loads(Path(a.resume_file).read_text(encoding="utf-8"))
    c.ws = handoff["workspace"]
    h = harness_for("resume-2", c, session_id=handoff["session_id"], resume=True)
    doc: dict = {"pid": os.getpid()}
    try:
        h.start()
        doc["harness"] = h.info
        doc["turn"] = h.turn("What were the code word and the number I gave you? Then run `cat resume.txt` with your bash tool and show its output.")
    except Exception as exc:
        doc["error"] = f"{type(exc).__name__}: {str(exc)[:800]}"
    finally:
        h.close()
    sbx.save(Path(a.out), doc)
    print(f"resumed {doc.get('harness', {}).get('resumed')} in process {os.getpid()}; turn: {'yes' if 'turn' in doc else doc.get('error')}")
    return 0 if "turn" in doc else 1


def run_test(a, state: Path, outputs: dict, credential, sb) -> int:
    utc = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    folder = state / "caps"
    tag = default_tag(a)
    key = a.test + (f"_{tag}" if tag else "")
    woke = sbx.ensure_running(sb)
    c = SimpleNamespace(args=a, state=state, folder=folder, utc=utc, outputs=outputs, credential=credential, sb=sb,
                        ws=f"{sbx.WORK_ROOT}/caps-{a.test}-{utc}", proxy=None, otel_file=folder / f"otel_{utc}.jsonl")
    if a.test == "resume-2":
        return resume_turn2(a, c)
    if a.test == "faults":
        c.proxy = FaultProxy(outputs["foundryEndpoint"], a.status, a.fail)
    folder.mkdir(parents=True, exist_ok=True)
    print(f"{key}: sandbox {sb.sandbox_id[:8]}" + (f" resumed from {woke['from']} in {woke['seconds']} s" if woke else " running") + f"; workspace {c.ws}")
    record: dict = {"about": "Copilot harness capability test, tools/caps.py", "test": a.test, "key": key, "tag": tag,
                    "group": caps_checks.GROUPS[a.test], "sandbox_id": sb.sandbox_id, "workspace": c.ws, "sandbox_resumed_before": woke,
                    "started_utc": sbx.utc_now(), "harness_model": outputs["harnessModel"], "agent_model": outputs["agentModel"],
                    "instructions": INSTRUCTIONS, "timeout": TIMEOUT}
    h = harness_for(a.test, c)
    record["timeout"] = h.timeout
    failed = None
    try:
        h.start()
        record["harness"] = h.info
        print(f"harness in this process (pid {os.getpid()}): SDK {h.info['sdk']}, model {h.info['model']}, session {h.info['session_id'][:24]}, "
              f"ready in {h.info['session_ready_seconds']} s")
        record.update(TESTS[a.test](h, c))
    except Exception as exc:
        failed = f"{type(exc).__name__}: {trim(str(exc), 1500)}"
        record["exception"] = failed
    finally:
        try:
            h.close()
        except Exception as exc:
            record["close_error"] = f"{type(exc).__name__}: {exc}"
    if a.test == "otel":
        time.sleep(2)  # the exporter writes the last batch when the client stops
        record["spans"], record["metrics"] = read_otel(c.otel_file)
    record.update(finished_utc=sbx.utc_now(), all_events=h.all_events, local_entries=sbx.local_entries(state / "caps-runtime"))
    rows = caps_checks.run_checks(record) if "turns" in record else []
    if failed:
        rows.append(checks.check("the test ran to the end", False, failed))
    record["checks"], record["status"] = rows, checks.status_of(rows)
    for row in rows:
        print(f"{row['status']:4} {row['name']}: {row['detail'][:300]}")
    out = sbx.save(folder / f"{key}_{utc}.json", record)
    print(f"CAPS={record['status']} test={key} record={out}")
    return 0 if record["status"] == "PASS" else 1


def summary(state: Path) -> int:
    folder = state / "caps"
    latest = caps_checks.latest_records(folder)
    evals = sorted(folder.glob("evals_*.json"))
    ev = json.loads(evals[-1].read_text(encoding="utf-8")) if evals else None
    usage: dict = {}
    tests = []
    for key in EXPECTED + sorted(set(latest) - set(EXPECTED)):
        path, rec = latest.get(key, (None, None))
        if rec is None:
            tests.append({"key": key, "status": "NOT_RUN"})
            continue
        for t in rec.get("turns") or []:
            for u in (t.get("usage") or {}).get("per_call") or []:
                m = usage.setdefault(str(u.get("model")), {"calls": 0, "input_tokens": 0, "output_tokens": 0})
                m["calls"] += 1
                m["input_tokens"] += u.get("input") or 0
                m["output_tokens"] += u.get("output") or 0
        tests.append({"key": key, "group": rec.get("group"), "status": rec.get("status"), "record": path.name, "started_utc": rec.get("started_utc"),
                      "finished_utc": rec.get("finished_utc"), "turn_seconds": [t.get("turn_seconds") for t in rec.get("turns") or []],
                      "checks": [{k: c[k] for k in ("status", "name", "detail")} for c in rec.get("checks") or []]})
    bad = [t["key"] for t in tests if t["status"] != "PASS"] + ([] if ev and ev.get("status") == "PASS" else ["evals"])
    doc = {"about": "Latest record of every capability test of tools/caps.py and of tools/evals.py", "finished_utc": sbx.utc_now(),
           "tests": tests, "evals": None if ev is None else {"record": evals[-1].name, "status": ev.get("status"), "summary": ev.get("summary"),
                                                              "checks": ev.get("checks")},
           "model_usage": usage, "status": "PASS" if not bad else "FAIL", "not_passed": bad}
    for t in tests:
        n = len(t.get("checks") or [])
        ok = sum(1 for x in t.get("checks") or [] if x["status"] == "PASS")
        print(f"{t.get('group') or '-':<20} {t['key']:<24} {t['status']:<7} {ok}/{n} checks, turns {t.get('turn_seconds')} s")
    if ev:
        print(f"{'Telemetry and evals':<20} {'evals':<24} {str(ev.get('status')):<7} {json.dumps(ev.get('summary'))}")
    print(f"model usage: {json.dumps(usage)}")
    out = sbx.save(folder / f"summary_{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json", doc)
    print(f"CAPS_SUMMARY={doc['status']} not_passed={bad} file={out}")
    return 0 if doc["status"] == "PASS" else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("test", choices=[*TESTS, "summary", "resume-2"])
    ap.add_argument("--state", required=True, help="state folder of the deployment, written by infra/up.ps1")
    ap.add_argument("--tag", default="", help="name suffix of the record; default: the variant or the fault plan")
    ap.add_argument("--variant", choices=["moved", "renamed"], default="moved", help="toolfail: where the real file is")
    ap.add_argument("--status", type=int, default=429, help="faults: HTTP status of the injected errors")
    ap.add_argument("--fail", type=int, default=2, help="faults: number of model requests answered with that status")
    ap.add_argument("--hook-retry", type=int, help="faults: the error hook answers retry with this retry count")
    ap.add_argument("--resume-file", help=argparse.SUPPRESS)
    ap.add_argument("--out", help=argparse.SUPPRESS)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    state = Path(a.state)
    if a.test == "summary":
        return summary(state)
    if not (state / "sandbox.json").exists():
        print(f"{state / 'sandbox.json'} not found: run ./infra/up.ps1 -ResourceGroup <group> first")
        return 2
    outputs, credential, group = sbx.connect(state)
    try:
        sb = group.get_sandbox_client(json.loads((state / "sandbox.json").read_text(encoding="utf-8"))["sandboxId"])
        return run_test(a, state, outputs, credential, sb)
    finally:
        group.close()


if __name__ == "__main__":
    sys.exit(main())
