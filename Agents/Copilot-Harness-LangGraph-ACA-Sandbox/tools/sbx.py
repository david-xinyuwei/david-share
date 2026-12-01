"""Controller on your machine for the sandbox that hosts the harness.

Everything goes through the sandbox data plane with your Microsoft Entra sign-in (az login): files are uploaded,
commands are run and the egress policy is set over that API. No port of the sandbox is opened.

infra/up.ps1 and infra/verify.ps1 call this script. tools/sbx.ps1 runs it for you with the Python environment and the
state folder of your deployment:

    ./tools/sbx.ps1 -ResourceGroup <group> ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
    ./tools/sbx.ps1 -ResourceGroup <group> status

Commands
    create    create the sandbox, or keep the one in the state folder, and wait until it runs
    push      upload app/ (SHA-256 compared inside the sandbox); a changed file ends the running conversation
    install   Python environment, packages and the Copilot runtime; skipped when these requirements are installed
    lock      egress policy: default Deny; only the model endpoint and the hosts in allowHosts are allowed
    hello     one model call from inside the sandbox with the managed identity
    verify    the checks of infra/verify.ps1; --full adds the blocked request (both layers) and the conversation across a stop
    ask       one question in the long-running conversation; --new starts a new conversation
    status    sandbox state, conversation service, egress policy
    egress    hosts in the egress decision log, allowed and denied
    stop      suspend the sandbox (the platform keeps a memory snapshot)
    resume    resume it
    delete    delete the sandbox
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
sys.path.insert(0, str(APP))
import checks  # noqa: E402  (standard library only; the same checks run inside the sandbox)

PY = "/root/venv/bin/python"  # the ubuntu disk image has python3 but no pip: install builds this environment
REMOTE_APP, REMOTE_OUT, REMOTE_STEPS = "/root/app", "/root/out", "/root/steps"
INSTALLED = "/root/venv/.requirements.sha256"
PORT = 8080
OTHER_URL = "https://example.com"  # a host that is on no allow-list
RATES_URL = "https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD"
BLOCKED_QUESTION = ("Run this exact shell command once and tell me the HTTP status code it prints, or the error if it fails: "
                    "curl -sS -o /dev/null -w %{http_code} --max-time 20 " + OTHER_URL)
PACKAGES = ["microsoft-copilot-sdk", "langgraph", "langchain-core", "langchain-openai", "azure-identity", "httpx", "pydantic"]
TURN1 = ("Our market development fund (MDF) for Northwind is EUR 1,200,000. Ask FX Desk for the latest ECB reference rates "
         "and convert the amount into USD and CNY. Reply with both amounts, the rate date and the source.")
TURN2 = "Without calling any tool: what USD amount did you give me in your previous answer, and which rate date did it use?"
AUTH_ERROR = re.compile(r"\b40[13]\b|PermissionDenied|AuthorizationFailed|Unauthorized|Forbidden|lacks the required", re.I)


# ----------------------------------------------------------------------------------------------- plain helpers
def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def model_host(outputs: dict) -> str:
    return urlparse(outputs["foundryEndpoint"]).hostname


def allow_list(outputs: dict) -> list[str]:
    """Hosts the locked sandbox may reach: the model endpoint first, then allowHosts, without repeats."""
    return list(dict.fromkeys([model_host(outputs), *(outputs.get("allowHosts") or [])]))


def policy_body(default: str, hosts: list[str]) -> dict:
    names = ["allow-model-endpoint"] + [f"allow-host-{i}" for i in range(1, len(hosts))]
    return {"defaultAction": default, "trafficInspection": "Full",
            "rules": [{"name": n, "match": {"host": h}, "action": {"type": "Allow"}} for n, h in zip(names, hosts)]}


def parse_codes(text: str) -> dict[str, str]:
    """'<url> <status>' lines -> {url: status}."""
    codes = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].startswith("http"):
            codes[parts[0]] = parts[-1]
    return codes


def last_json(text: str) -> dict:
    """The last line of a command's output that is a JSON object."""
    for line in reversed(text.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            return json.loads(line)
    raise ValueError(f"no JSON in the output: {text.strip()[-300:]!r}")


def continuity(last: dict | None, service: dict, started_now: bool, new: bool) -> tuple[str, str]:
    """Where the conversation in the sandbox stands compared with the last turn this machine recorded.

    last: {"pid", "process_started_utc", "turn"} of that turn, or None. service: /health before the new turn.
    Returns (kind, sentence). kind is "new", "continues", "older" (the sandbox came back in an earlier state) or
    "other" (a conversation this machine did not start).
    """
    if new:
        return "new", "a new conversation (--new)"
    if started_now:
        return "new", "a new conversation: no conversation process was running in the sandbox" + (
            f" (the one recorded on this machine had served {last['turn']} turn(s))" if last else "")
    if not last:
        return ("continues", "the conversation continues") if not service.get("turns_served") else (
            "other", f"a conversation that this machine has no record of: {service.get('turns_served')} turn(s) served by process {service.get('pid')}")
    same = service.get("pid") == last.get("pid") and service.get("process_started_utc") == last.get("process_started_utc")
    served = service.get("turns_served") or 0
    if same and served == last.get("turn"):
        return "continues", "the conversation continues"
    if same and served < (last.get("turn") or 0):
        return "older", (f"OLDER STATE: the conversation is back at turn {served}, but this machine recorded its turn {last.get('turn')}. "
                         "The sandbox resumed in an earlier state; the turns in between are gone")
    if same:
        return "other", f"the conversation continues; {served - last.get('turn')} turn(s) were sent from elsewhere since the last one recorded here"
    if str(service.get("process_started_utc")) < str(last.get("process_started_utc")):
        return "older", (f"OLDER STATE: process {service.get('pid')} (started {service.get('process_started_utc')}) answers, but the last turn recorded "
                         f"here came from process {last.get('pid')} (started {last.get('process_started_utc')}). The sandbox resumed in an "
                         "earlier state; that conversation is gone")
    return "other", (f"another conversation: process {service.get('pid')} (started {service.get('process_started_utc')}) answers; the last turn "
                     f"recorded here came from process {last.get('pid')}")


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
def retry(fn, *args, attempts: int = 4, **kwargs):
    """Call the data plane again after a transient network error. Every command sent this way can run twice safely."""
    for i in range(attempts):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            if i == attempts - 1 or type(exc).__name__ not in ("ServiceRequestError", "ServiceResponseError", "ConnectionError"):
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


def run_step(sb, logs: Path, name: str, command: str, max_seconds: float = 900.0, every: float = 4.0, show: bool = True):
    """Run a command in the background inside the sandbox; return (exit code, output, seconds).

    A long command does not keep one data-plane call open: it is started once (a marker file makes a repeated start
    a no-op) and its exit code is polled.
    """
    tag = f"{name}_{datetime.now(timezone.utc).strftime('%H%M%S')}"
    base = f"{REMOTE_STEPS}/{tag}"
    script = f"#!/bin/bash\ncd /root\n( {command} ) > {base}.log 2>&1\necho $? > {base}.exit\n"
    retry(sb.write_file, f"{base}.sh", script.encode("utf-8"))
    t0 = time.perf_counter()
    sh(sb, f"[ -e {base}.started ] || (touch {base}.started; (setsid nohup bash {base}.sh > /dev/null 2>&1 < /dev/null &)); echo started")
    code, last = None, ""
    while True:
        try:
            out, _, _ = sh(sb, f"cat {base}.exit 2>/dev/null | sed 's/^/EXIT=/'; tail -n 1 {base}.log 2>/dev/null")
        except Exception as exc:  # a failed poll is repeated until max_seconds
            out = f"poll: {type(exc).__name__}"
        lines = out.strip().splitlines()
        if lines and lines[0].startswith("EXIT="):
            code = int(lines[0][5:] or 1)
            break
        tail = (lines[-1] if lines else "")[:150]
        if show and tail and tail != last:
            print(f"   [{time.perf_counter() - t0:4.0f} s] {tail}", flush=True)
            last = tail
        if time.perf_counter() - t0 > max_seconds:
            break
        time.sleep(every)
    seconds = time.perf_counter() - t0
    text = retry(sb.read_file, f"{base}.log").decode("utf-8", errors="replace")
    logs.mkdir(parents=True, exist_ok=True)
    (logs / f"{tag}.log").write_text(text, encoding="utf-8", newline="\n")
    return code, text, seconds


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


# ----------------------------------------------------------------------------------------------- conversation service
def health(sb) -> dict | None:
    out, _, _ = sh(sb, f"curl -s -m 3 http://127.0.0.1:{PORT}/health")
    try:
        doc = json.loads(out)
    except ValueError:
        return None
    return doc if isinstance(doc, dict) and doc.get("status") == "ok" else None


def stop_service(sb) -> bool:
    """End the conversation process when there is one. True when a process was ended."""
    was = health(sb)
    # [s] keeps the pattern from matching the shell that runs this very command
    sh(sb, "pkill -f '[s]erve.py --foundry'; for i in $(seq 1 20); do pgrep -f '[s]erve.py --foundry' > /dev/null || break; sleep 0.5; done; true")
    return was is not None


def ensure_service(sb, outputs: dict) -> tuple[dict, bool]:
    """(health of the conversation service, True when this call started it)."""
    doc = health(sb)
    if doc:
        return doc, False
    command = (f"cd {REMOTE_APP} && exec {PY} serve.py --foundry {outputs['foundryEndpoint']} --harness-model {outputs['harnessModel']} "
               f"--agent-model {outputs['agentModel']} --port {PORT}")
    sh(sb, f"mkdir -p {REMOTE_OUT}; (setsid nohup bash -c {shlex.quote(command)} > {REMOTE_OUT}/serve.log 2>&1 < /dev/null &); echo started")
    deadline = time.perf_counter() + 150
    while time.perf_counter() < deadline:
        time.sleep(2)
        doc = health(sb)
        if doc:
            return doc, True
    tail, _, _ = sh(sb, f"tail -n 5 {REMOTE_OUT}/serve.log")
    raise RuntimeError(f"the conversation service did not start within 150 s: {tail.strip()[-400:]}")


def ask(sb, outputs: dict, state: Path, question: str, new: bool = False) -> dict:
    """One turn of the long-running conversation; the record of the turn, also saved in <state>/turns."""
    if state_of(sb) != "Running":
        retry(sb.ensure_running)
        wait_state(sb, "Running")
    if new:
        stop_service(sb)
    service, started = ensure_service(sb, outputs)
    known = state / "conversation.json"  # the last turn this machine recorded for this sandbox
    last = json.loads(known.read_text(encoding="utf-8")) if known.exists() else None
    if last and last.get("sandboxId") != sb.sandbox_id:
        last = None
    kind, sentence = continuity(last, service, started, new)
    tag = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    retry(sb.write_file, f"{REMOTE_OUT}/ask_{tag}.json", json.dumps({"question": question}, ensure_ascii=False).encode("utf-8"))
    sent = utc_now()
    code, text, _ = run_step(sb, state / "logs", "ask", f"curl -sS -m 600 -X POST http://127.0.0.1:{PORT}/turn -H 'Content-Type: application/json' "
                             f"--data-binary @{REMOTE_OUT}/ask_{tag}.json", max_seconds=660, every=2.0, show=False)
    if code != 0:
        raise RuntimeError(f"the turn did not return (exit {code}): {text.strip()[-300:]}")
    doc = last_json(text)
    if "error" in doc and "answer" not in doc:
        raise RuntimeError(f"the conversation service answered with an error: {doc['error']}")
    doc.update(controller_sent_utc=sent, controller_received_utc=utc_now())  # this machine's clock, not the sandbox's
    doc["service_started_by_this_call"] = started
    doc["continuity"] = {"kind": kind, "detail": sentence}
    save(state / "turns" / f"turn_{tag}.json", doc)
    save(known, {"sandboxId": sb.sandbox_id, "pid": doc.get("pid"), "process_started_utc": doc.get("process_started_utc"),
                 "turn": doc.get("turn"), "answeredUtc": doc["controller_received_utc"]})
    return doc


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
          f"auto-suspend after {outputs['autoSuspendSeconds']} s idle)")
    return 0 if now == "Running" else 1


