"""Time the same actions on a hosted agent session and on an ACA sandbox: same client, same container image, 1 vCPU and 2 GiB, same region.

Runs inside the client sandbox (started by run_in_region.py). One JSON line per action. The two sides take turns, and the side that goes first
alternates. Every instance made here is deleted here.
"""
import argparse
import json
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from common import ACA_PORT, aca, hosted, http_call, js, ok, settings, token

BIN = {"Content-Type": "application/octet-stream"}
lock = threading.Lock()


def options():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="perf.jsonl")
    p.add_argument("--rounds", type=int, default=20, help="start, stop, wake and delete, per side")
    p.add_argument("--ops", type=int, default=50, help="commands and requests on one running instance, per side")
    p.add_argument("--files", type=int, default=6, help="uploads and downloads per size and side")
    p.add_argument("--burst", type=int, nargs="*", default=[10, 50], help="how many new instances at once")
    p.add_argument("--bursts", type=int, default=3, help="rounds per burst size and side")
    p.add_argument("--no-retry", action="store_true", help="in the burst test, count HTTP 429 as a failure instead of trying again after 1 s")
    return p.parse_args()


def timed(op, side, i, fn):
    t = time.perf_counter()
    try:
        value, error = fn(), None
    except Exception as e:  # noqa: BLE001 - a failure is a data point
        value, error = None, f"{type(e).__name__}: {e}"[:900]
    row = {"op": op, "side": side, "i": i, "ms": round((time.perf_counter() - t) * 1000, 1), "ok": error is None, "at": time.strftime("%H:%M:%S")}
    row.update({"error": error} if error else value if isinstance(value, dict) else {})
    with lock:
        with open(args.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        print(json.dumps(row)[:900 if error else 230], flush=True)
    return value


def both(i, first, second):
    for f in ((first, second) if i % 2 == 0 else (second, first)):
        f()


# ---- one request to the application on each side
def ask_hosted(agent, sid):
    """A request with a session ID that does not exist yet also creates the session."""
    _, body, h = ok(hosted("POST", f"{agent}/endpoint/protocols/invocations?agent_session_id={sid}", {"note": "perf"}, headers={"x-ms-debug-latency-enabled": "true"}))
    a, key = json.loads(body), "x-ms-debug-latency-"
    return {"memory": a["steps_in_memory"], "file": a["steps_on_disk"], "service": {k.replace(key, ""): int(v) for k, v in h.items() if k.startswith(key) and v.isdigit()}}


def ask_aca(url, entra=False):
    """The port answers a little later than the create call returns, so try again every 20 ms."""
    for tries in range(1, 601):
        h = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token(ACA_PORT)}"} if entra else {})}
        try:
            status, body, _ = http_call("POST", f"{url}/invocations", json.dumps({"note": "perf"}), h)
        except OSError as e:
            status, body = 0, str(e).encode()
        if status == 200:
            a = json.loads(body)
            return {"memory": a["steps_in_memory"], "file": a["steps_on_disk"], "tries": tries}
        time.sleep(0.02)
    raise RuntimeError(f"HTTP {status} {body[:200]}")


def port(entra=False):
    """Port 8088: open for this client's addresses only, or for one Entra ID identity. OnDemand lets a request wake the sandbox."""
    if entra:
        return {"port": 8088, "auth": {"anonymous": False, "entraId": {"enabled": True, "tenantIds": [cfg["tenant"]], "objectIds": [cfg["groupIdentity"]]}}}
    ips = cfg["clientAddresses"]
    return {"port": 8088, "auth": {"anonymous": True}, "activationMode": "OnDemand", "ipAccessControl": {"defaultAction": "Deny", "rules": [
        {"name": f"client{n}", "action": "Allow", "priority": 100 + n, "sourceCidrs": [f"{ip}/32" for ip in ips[n:n + 10]]} for n in range(0, len(ips), 10)]}}


def new_aca(snapshot=False, entra=False):
    if snapshot:
        b = js(aca("POST", "sandboxes", {"sourcesRef": {"snapshot": {"id": cfg["snapshot"]}}}))
        ports = js(aca("POST", f"sandboxes/{b['id']}/ports/add", port()))["ports"]
    else:
        b = js(aca("POST", "sandboxes", {"sourcesRef": {"diskImage": {"id": cfg["disk"]}}, "resources": {"cpu": "1000m", "memory": "2048Mi"}, "labels": {"name": f"{cfg['prefix']}-perf"},
                                         "lifecycle": {"autoSuspendPolicy": {"enabled": True, "interval": 900, "mode": "Memory"}}, "ports": [port(entra)]}))
        ports = b["ports"]
    return b["id"], next(x["url"] for x in ports if x["port"] == 8088)


def warm():
    """Open both connections and fetch both tokens before the clock starts."""
    hosted("GET", PLAIN)
    aca("GET", "snapshots")


def session():
    return f"{cfg['prefix']}-perf-{uuid.uuid4().hex[:12]}"


# ---- one life: start, stop, wake by a request, stop, start by API, delete
def life_hosted(i, agent, kind):
    sid = session()
    c = f"{agent}/endpoint/sessions/{sid}"
    warm()
    timed(f"new instance to first answer{kind}", "hosted", i, lambda: ask_hosted(agent, sid))
    if not kind:
        timed("stop", "hosted", i, lambda: ok(hosted("POST", f"{c}:stop")))
        timed("stopped, a request wakes it", "hosted", i, lambda: ask_hosted(agent, sid))
        ok(hosted("POST", f"{c}:stop"))
        timed("stopped, start by API then ask", "hosted", i, lambda: ok(hosted("POST", f"{c}/computes/default:start")) and ask_hosted(agent, sid))
    timed("delete", "hosted", i, lambda: ok(hosted("DELETE", c)))


