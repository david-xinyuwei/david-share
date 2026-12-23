"""What happens to a running job when the application dies, the instance is stopped, or nobody calls for longer than the idle time.

python scripts/lifecycle.py --tag first                     all four cases at the same time
python scripts/lifecycle.py --tag first --cases crash stop  only these

The job takes one step per second. On the hosted agent it is a resilient task (worker_job/main.py), in the ACA sandbox an ordinary process.
crash    kill -9 of the application; the job is then left alone for 80 s
stop     the instance is stopped after about 10 s, left alone for 45 s and started again
idle     240 steps with an idle time of 120 s, and nobody calls in between
status   an instance without a job: when does it really stop, and when does the API say so
"""
import argparse
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import VersionRefIndicator
from azure.containerapps.sandbox import SandboxGroupClient
from azure.identity import AzureCliCredential

from common import ROOT, aca, hosted, js, settings

PLAIN_JOB = """import os, sys, time
born = time.strftime('%H:%M:%S')
for i in range(1, int(sys.argv[1]) + 1):
    time.sleep(1)
    with open(os.path.expanduser('~/job.log'), 'a') as f:
        f.write(f'{time.time():.0f} step {i} pid {os.getpid()} born {born}\\n')
"""
TICK = "nohup sh -c 'while true; do date +%s >> $HOME/tick.log; sleep 1; done' > /dev/null 2>&1 & sleep 1"
APP = "curl -s -m 3 http://localhost:3000/ || echo no answer"
KILL = "date +%s; kill -9 $(pgrep -f '^python main.py' | head -1)"
t0, lock = time.time(), threading.Lock()


def say(case, side, *text):
    with lock:
        print(f"{time.time() - t0:5.0f} s  {case:<7}{side:<7}", *text, flush=True)


def seconds(stamp: str) -> float:
    return datetime.fromisoformat(stamp).timestamp()


# ---- the two sides
def session(agent, case):
    sid = f"{cfg['prefix']}-{case}-{time.time_ns() // 1_000_000}"
    agents.create_session(agent, agent_session_id=sid, version_indicator=VersionRefIndicator(agent_version="1"))
    return sid


def ask(agent, sid, body):
    return hosted("POST", f"{agent}/endpoint/protocols/invocations?agent_session_id={sid}", body)


def inside(agent, sid, command):
    return js(hosted("POST", f"{agent}/endpoint/sessions/{sid}/computes/default:exec", {"command": command, "timeout_seconds": 60}))["stdout"]


def progress(sid, job):
    """The job's own record: steps done, and one entry per process that worked on it."""
    return js(ask(JOB, sid, {"job": job}))["progress"]


def box(case, idle=900):
    b = group.create_sandbox(disk=None, disk_id=cfg["disk"], cpu="1000m", memory="2048Mi", auto_suspend_seconds=idle, labels={"name": f"{cfg['prefix']}-{case}"})
    b.write_file("/root/job.py", PLAIN_JOB.encode())
    return b


def job_log(b):
    rows = [x.split() for x in b.exec("cat /root/job.log").stdout.strip().splitlines()]
    return [{"at": int(r[0]), "step": int(r[2]), "pid": int(r[4])} for r in rows]


def longest_gap(rows):
    """The step before the longest pause and the step after it."""
    k = max(range(len(rows) - 1), key=lambda n: rows[n + 1]["at"] - rows[n]["at"])
    return {"pause_s": rows[k + 1]["at"] - rows[k]["at"], "step_before": rows[k]["step"], "step_after": rows[k + 1]["step"], "same_process": rows[k]["pid"] == rows[k + 1]["pid"]}


def stopped_after(ticks, start):
    """A loop inside writes the time every second: the last line before a gap is the moment the instance stopped."""
    t = [int(x) for x in ticks.split()]
    return next((round(a - start) for a, b in zip(t, t[1:] + [10 ** 12]) if b - a > 10), None)


# ---- cases
def crash_hosted():
    sid = session(JOB, "crash")
    job = js(ask(JOB, sid, {"steps": 90}))["job"]
    time.sleep(10)
    killed = int(inside(JOB, sid, KILL).split()[0])
    say("crash", "hosted", "application killed; nobody sends anything for 80 s")
    time.sleep(80)
    p = progress(sid, job)
    first, last = p["lives"][0], p["lives"][-1]
    r = {"side": "hosted", "case": "resilient job", "processes": len(p["lives"]), "new_process_after_s": round(seconds(last["process_started"]) - killed) if last is not first else None,
         "continued_from_step": last["from_step"], "entered_as": last["entered_as"], "step_when_asked": p["done"]}
    say("crash", "hosted", r)
    agents.delete_session(JOB, sid)
    return r