def cmd_push(a, outputs, sb, state) -> int:
    files = sorted(APP.glob("*.py")) + [APP / "requirements.txt"]
    out, _, _ = sh(sb, f"cd {REMOTE_APP} 2>/dev/null && sha256sum *.py requirements.txt 2>/dev/null")
    remote = {parts[1]: parts[0] for parts in (line.split() for line in out.splitlines()) if len(parts) == 2}
    changed, ok = [], True
    for local in files:
        data = local.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if remote.get(local.name) == digest:
            continue
        retry(sb.write_file, f"{REMOTE_APP}/{local.name}", data)
        check, _, _ = sh(sb, f"sha256sum {REMOTE_APP}/{local.name} | cut -d' ' -f1")
        same = check.strip() == digest
        ok = ok and same
        changed.append(local.name)
        print(f"   {local.name}: {len(data)} bytes uploaded, SHA-256 equal inside the sandbox: {same}")
    print(f"   app/: {len(files)} files, {len(changed)} uploaded, {len(files) - len(changed)} unchanged")
    if changed and stop_service(sb):
        print("   the code changed: the running conversation was ended; the next ask starts a new one")
    return 0 if ok else 1


def cmd_install(a, outputs, sb, state) -> int:
    digest = hashlib.sha256((APP / "requirements.txt").read_bytes()).hexdigest()
    have, _, _ = sh(sb, f"cat {INSTALLED} 2>/dev/null")
    if have.strip() == digest and not a.force:
        print("   packages and the Copilot runtime are installed for these requirements: kept")
        return 0
    found = plain(retry(sb.get_egress_policy))
    found_default = (found.get("http") or found).get("defaultAction")
    if found_default != "Allow":
        set_egress(sb, "Allow", [])
        print("   egress opened for the installation; the policy found before is set again afterwards")
    steps = [
        ("pip", f"curl -sS https://bootstrap.pypa.io/get-pip.py -o /root/get-pip.py && python3 -m venv --without-pip /root/venv && "
                f"{PY} /root/get-pip.py --quiet && {PY} -m pip --version"),
        ("packages", f"{PY} -m pip install --no-input --quiet -r {REMOTE_APP}/requirements.txt && {PY} -c \"import importlib.metadata as m; "
                     f"print(' '.join(n + '==' + m.version(n) for n in {PACKAGES}))\""),
        ("runtime", f"cd {REMOTE_APP} && {PY} run_once.py ping"),
    ]
    code = 0
    try:
        for name, command in steps:
            code, text, seconds = run_step(sb, state / "logs", name, command, show=False)
            tail = (text.strip().splitlines() or [""])[-1].strip()[:400]
            print(f"   {name}: exit {code} in {seconds:.0f} s: {tail}")
            if code != 0:
                break
        if code == 0:
            sh(sb, f"echo {digest} > {INSTALLED}")
    finally:
        if found_default != "Allow":
            set_egress(sb, found_default, checks.allowed_hosts(found))
            print(f"   egress policy set again: default {found_default}")
    return 0 if code == 0 else 1