def life_aca(i, kind):
    made = {}

    def start():
        made["id"], url = new_aca(bool(kind))
        made["url"] = url
        return ask_aca(url)
    warm()
    timed(f"new instance to first answer{kind}", "aca", i, start)
    b = f"sandboxes/{made['id']}"
    if not kind:
        timed("stop", "aca", i, lambda: ok(aca("POST", f"{b}/stop")))
        timed("stopped, a request wakes it", "aca", i, lambda: ask_aca(made["url"]))
        ok(aca("POST", f"{b}/stop"))
        timed("stopped, start by API then ask", "aca", i, lambda: ok(aca("POST", f"{b}/resume")) and ask_aca(made["url"]))
    timed("delete", "aca", i, lambda: ok(aca("DELETE", b)))


# ---- a running instance: commands, requests, reads, files
def running():
    sid = session()
    ask_hosted(PLAIN, sid)
    c = f"{PLAIN}/endpoint/sessions/{sid}"
    box, url = new_aca()
    ask_aca(url)
    guarded, guarded_url = new_aca(entra=True)
    ask_aca(guarded_url, True)
    b = f"sandboxes/{box}"
    for i in range(args.ops):
        both(i, lambda: timed("run a command (echo)", "hosted", i, lambda: ok(hosted("POST", f"{c}/computes/default:exec", {"command": "echo ok", "timeout_seconds": 30}))),
             lambda: timed("run a command (echo)", "aca", i, lambda: ok(aca("POST", f"{b}/executeShellCommand", {"command": "echo ok"}))))
        both(i, lambda: timed("request to the application, Entra token checked", "hosted", i, lambda: ask_hosted(PLAIN, sid)),
             lambda: timed("request to the application, Entra token checked", "aca", i, lambda: ask_aca(guarded_url, True)))
    for i in range(args.ops // 2):
        both(i, lambda: timed("read the state", "hosted", i, lambda: ok(hosted("GET", f"{c}/computes/default"))), lambda: timed("read the state", "aca", i, lambda: ok(aca("GET", b))))
        both(i, lambda: timed("list instances", "hosted", i, lambda: ok(hosted("GET", f"{PLAIN}/endpoint/sessions?limit=20"))), lambda: timed("list instances", "aca", i, lambda: ok(aca("GET", "sandboxes"))))
    for mb in (1, 10, 45):
        data = os.urandom(mb * 1_000_000)
        for i in range(args.files):
            both(i, lambda: timed(f"upload {mb} MB", "hosted", i, lambda: ok(hosted("PUT", f"{c}/files/content?path=f.bin", raw=data, headers=BIN))),
                 lambda: timed(f"upload {mb} MB", "aca", i, lambda: ok(aca("POST", f"{b}/files?path=%2Froot%2Ff.bin&createDirs=true", raw=data, headers=BIN))))
            both(i, lambda: timed(f"download {mb} MB", "hosted", i, lambda: {"bytes": len(ok(hosted("GET", f"{c}/files/content?path=f.bin"))[1])}),
                 lambda: timed(f"download {mb} MB", "aca", i, lambda: {"bytes": len(ok(aca("GET", f"{b}/files?path=%2Froot%2Ff.bin"))[1])}))
    hosted("DELETE", c)
    for x in (box, guarded):
        aca("DELETE", f"sandboxes/{x}")


# ---- several at once
def again(fn, refused, pause=1.0):
    """Repeat a call that the service refused with HTTP 429; every refusal is counted."""
    while True:
        try:
            return fn()
        except RuntimeError as e:
            if args.no_retry or "HTTP 429" not in str(e):
                raise
            refused.append(1)
            time.sleep(pause)


def burst(side, i, size):
    made, refused = [], []

    def one(_):
        t = time.perf_counter()
        if side == "hosted":
            sid = session()
            made.append(sid)
            again(lambda: ask_hosted(PLAIN, sid), refused)
        else:
            box, url = again(new_aca, refused)
            made.append(box)
            ask_aca(url)
        return round((time.perf_counter() - t) * 1000, 1)
    warm()
    with ThreadPoolExecutor(size) as pool:
        timed(f"{size} new instances at once, until all answer", side, i, lambda: {"each": list(pool.map(one, range(size))), "refused_429": len(refused)})
        list(pool.map(lambda x: hosted("DELETE", f"{PLAIN}/endpoint/sessions/{x}") if side == "hosted" else aca("DELETE", f"sandboxes/{x}"), made))


if __name__ == "__main__":
    args, cfg = options(), settings()
    PLAIN, SNAPSHOT = cfg["agents"]["plain"], cfg["agents"]["snapshot"]
    for n in range(-1, args.rounds):  # round -1 warms both sides up and is left out of the statistics
        both(n, lambda: life_hosted(n, PLAIN, ""), lambda: life_aca(n, ""))
        both(n, lambda: life_hosted(n, SNAPSHOT, ", memory snapshot"), lambda: life_aca(n, ", memory snapshot"))
    if args.ops:
        running()
    for many in args.burst:
        for n in range(args.bursts):
            both(n, lambda: burst("hosted", n, many), lambda: burst("aca", n, many))
    print("DONE", flush=True)