def crash_hosted_plain():
    """An agent without a job: what does the next caller get?"""
    sid = session(PLAIN, "plain")
    ask(PLAIN, sid, {"note": "before"})
    inside(PLAIN, sid, KILL)
    asks = []
    while len(asks) < 6:
        t = time.time()
        status = ask(PLAIN, sid, {"note": "after"})[0]
        asks.append({"http": status, "seconds": round(time.time() - t, 1)})
        if status == 200:
            break
        time.sleep(10)
    say("crash", "hosted", "agent without a job, requests after the kill:", asks)
    agents.delete_session(PLAIN, sid)
    return {"side": "hosted", "case": "next requests", "asks": asks}


def crash_aca():
    b = box("crash")
    while not b.exec(APP).stdout.startswith("{"):
        time.sleep(0.5)
    b.exec(KILL)
    say("crash", "aca", "application killed; nobody sends anything for 80 s")
    time.sleep(80)
    r = {"side": "aca", "case": "default", "answers_after_80_s": b.exec(APP).stdout.startswith("{"), "state": b.get().state.value}
    b.stop()
    b.ensure_running()
    r["answers_after_stop_and_start"] = b.exec(APP).stdout.startswith("{")
    say("crash", "aca", r)
    b.delete()
    return r


def crash_aca_restart():
    """The same image with a restart policy and a health check. Only the REST API takes these two settings."""
    app = {"name": "app", "diskImage": {"id": cfg["disk"]}, "resources": {"cpu": "1000m", "memory": "2048Mi"},
           "livenessProbe": {"httpGet": {"port": 3000, "path": "/"}, "initialDelaySeconds": 5, "periodSeconds": 5, "timeoutSeconds": 3, "failureThreshold": 2}}
    sid = js(aca("POST", "sandboxes", {"sourcesRef": {"pod": {"containers": [app], "restartPolicy": "Always"}}, "resources": {"cpu": "1000m", "memory": "2048Mi"},
                                       "labels": {"name": f"{cfg['prefix']}-restart"}, "lifecycle": {"autoSuspendPolicy": {"enabled": True, "interval": 900, "mode": "Memory"}}}))["id"]
    b = group.get_sandbox_client(sid)
    b.ensure_running(timeout=120)

    def answer():
        out = b.exec(APP).stdout.strip()
        return json.loads(out) if out.startswith("{") else None

    def back_after(command):
        while (old := answer()) is None:
            time.sleep(1)
        b.exec("curl -s http://localhost:3000/step")
        b.exec(command)
        t = time.time()
        while time.time() - t < 180:
            time.sleep(2)
            new = answer()
            if new and new["process_started"] != old["process_started"]:
                return {"back_after_s": round(time.time() - t), "steps_in_file": new["steps_on_disk"]}
        return {"back_after_s": None}
    r = {"side": "aca", "case": "restart policy and health check", "killed": back_after(KILL), "hung": back_after(KILL.replace("-9", "-STOP"))}
    say("crash", "aca", r)
    b.delete()
    return r


def stop_hosted():
    sid = session(JOB, "stop")
    job = js(ask(JOB, sid, {"steps": 60}))["job"]
    time.sleep(10)
    agents.stop_session(JOB, sid)
    time.sleep(45)
    state = js(hosted("GET", f"{JOB}/endpoint/sessions/{sid}/computes/default"))["state"]
    js(hosted("POST", f"{JOB}/endpoint/sessions/{sid}/computes/default:start"))
    time.sleep(12)
    p = progress(sid, job)
    r = {"side": "hosted", "state_after_45_s": state, "processes": len(p["lives"]), "continued_from_step": p["lives"][-1]["from_step"], "step_when_asked": p["done"]}
    say("stop", "hosted", r)
    agents.delete_session(JOB, sid)
    return r