def cmd_lock(a, outputs, sb, state) -> int:
    hosts = allow_list(outputs)
    back = set_egress(sb, "Deny", hosts)
    http = back.get("http") or back
    ok = http.get("defaultAction") == "Deny" and sorted(checks.allowed_hosts(back)) == sorted(hosts) and http.get("enforcementMode") == "Enforced"
    save(state / "egress-policy.json", back)
    print(f"   default {http.get('defaultAction')}, allowed {checks.allowed_hosts(back)}, traffic inspection {http.get('trafficInspection')}, "
          f"enforcement {http.get('enforcementMode')}")
    return 0 if ok else 1


def harness_command(outputs: dict, mode: str, extra: str = "") -> str:
    return (f"cd {REMOTE_APP} && {PY} run_once.py {mode} --foundry {outputs['foundryEndpoint']} --harness-model {outputs['harnessModel']} "
            f"--agent-model {outputs['agentModel']} --out {REMOTE_OUT} {extra}").strip()


def run_harness(sb, outputs: dict, state: Path, mode: str, extra: str = "") -> tuple[int | None, str, dict | None]:
    """run_once.py inside the sandbox: (exit code, output, the record it wrote)."""
    code, text, _ = run_step(sb, state / "logs", mode, harness_command(outputs, mode, extra), every=2.0, show=False)
    found = re.search(r"record=(\S+)", text)
    record = None
    if found:
        record = json.loads(retry(sb.read_file, found.group(1)).decode("utf-8"))
        save(state / "records" / Path(found.group(1)).name, record)
    return code, text, record


def cmd_hello(a, outputs, sb, state) -> int:
    for attempt in range(1, 11):
        code, text, record = run_harness(sb, outputs, state, "hello")
        lines = text.strip().splitlines()
        if code == 0 and record:
            usage = record["usage"]
            print(f"   answer {record['answer']!r} in {record['turn_seconds']} s: {usage['model_calls']} model call(s) to {record['harness_model']}, "
                  f"{usage['input_tokens']} input tokens; token from the managed identity in {record['token_seconds']} s")
            return 0
        # only the errors of the turn decide whether to wait: token counts in the output must not look like a status code
        errors = " ".join((record or {}).get("errors") or []) or "\n".join(line for line in lines if line.startswith("ERROR"))
        if not AUTH_ERROR.search(errors):
            print("   " + "\n   ".join(line[:300] for line in lines[-6:]))
            return 1
        # the role of the sandbox group's identity can take a few minutes to reach the Foundry data plane
        print(f"   waiting for the role of the sandbox group's identity to reach the model endpoint ({attempt}/10)", flush=True)
        time.sleep(30)
    print("   the model endpoint still refuses the managed identity after 5 minutes")
    return 1


def cmd_verify(a, outputs, sb, state) -> int:
    rows, records = [], {}

    def add(new: list[dict]) -> None:
        for c in new:
            print(f"{c['status']:4} {c['name']}: {c['detail'][:260]}", flush=True)
        rows.extend(new)

    try:
        before = state_of(sb)
        if before != "Running":
            retry(sb.ensure_running)
        now, _ = wait_state(sb, "Running")
        add([checks.check("sandbox is running", now == "Running", f"state {now}" + (f" (was {before})" if before != now else ""))])
        ports = list(retry(sb.get).get("ports") or [])
        add([checks.check("no port of the sandbox is open", not ports, f"{len(ports)} open port(s)")])

        policy = plain(retry(sb.get_egress_policy))
        model_url = f"{outputs['foundryEndpoint']}/openai/v1/models"
        urls = [OTHER_URL, RATES_URL, model_url]
        probe = "for u in " + " ".join(shlex.quote(u) for u in urls) + "; do printf '%s ' \"$u\"; curl -sS -o /dev/null -w '%{http_code}\\n' --max-time 20 \"$u\" 2>&1 | tail -n 1; done"
        out, _, _ = sh(sb, probe)
        records["egress_policy"], records["status_codes"] = policy, parse_codes(out)
        add(checks.check_egress(policy, allow_list(outputs), records["status_codes"], OTHER_URL, RATES_URL, model_url))

        print("one harness turn inside the sandbox (default question)", flush=True)
        code, text, record = run_harness(sb, outputs, state, "run")
        records["run"] = record
        if record:
            add(record["checks"])
        else:
            add([checks.check("harness turn returned a record", False, f"exit {code}: {text.strip()[-300:]}")])

        if a.full:
            print("blocked request, first layer: the harness's own permission rules", flush=True)
            code, text, record = run_harness(sb, outputs, state, "ask", f"--question {shlex.quote(BLOCKED_QUESTION)}")
            records["refused_by_harness"] = record
            add(checks.check_refused_by_harness(record or {}))

            print("blocked request, second layer: the harness approves everything, the sandbox still refuses", flush=True)
            host = urlparse(OTHER_URL).hostname
            before = {row_key(r) for r in denied_rows(sb)}  # the status-code check above already left a denied row for this host
            code, text, record = run_harness(sb, outputs, state, "ask", f"--approve-all --question {shlex.quote(BLOCKED_QUESTION)}")
            new, deadline = [], time.perf_counter() + 30
            while True:
                new = [r.get("host") for r in denied_rows(sb) if row_key(r) not in before]
                if host in new or time.perf_counter() > deadline:
                    break
                time.sleep(3)
            records["blocked"] = {"record": record, "new_denied_hosts": new}
            add(checks.check_blocked_request(record or {}, host, new))

            print("conversation: turn 1, stop the sandbox, resume it, turn 2", flush=True)
            turn1 = ask(sb, outputs, state, TURN1, new=True)
            stop = power(sb, "stop")
            resume = power(sb, "resume")
            turn2 = ask(sb, outputs, state, TURN2)
            records["conversation"] = {"turn1": turn1, "stop": stop, "resume": resume, "turn2": turn2}
            add(checks.check_conversation(turn1, turn2, stop, resume))
    except Exception as exc:
        add([checks.check("verify ran to the end", False, f"{type(exc).__name__}: {str(exc)[:400]}")])
    status = checks.status_of(rows)
    out_file = Path(a.out) if a.out else state / f"verify-checks-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    save(out_file, {"status": status, "full": bool(a.full), "finishedUtc": utc_now(), "checks": rows, "records": records})
    print(f"VERIFY={status} checks={len(rows)} file={out_file}")
    return 0 if status == "PASS" else 1