def stop_aca():
    b = box("stop")
    b.exec("nohup python3 /root/job.py 60 > /dev/null 2>&1 &")
    time.sleep(10)
    b.stop()
    time.sleep(45)
    state = b.get().state.value
    b.ensure_running()
    time.sleep(12)
    r = {"side": "aca", "state_after_45_s": state, **longest_gap(job_log(b))}
    say("stop", "aca", r)
    b.delete()
    return r


def idle_hosted():
    sid = session(JOB, "idle")
    job = js(ask(JOB, sid, {"steps": STEPS}))["job"]
    time.sleep(STEPS + 90)
    state = js(hosted("GET", f"{JOB}/endpoint/sessions/{sid}/computes/default"))["state"]
    p = progress(sid, job)
    r = {"side": "hosted", "steps": STEPS, "done": p["done"], "processes": len(p["lives"]), "last_step_after_s": round(seconds(p["at"]) - seconds(p["lives"][0]["process_started"])), "state_at_the_end": state}
    say("idle", "hosted", r)
    agents.delete_session(JOB, sid)
    return r


def idle_aca():
    b = box("idle", 120)
    b.exec(f"nohup python3 /root/job.py {STEPS} > /dev/null 2>&1 &")
    time.sleep(STEPS + 90)
    state = b.get().state.value
    b.ensure_running()
    time.sleep(5)
    r = {"side": "aca", "steps": STEPS, "state_at_the_end": state, **longest_gap(job_log(b))}
    say("idle", "aca", r)
    b.delete()
    return r


def status(side, n):
    if side == "hosted":
        sid = session(JOB, f"status{n}")
        read = lambda: js(hosted("GET", f"{JOB}/endpoint/sessions/{sid}/computes/default"))["state"]
        run = lambda command: inside(JOB, sid, command)
    else:
        b = box(f"status{n}", 120)
        read, run = lambda: b.get().state.value, lambda command: b.exec(command).stdout
    run(TICK)
    start, told = time.time(), None
    while told is None and time.time() - start < 900:
        time.sleep(15)
        if read().lower() in ("stopped", "suspended", "idle"):
            told = round(time.time() - start)
    if side == "aca":
        b.ensure_running()
    r = {"side": side, "idle_time_s": 120, "stopped_after_s": stopped_after(run("cat $HOME/tick.log"), start), "api_said_so_after_s": told}
    say("status", side, r)
    agents.delete_session(JOB, sid) if side == "hosted" else b.delete()
    return r


CASES = {"crash": [crash_hosted, crash_hosted_plain, crash_aca, crash_aca_restart], "stop": [stop_hosted, stop_aca], "idle": [idle_hosted, idle_aca],
         "status": [lambda: status("hosted", 1), lambda: status("hosted", 2), lambda: status("aca", 1), lambda: status("aca", 2)]}


def guarded(case, fn):
    try:
        return {"case_group": case, **fn()}
    except Exception as e:  # noqa: BLE001 - one failed case must not hide the others
        say(case, "", "FAILED", f"{type(e).__name__}: {str(e)[:400]}")
        return {"case_group": case, "error": f"{type(e).__name__}: {str(e)[:400]}"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tag", required=True, help="name of this run; the records go to runs/<tag>/lifecycle.json")
    parser.add_argument("--cases", nargs="+", choices=list(CASES), default=list(CASES))
    parser.add_argument("--steps", type=int, default=240, help="length of the job in the idle case, in seconds")
    args = parser.parse_args()
    file = ROOT / "runs" / args.tag / "lifecycle.json"
    if file.exists():
        raise SystemExit(f"{file} exists: give every run its own --tag")
    cfg, STEPS = settings(), args.steps
    JOB, PLAIN = cfg["agents"]["job"], cfg["agents"]["plain"]
    cred = AzureCliCredential(process_timeout=90)
    agents = AIProjectClient(endpoint=cfg["project"], credential=cred, allow_preview=True).agents
    group = SandboxGroupClient(cfg["plane"], cred, subscription_id=cfg["subscription"], resource_group=cfg["resourceGroup"], sandbox_group=cfg["sandboxGroup"])
    with ThreadPoolExecutor(12) as pool:
        rows = list(pool.map(lambda x: guarded(*x), [(c, fn) for c in args.cases for fn in CASES[c]]))
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    failed = sum("error" in r for r in rows)
    print(f"{len(rows)} results, {failed} failed -> {file.relative_to(ROOT).as_posix()}")
    raise SystemExit(1 if failed else 0)