def cmd_ask(a, outputs, sb, state) -> int:
    if not a.text:
        print("ask needs a question, for example: ask \"Convert EUR 5,000 into JPY at the latest ECB reference rate.\"")
        return 2
    doc = ask(sb, outputs, state, " ".join(a.text), new=a.new)
    usage = doc.get("usage") or {}
    tools = ", ".join(f"{t.get('name')} {t.get('seconds')} s" for t in doc.get("tool_calls") or []) or "none"
    print(f"turn {doc.get('turn')} of the conversation in process {doc.get('pid')} (started {doc.get('process_started_utc')}): "
          f"{doc['continuity']['detail']}")
    print(doc.get("answer") or "")
    for err in doc.get("errors") or []:
        print(f"error: {err}")
    print(f"{doc.get('turn_seconds')} s, {usage.get('model_calls')} model call(s), {usage.get('input_tokens')} input and "
          f"{usage.get('output_tokens')} output tokens; tools: {tools}")
    return 1 if doc.get("errors") else 0


def cmd_status(a, outputs, sb, state) -> int:
    doc = retry(sb.get)
    now = getattr(doc.state, "value", doc.state)
    print(f"sandbox {sb.sandbox_id}: {now}; lifecycle {json.dumps(plain(doc.get('lifecycle') or {}), default=str)}")
    ports = list(doc.get("ports") or [])
    print(f"open ports: {json.dumps(plain(ports), default=str) if ports else 'none'}")
    policy = plain(retry(sb.get_egress_policy))
    http = policy.get("http") or policy
    print(f"egress: default {http.get('defaultAction')}, allowed {checks.allowed_hosts(policy)}, enforcement {http.get('enforcementMode')}")
    if now == "Running":
        service = health(sb)
        print(f"conversation service: {json.dumps(service) if service else 'not running; the next ask starts it'}")
    else:
        print("conversation service: not checked while the sandbox is not running (a check would resume it)")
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


COMMANDS = {"create": cmd_create, "push": cmd_push, "install": cmd_install, "lock": cmd_lock, "hello": cmd_hello, "verify": cmd_verify,
            "ask": cmd_ask, "status": cmd_status, "egress": cmd_egress, "stop": cmd_power, "resume": cmd_power, "delete": cmd_power}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=list(COMMANDS))
    ap.add_argument("text", nargs="*", help="the question of ask")
    ap.add_argument("--state", required=True, help="state folder of the deployment, written by infra/up.ps1")
    ap.add_argument("--new", action="store_true", help="ask: start a new conversation")
    ap.add_argument("--full", action="store_true", help="verify: add the blocked request and the conversation across a stop")
    ap.add_argument("--force", action="store_true", help="install: install again")
    ap.add_argument("--out", help="verify: file for the checks")
    a = ap.parse_intermixed_args()  # the question may come before or after the options
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)  # each line shows at once, also when a script pipes the output
    state = Path(a.state)
    outputs_file = state / "outputs.json"
    if not outputs_file.exists():
        print(f"{outputs_file} not found: run ./infra/up.ps1 -ResourceGroup <group> first")
        return 2
    outputs = json.loads(outputs_file.read_text(encoding="utf-8-sig"))

    from azure.containerapps.sandbox import SandboxGroupClient, endpoint_for_region
    from azure.identity import AzureCliCredential

    credential = AzureCliCredential(tenant_id=outputs.get("tenantId") or "", process_timeout=90)
    group = SandboxGroupClient(endpoint_for_region(outputs["location"]), credential, subscription_id=outputs["subscriptionId"],
                               resource_group=outputs["resourceGroup"], sandbox_group=outputs["sandboxGroup"])
    try:
        if a.cmd == "create":
            return cmd_create(a, outputs, group, state)
        known = state / "sandbox.json"
        if not known.exists():
            print(f"{known} not found: no sandbox was created for this deployment; run ./infra/up.ps1 again")
            return 2
        sb = group.get_sandbox_client(json.loads(known.read_text(encoding="utf-8"))["sandboxId"])
        return COMMANDS[a.cmd](a, outputs, sb, state)
    except Exception as exc:  # one line instead of a page of traceback
        print(f"ERROR {a.cmd}: {type(exc).__name__}: {str(exc)[:500]}")
        return 2
    finally:
        group.close()


if __name__ == "__main__":
    sys.exit(main())
