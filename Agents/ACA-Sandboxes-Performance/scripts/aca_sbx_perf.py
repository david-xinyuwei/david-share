#!/usr/bin/env python3
"""Measure Azure Container Apps Sandboxes from the caller's side with the official Python SDK.

Every step is appended to <out>/<test>_<client>.jsonl (one JSON object per line) and printed;
each test ends with <out>/<test>_<client>_summary.json.

  images   list the public disk images (read only)
  boot     create a sandbox from a public disk image, wait for Running, run a first command, delete it
  suspend  stop and resume one sandbox repeatedly; a counter process kept in RAM (/dev/shm) shows
           whether memory survived (Memory mode) or the guest rebooted (Disk mode)
  fork     snapshot a primed sandbox, then create K sandboxes from that snapshot at once
  burst    create N sandboxes at once, wait until all are Running, check a few, delete them
  wake     stop a sandbox that has an on-demand HTTP port, then wake it with one HTTP request
  cleanup  delete every sandbox and snapshot that carries this run's label
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import random
import statistics
import sys
import time
import urllib.request
from pathlib import Path

from azure.containerapps.sandbox import SandboxGroupClient, endpoint_for_region
from azure.containerapps.sandbox.aio import SandboxGroupClient as AsyncSandboxGroupClient

UTC = dt.timezone.utc

# One shell line that reports the guest's view: kernel uptime, boot id (changes on every boot),
# the in-RAM counter, whether the counter process still runs, and a marker file kept on disk.
PROBE = (
    "u=$(cut -d' ' -f1 /proc/uptime); b=$(cat /proc/sys/kernel/random/boot_id); "
    "c=$(cat /dev/shm/aca_counter 2>/dev/null || echo NA); p=$(cat /dev/shm/aca_counter.pid 2>/dev/null || echo NA); "
    "if [ \"$p\" != NA ] && [ -d /proc/$p ]; then a=alive; else a=gone; fi; "
    "m=$(cat \"$HOME/aca_disk_marker\" 2>/dev/null || echo NA); "
    "echo \"uptime=$u boot_id=$b counter=$c pid=$p pid_state=$a marker=$m\""
)
# Counts up 10 times a second and keeps the value only in RAM (/dev/shm is tmpfs).
COUNTER = (
    "printf '%s\\n' 'echo $$ > /dev/shm/aca_counter.pid' 'n=0' "
    "'while true; do n=$((n+1)); echo $n > /dev/shm/aca_counter; sleep 0.1; done' > /dev/shm/aca_counter.sh; "
    "(setsid nohup bash /dev/shm/aca_counter.sh > /dev/null 2>&1 < /dev/null &); sleep 0.5; "
    "echo started pid=$(cat /dev/shm/aca_counter.pid)"
)
ENV_PROBE = (
    "echo kernel=$(uname -r); grep -E '^(PRETTY_NAME)=' /etc/os-release; echo nproc=$(nproc); "
    "echo mem_kb=$(grep MemTotal /proc/meminfo | tr -s ' ' | cut -d' ' -f2); "
    "echo shm_fs=$(stat -f -c %T /dev/shm); echo user=$(id -un) home=$HOME; "
    "for t in python3 curl setsid; do command -v $t > /dev/null && echo has_$t=yes || echo has_$t=no; done"
)


def now_iso() -> str:
    return dt.datetime.now(UTC).isoformat(timespec="milliseconds")


def ms(seconds: float) -> float:
    return round(seconds * 1000, 1)


class Log:
    def __init__(self, out: Path, test: str, client: str):
        out.mkdir(parents=True, exist_ok=True)
        self.out, self.test, self.client = out, test, client
        self.path = out / f"{test}_{client}.jsonl"
        self._f = self.path.open("a", encoding="utf-8")

    def ev(self, step: str, **kw) -> dict:
        rec = {"test": self.test, "client": self.client, "utc": now_iso(), "step": step, **kw}
        self._f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        self._f.flush()
        brief = {k: v for k, v in kw.items() if k not in ("states", "doc", "guest_raw", "rows")}
        print(f"[{rec['utc']}] {self.test}/{step} {json.dumps(brief, ensure_ascii=False, default=str)[:400]}", flush=True)
        return rec

    def summary(self, data: dict) -> Path:
        p = self.out / f"{self.test}_{self.client}_summary.json"
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"summary -> {p}", flush=True)
        return p


def stats(values: list) -> dict:
    v = [x for x in values if isinstance(x, (int, float))]
    if not v:
        return {"n": 0}
    return {"n": len(v), "median": round(statistics.median(v), 1), "min": round(min(v), 1),
            "max": round(max(v), 1), "mean": round(statistics.fmean(v), 1)}


def parse_probe(text: str | None) -> dict:
    out = {}
    for part in (text or "").split():
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    for k in ("uptime", "counter"):
        try:
            out[k] = float(out[k]) if k == "uptime" else int(out[k])
        except (KeyError, ValueError):
            pass
    return out


def stdout_of(result) -> str:
    for name in ("stdout", "output"):
        v = getattr(result, name, None)
        if v is None and hasattr(result, "get"):
            v = result.get(name)
        if v:
            return v
    return ""


def make_cred(kind: str, aio: bool = False):
    if kind == "cli":
        if aio:
            from azure.identity.aio import AzureCliCredential
        else:
            from azure.identity import AzureCliCredential
        return AzureCliCredential(process_timeout=60)
    if aio:
        from azure.identity.aio import ManagedIdentityCredential
    else:
        from azure.identity import ManagedIdentityCredential
    return ManagedIdentityCredential()


def group_client(a) -> SandboxGroupClient:
    return SandboxGroupClient(endpoint_for_region(a.region), make_cred(a.cred), subscription_id=a.subscription,
                              resource_group=a.resource_group, sandbox_group=a.group)


def async_group_client(a) -> AsyncSandboxGroupClient:
    return AsyncSandboxGroupClient(endpoint_for_region(a.region), make_cred(a.cred, aio=True),
                                   subscription_id=a.subscription, resource_group=a.resource_group,
                                   sandbox_group=a.group)


def labels_for(a, test: str, **extra) -> dict:
    return {"run": a.run_tag, "test": test, "client": a.client, **{k: str(v) for k, v in extra.items()}}


def warm_up(c: SandboxGroupClient, log: Log) -> None:
    """One read before timing so the token fetch and TLS setup are not inside sample 1."""
    t0 = time.perf_counter()
    n = sum(1 for _ in c.list_sandboxes(labels={"run": "warm-up-none"}))
    t1 = time.perf_counter()
    rtt = []
    for _ in range(5):
        x = time.perf_counter()
        sum(1 for _ in c.list_sandboxes(labels={"run": "warm-up-none"}))
        rtt.append(ms(time.perf_counter() - x))
    log.ev("warm_up", first_call_ms=ms(t1 - t0), list_rtt_ms=rtt, list_rtt=stats(rtt), matched=n)


def poll_state(sb, targets: set, interval: float, timeout: float, t_start: float) -> dict:
    """Poll get() until the state is in targets. A state change is known only to have happened
    between the end of the previous GET and the end of the GET that first reports it."""
    seen, last, polls, prev_end = [], None, 0, t_start
    while True:
        a0 = time.perf_counter()
        doc, err = None, None
        try:
            doc = sb.get()
            state = doc.state
        except Exception as e:  # noqa: BLE001 - recorded, polling continues
            state, err = "ERROR", f"{type(e).__name__}: {str(e)[:160]}"
        a1 = time.perf_counter()
        polls += 1
        if state != last:
            seen.append({"state": state, "seen_ms": ms(a1 - t_start), "prev_poll_end_ms": ms(prev_end - t_start),
                         "get_ms": ms(a1 - a0), **({"error": err} if err else {})})
            last = state
        if state in targets or a1 - t_start > timeout:
            return {"state": state, "t": a1, "prev_end": prev_end, "polls": polls, "seen": seen, "doc": doc}
        prev_end = a1
        time.sleep(interval)


def exec_retry(sb, cmd: str, deadline_s: float = 60, pause: float = 0.1) -> dict:
    t0, attempts, errors = time.perf_counter(), 0, []
    while True:
        attempts += 1
        a0 = time.perf_counter()
        try:
            r = sb.exec(cmd)
            return {"ok": True, "attempts": attempts, "call_ms": ms(time.perf_counter() - a0),
                    "t": time.perf_counter(), "stdout": stdout_of(r).strip(), "errors": errors[-3:]}
        except Exception as e:  # noqa: BLE001
            errors.append(f"{type(e).__name__}: {str(e)[:160]}")
            if time.perf_counter() - t0 > deadline_s:
                return {"ok": False, "attempts": attempts, "t": time.perf_counter(), "errors": errors[-3:]}
            time.sleep(pause)


def delete_quietly(sb, log: Log, **ctx) -> None:
    t0 = time.perf_counter()
    try:
        sb.delete()
        log.ev("delete", ok=True, call_ms=ms(time.perf_counter() - t0), **ctx)
    except Exception as e:  # noqa: BLE001
        log.ev("delete", ok=False, error=f"{type(e).__name__}: {str(e)[:200]}", **ctx)


# --------------------------------------------------------------------------- images
def t_images(a) -> int:
    c = group_client(a)
    rows = [img.as_dict() if hasattr(img, "as_dict") else dict(img) for img in c.list_public_disk_images()]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "public_disk_images.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    for r in rows:
        print(r.get("name") or r.get("id"), "|", r.get("displayName") or "", "|", r.get("version") or "")
    print(f"{len(rows)} public images -> {out / 'public_disk_images.json'}")
    c.close()
    return 0


# --------------------------------------------------------------------------- boot
def t_boot(a) -> int:
    log = Log(Path(a.out), "boot", a.client)
    c = group_client(a)
    warm_up(c, log)
    rows = []
    for i in range(a.n):
        t0 = time.perf_counter()
        try:
            sb = c.create_sandbox(disk=a.image, cpu=a.cpu, memory=a.memory, auto_suspend_seconds=60,
                                  labels=labels_for(a, "boot", i=i, image=a.image))
        except Exception as e:  # noqa: BLE001
            log.ev("create_failed", i=i, error=f"{type(e).__name__}: {str(e)[:300]}")
            continue
        t1 = time.perf_counter()
        sid = sb.sandbox_id
        p = poll_state(sb, {"Running"}, a.poll, 180, t0)
        first = exec_retry(sb, PROBE)
        warm = []
        for _ in range(3):
            x = exec_retry(sb, "true")
            warm.append(x.get("call_ms"))
        env = exec_retry(sb, ENV_PROBE).get("stdout", "") if i == 0 else None
        doc = sb.get()
        try:
            up = getattr(sb.get_stats(), "uptime_secs", None)
        except Exception:  # noqa: BLE001
            up = None
        row = {"i": i, "sandbox_id": sid, "image": a.image, "cpu": a.cpu, "memory": a.memory,
               "create_call_ms": ms(t1 - t0), "running_seen_ms": ms(p["t"] - t0),
               "running_prev_poll_end_ms": ms(p["prev_end"] - t0), "final_state": p["state"], "polls": p["polls"],
               "first_exec_ok": first["ok"], "first_exec_attempts": first["attempts"],
               "first_exec_call_ms": first.get("call_ms"), "first_exec_done_ms": ms(first["t"] - t0),
               "warm_exec_ms": warm, "guest": parse_probe(first.get("stdout")), "guest_raw": first.get("stdout"),
               "stats_uptime_secs": up, "created_at": doc.get("createdAt"), "states": p["seen"],
               "exec_errors": first.get("errors")}
        if env is not None:
            row["env_probe"] = env
        log.ev("sample", **row)
        rows.append(row)
        if not a.keep:
            delete_quietly(sb, log, i=i, sandbox_id=sid)
        time.sleep(a.gap)
    log.summary({"test": "boot", "client": a.client, "run_tag": a.run_tag, "image": a.image, "cpu": a.cpu,
                 "memory": a.memory, "poll_interval_s": a.poll, "planned": a.n, "completed": len(rows),
                 "create_call_ms": stats([r["create_call_ms"] for r in rows]),
                 "running_seen_ms": stats([r["running_seen_ms"] for r in rows]),
                 "first_exec_done_ms": stats([r["first_exec_done_ms"] for r in rows]),
                 "first_exec_attempts": stats([r["first_exec_attempts"] for r in rows]),
                 "warm_exec_ms": stats([v for r in rows for v in r["warm_exec_ms"] if v is not None]),
                 "guest_uptime_s_at_first_exec": stats([r["guest"].get("uptime") for r in rows]),
                 "first_exec_ok": sum(1 for r in rows if r["first_exec_ok"])})
    c.close()
    return 0


# --------------------------------------------------------------------------- suspend
def start_counter(sb, log: Log, **ctx) -> dict:
    r = exec_retry(sb, COUNTER)
    m = exec_retry(sb, "date -u +%FT%TZ > \"$HOME/aca_disk_marker\"; cat \"$HOME/aca_disk_marker\"")
    log.ev("counter_started", ok=r["ok"], stdout=r.get("stdout"), marker=m.get("stdout"), **ctx)
    return r


def t_suspend(a) -> int:
    log = Log(Path(a.out), "suspend", a.client)
    c = group_client(a)
    warm_up(c, log)
    rows = []
    for mode in a.modes:
        t0 = time.perf_counter()
        sb = c.create_sandbox(disk=a.image, cpu=a.cpu, memory=a.memory, auto_suspend_seconds=3600,
                              auto_suspend_mode=mode, labels=labels_for(a, "suspend", mode=mode))
        sid = sb.sandbox_id
        p = poll_state(sb, {"Running"}, a.poll, 180, t0)
        log.ev("created", mode=mode, sandbox_id=sid, running_seen_ms=ms(p["t"] - t0), state=p["state"],
               lifecycle=(sb.get().get("lifecycle")))
        start_counter(sb, log, mode=mode, sandbox_id=sid)
        time.sleep(3)
        for i in range(a.n):
            before = exec_retry(sb, PROBE)
            b = parse_probe(before.get("stdout"))
            t_stop = time.perf_counter()
            sb.stop()
            t_stop_ret = time.perf_counter()
            ps = poll_state(sb, {"Stopped"}, a.poll, 180, t_stop)
            stopped_doc = ps["doc"]
            time.sleep(a.gap)
            t_res = time.perf_counter()
            sb.resume()
            t_res_ret = time.perf_counter()
            pr = poll_state(sb, {"Running"}, a.poll, 180, t_res)
            after = exec_retry(sb, PROBE)
            g = parse_probe(after.get("stdout"))
            same_boot = bool(b.get("boot_id")) and b.get("boot_id") == g.get("boot_id")
            pid_same = b.get("pid") not in (None, "NA") and b.get("pid") == g.get("pid") and g.get("pid_state") == "alive"
            cnt_b, cnt_a = b.get("counter"), g.get("counter")
            row = {"mode": mode, "i": i, "sandbox_id": sid,
                   "stop_call_ms": ms(t_stop_ret - t_stop), "stopped_seen_ms": ms(ps["t"] - t_stop),
                   "stopped_prev_poll_end_ms": ms(ps["prev_end"] - t_stop), "stop_final_state": ps["state"],
                   "stopped_at": (stopped_doc or {}).get("stateDetails", {}) if stopped_doc else None,
                   "stopped_gap_s": a.gap,
                   "resume_call_ms": ms(t_res_ret - t_res), "running_seen_ms": ms(pr["t"] - t_res),
                   "running_prev_poll_end_ms": ms(pr["prev_end"] - t_res), "resume_final_state": pr["state"],
                   "first_exec_ok": after["ok"], "first_exec_attempts": after["attempts"],
                   "first_exec_done_ms": ms(after["t"] - t_res),
                   "before": b, "after": g, "same_boot_id": same_boot, "same_pid_alive": pid_same,
                   "counter_before": cnt_b, "counter_after": cnt_a,
                   "counter_delta": (cnt_a - cnt_b) if isinstance(cnt_a, int) and isinstance(cnt_b, int) else None,
                   "marker_kept": b.get("marker") not in (None, "NA") and b.get("marker") == g.get("marker"),
                   "states_stop": ps["seen"], "states_resume": pr["seen"], "exec_errors": after.get("errors")}
            log.ev("cycle", **row)
            rows.append(row)
            if not pid_same:
                start_counter(sb, log, mode=mode, sandbox_id=sid, after_cycle=i)
            time.sleep(2)
        if not a.keep:
            delete_quietly(sb, log, mode=mode, sandbox_id=sid)
    summ = {"test": "suspend", "client": a.client, "run_tag": a.run_tag, "image": a.image, "cpu": a.cpu,
            "memory": a.memory, "poll_interval_s": a.poll, "stopped_gap_s": a.gap, "modes": {}}
    for mode in a.modes:
        r = [x for x in rows if x["mode"] == mode]
        summ["modes"][mode] = {
            "cycles": len(r),
            "stopped_seen_ms": stats([x["stopped_seen_ms"] for x in r]),
            "running_seen_ms": stats([x["running_seen_ms"] for x in r]),
            "first_exec_done_ms": stats([x["first_exec_done_ms"] for x in r]),
            "same_boot_id": sum(1 for x in r if x["same_boot_id"]),
            "same_pid_alive": sum(1 for x in r if x["same_pid_alive"]),
            "marker_kept": sum(1 for x in r if x["marker_kept"]),
            "counter_delta": stats([x["counter_delta"] for x in r]),
        }
    log.summary(summ)
    c.close()
    return 0


# --------------------------------------------------------------------------- fork (async fan-out)
async def _create_many(ac, n: int, rate: float, conc: int, make_kwargs, t0: float, log: Log, tag: str) -> list:
    sem = asyncio.Semaphore(conc)
    gap = 1.0 / rate
    start = time.perf_counter()

    async def one(j: int) -> dict:
        await asyncio.sleep(max(0.0, start + j * gap - time.perf_counter()))
        async with sem:
            retries = 0
            while True:
                ts = time.perf_counter()
                try:
                    sb = await ac.create_sandbox(**make_kwargs(j))
                    return {"j": j, "sandbox_id": sb.sandbox_id, "submit_ms": ms(ts - t0),
                            "accept_ms": ms(time.perf_counter() - t0), "retries": retries}
                except Exception as e:  # noqa: BLE001
                    code = getattr(e, "status_code", None)
                    if code == 429 and retries < 8:
                        retries += 1
                        await asyncio.sleep(1.0 * retries + random.random())
                        continue
                    return {"j": j, "sandbox_id": None, "submit_ms": ms(ts - t0), "status": code,
                            "error": f"{type(e).__name__}: {str(e)[:200]}", "retries": retries}

    res = await asyncio.gather(*(one(j) for j in range(n)))
    ok = sum(1 for r in res if r.get("sandbox_id"))
    log.ev(f"{tag}_submitted", requested=n, accepted=ok, failed=n - ok,
           retries_429=sum(r.get("retries", 0) for r in res),
           last_accept_ms=max((r["accept_ms"] for r in res if r.get("accept_ms")), default=None))
    return res


async def _wait_all_running(ac, labels: dict, ids: set, t0: float, interval: float, timeout: float) -> dict:
    first_seen, prev_end, lists, peak = {}, t0, 0, 0
    while True:
        a0 = time.perf_counter()
        running = set()
        try:
            async for s in ac.list_sandboxes(labels=labels, states=["Running"]):
                running.add(s.id)
        except Exception as e:  # noqa: BLE001
            print(f"list failed: {type(e).__name__}: {str(e)[:160]}", flush=True)
        a1 = time.perf_counter()
        lists += 1
        peak = max(peak, len(running & ids))
        for sid in running & ids:
            first_seen.setdefault(sid, {"seen_ms": ms(a1 - t0), "prev_list_end_ms": ms(prev_end - t0)})
        if ids <= set(first_seen) or a1 - t0 > timeout:
            return {"first_seen": first_seen, "lists": lists, "peak_running": peak, "done_ms": ms(a1 - t0),
                    "all_running": ids <= set(first_seen), "last_list_ms": ms(a1 - a0)}
        prev_end = a1
        await asyncio.sleep(interval)


async def _exec_many(ac, ids: list, cmd: str, t0: float, conc: int = 16) -> dict:
    sem = asyncio.Semaphore(conc)

    async def one(sid: str):
        async with sem:
            sb = ac.get_sandbox_client(sid)
            attempts, start = 0, time.perf_counter()
            while True:
                attempts += 1
                try:
                    r = await sb.exec(cmd)
                    return sid, {"ok": True, "attempts": attempts, "done_ms": ms(time.perf_counter() - t0),
                                 "stdout": stdout_of(r).strip()}
                except Exception as e:  # noqa: BLE001
                    if time.perf_counter() - start > 60:
                        return sid, {"ok": False, "attempts": attempts, "error": f"{type(e).__name__}: {str(e)[:160]}"}
                    await asyncio.sleep(0.1)

    return dict(await asyncio.gather(*(one(s) for s in ids)))


async def _delete_many(ac, ids: list, rate: float, conc: int, log: Log, tag: str) -> None:
    sem, gap, start = asyncio.Semaphore(conc), 1.0 / rate, time.perf_counter()

    async def one(j: int, sid: str):
        await asyncio.sleep(max(0.0, start + j * gap - time.perf_counter()))
        async with sem:
            for attempt in range(6):
                try:
                    await ac.delete_sandbox(sid)
                    return True
                except Exception as e:  # noqa: BLE001
                    if getattr(e, "status_code", None) == 429:
                        await asyncio.sleep(1.0 + attempt + random.random())
                        continue
                    if getattr(e, "status_code", None) == 404:
                        return True
                    return f"{type(e).__name__}: {str(e)[:160]}"
            return "429 retries exhausted"

    res = await asyncio.gather(*(one(j, s) for j, s in enumerate(ids)))
    bad = [r for r in res if r is not True]
    log.ev(f"{tag}_deleted", requested=len(ids), ok=len(ids) - len(bad), failed=len(bad), errors=bad[:5],
           seconds=round(time.perf_counter() - start, 1))


async def _fork(a, log: Log) -> None:
    c = group_client(a)
    warm_up(c, log)
    t0 = time.perf_counter()
    src = c.create_sandbox(disk=a.image, cpu=a.cpu, memory=a.memory, auto_suspend_seconds=3600,
                           labels=labels_for(a, "fork", role="source"))
    p = poll_state(src, {"Running"}, a.poll, 180, t0)
    log.ev("source_created", sandbox_id=src.sandbox_id, running_seen_ms=ms(p["t"] - t0))
    start_counter(src, log, sandbox_id=src.sandbox_id)
    time.sleep(3)
    before = parse_probe(exec_retry(src, PROBE).get("stdout"))
    ts = time.perf_counter()
    snap = src.create_snapshot(name=f"{a.run_tag}-fork")
    snap_ms = ms(time.perf_counter() - ts)
    sd = snap.as_dict() if hasattr(snap, "as_dict") else dict(snap)
    src_after = src.get()
    log.ev("snapshot", snapshot_call_ms=snap_ms, snapshot=sd, source_state_after=src_after.state, before=before)
    snap_id = sd.get("id")
    rows = []
    async with async_group_client(a) as ac:
        for k in a.ks:
            # A restore from a snapshot takes no labels (the SDK rejects them), so clones are tracked by ID.
            def kwargs(j):
                return {"snapshot_id": snap_id, "disk": None, "auto_suspend_seconds": 120}

            t0 = time.perf_counter()
            sub = await _create_many(ac, k, a.rate, a.concurrency, kwargs, t0, log, f"fork{k}")
            ids = {r["sandbox_id"] for r in sub if r.get("sandbox_id")}
            w = await _wait_all_running(ac, None, ids, t0, a.poll_list, 300)
            ex = await _exec_many(ac, sorted(ids), PROBE, t0)
            if ids:
                one = await ac.get_sandbox(sorted(ids)[0])
                log.ev(f"fork{k}_clone_doc", labels=one.get("labels"), resources=one.get("resources"),
                       sources=one.get("sourcesRef"), lifecycle=one.get("lifecycle"))
            for r in sub:
                sid = r.get("sandbox_id")
                g = parse_probe(ex.get(sid, {}).get("stdout")) if sid else {}
                rows.append({"k": k, **r, "running_seen_ms": w["first_seen"].get(sid, {}).get("seen_ms"),
                             "exec_ok": ex.get(sid, {}).get("ok"), "exec_done_ms": ex.get(sid, {}).get("done_ms"),
                             "exec_attempts": ex.get(sid, {}).get("attempts"), "guest": g,
                             "same_boot_id_as_source": g.get("boot_id") == before.get("boot_id"),
                             "counter_from_snapshot": g.get("counter"), "pid_state": g.get("pid_state")})
            log.ev(f"fork{k}_result", all_running=w["all_running"], done_ms=w["done_ms"], lists=w["lists"],
                   rows=[x for x in rows if x["k"] == k])
            if not a.keep:
                await _delete_many(ac, sorted(ids), a.rate, a.concurrency, log, f"fork{k}")
    summ = {"test": "fork", "client": a.client, "run_tag": a.run_tag, "image": a.image, "cpu": a.cpu,
            "memory": a.memory, "snapshot_call_ms": snap_ms, "snapshot": sd, "source_before": before,
            "poll_list_interval_s": a.poll_list, "create_rate_per_s": a.rate, "by_k": {}}
    for k in a.ks:
        r = [x for x in rows if x["k"] == k]
        summ["by_k"][str(k)] = {
            "requested": k, "accepted": sum(1 for x in r if x.get("sandbox_id")),
            "accept_ms": stats([x.get("accept_ms") for x in r]),
            "running_seen_ms": stats([x.get("running_seen_ms") for x in r]),
            "exec_done_ms": stats([x.get("exec_done_ms") for x in r]),
            "exec_ok": sum(1 for x in r if x.get("exec_ok")),
            "same_boot_id_as_source": sum(1 for x in r if x.get("same_boot_id_as_source")),
            "counter_process_alive": sum(1 for x in r if x.get("pid_state") == "alive"),
            "counter_from_snapshot": stats([x.get("counter_from_snapshot") for x in r]),
        }
    log.summary(summ)
    if not a.keep:
        delete_quietly(src, log, role="source", sandbox_id=src.sandbox_id)
        try:
            c.delete_snapshot(snap_id)
            log.ev("snapshot_deleted", snapshot_id=snap_id)
        except Exception as e:  # noqa: BLE001
            log.ev("snapshot_delete_failed", snapshot_id=snap_id, error=f"{type(e).__name__}: {str(e)[:200]}")
    c.close()


def t_fork(a) -> int:
    asyncio.run(_fork(a, Log(Path(a.out), "fork", a.client)))
    return 0


# --------------------------------------------------------------------------- burst
async def _burst(a, log: Log) -> None:
    async with async_group_client(a) as ac:
        x = time.perf_counter()
        async for _ in ac.list_sandboxes(labels={"run": "warm-up-none"}):
            pass
        log.ev("warm_up", first_call_ms=ms(time.perf_counter() - x))
        results = {}
        for n in a.sizes:
            lab = labels_for(a, "burst", n=n)

            def kwargs(j, lab=lab):
                return {"disk": a.image, "cpu": a.cpu, "memory": a.memory, "auto_suspend_seconds": a.auto_suspend,
                        "labels": {**lab, "j": str(j)}}

            t0 = time.perf_counter()
            w0 = now_iso()
            sub = await _create_many(ac, n, a.rate, a.concurrency, kwargs, t0, log, f"burst{n}")
            ids = {r["sandbox_id"] for r in sub if r.get("sandbox_id")}
            w = await _wait_all_running(ac, lab, ids, t0, a.poll_list, a.timeout)
            sample = random.sample(sorted(ids), min(10, len(ids)))
            ex = await _exec_many(ac, sample, PROBE, t0)
            seen = [v["seen_ms"] for v in w["first_seen"].values()]
            per = []
            for r in sub:
                sid = r.get("sandbox_id")
                fs = w["first_seen"].get(sid, {}).get("seen_ms")
                per.append({**r, "running_seen_ms": fs,
                            "accept_to_running_ms": round(fs - r["accept_ms"], 1) if fs and r.get("accept_ms") else None})
            (Path(a.out) / f"burst{n}_{a.client}_per_sandbox.json").write_text(
                json.dumps(per, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
            res = {"n": n, "started_utc": w0, "accepted": len(ids), "failed": n - len(ids),
                   "retries_429": sum(r.get("retries", 0) for r in sub),
                   "last_accept_ms": max((r["accept_ms"] for r in sub if r.get("accept_ms")), default=None),
                   "all_running": w["all_running"], "all_running_ms": w["done_ms"] if w["all_running"] else None,
                   "peak_running": w["peak_running"], "lists": w["lists"],
                   "running_seen_ms": stats(seen),
                   "accept_to_running_ms": stats([p["accept_to_running_ms"] for p in per]),
                   "exec_sample": {k: {kk: vv for kk, vv in v.items() if kk != "stdout"} for k, v in ex.items()},
                   "exec_sample_ok": sum(1 for v in ex.values() if v.get("ok"))}
            log.ev(f"burst{n}_result", **res)
            results[str(n)] = res
            if a.hold > 0 and n >= a.hold_min:
                log.ev("hold_for_portal", seconds=a.hold, n=n)
                await asyncio.sleep(a.hold)
            if not a.keep:
                await _delete_many(ac, sorted(ids), a.rate, a.concurrency, log, f"burst{n}")
                t_del = time.perf_counter()
                while True:
                    left = 0
                    async for _ in ac.list_sandboxes(labels=lab):
                        left += 1
                    if left == 0 or time.perf_counter() - t_del > 300:
                        log.ev(f"burst{n}_gone", remaining=left, seconds=round(time.perf_counter() - t_del, 1))
                        break
                    await asyncio.sleep(5)
            await asyncio.sleep(a.gap)
    log.summary({"test": "burst", "client": a.client, "run_tag": a.run_tag, "image": a.image, "cpu": a.cpu,
                 "memory": a.memory, "create_rate_per_s": a.rate, "concurrency": a.concurrency,
                 "poll_list_interval_s": a.poll_list, "by_n": results})


def t_burst(a) -> int:
    asyncio.run(_burst(a, Log(Path(a.out), "burst", a.client)))
    return 0


# --------------------------------------------------------------------------- wake
SERVER = (
    "printf '%s\\n' "
    "'import http.server, json, os' "
    "'def rd(p):' "
    "'    try: return open(p).read().strip()' "
    "'    except OSError: return None' "
    "'class H(http.server.BaseHTTPRequestHandler):' "
    "'    def do_GET(self):' "
    "'        b = json.dumps({\"counter\": rd(\"/dev/shm/aca_counter\"), \"counter_pid\": rd(\"/dev/shm/aca_counter.pid\"), \"server_pid\": os.getpid(), \"boot_id\": rd(\"/proc/sys/kernel/random/boot_id\"), \"uptime\": rd(\"/proc/uptime\")}).encode()' "
    "'        self.send_response(200); self.send_header(\"Content-Type\", \"application/json\"); self.end_headers(); self.wfile.write(b)' "
    "'    def log_message(self, *x): pass' "
    "'http.server.ThreadingHTTPServer((\"0.0.0.0\", 8080), H).serve_forever()' > /dev/shm/aca_server.py; "
    "(setsid nohup python3 /dev/shm/aca_server.py > /dev/null 2>&1 < /dev/null &); sleep 1; echo server_started"
)


def http_get(url: str, timeout: float = 90) -> dict:
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            t1 = time.perf_counter()
            body = r.read()
            t2 = time.perf_counter()
            return {"status": r.status, "headers_ms": ms(t1 - t0), "total_ms": ms(t2 - t0),
                    "body": body.decode("utf-8", "replace")[:500]}
    except Exception as e:  # noqa: BLE001
        return {"status": getattr(e, "code", None), "total_ms": ms(time.perf_counter() - t0),
                "error": f"{type(e).__name__}: {str(e)[:200]}"}


def t_wake(a) -> int:
    from azure.containerapps.sandbox import AddPortRequest, PortAuthConfig

    log = Log(Path(a.out), "wake", a.client)
    c = group_client(a)
    warm_up(c, log)
    port = AddPortRequest(port=8080, auth=PortAuthConfig(anonymous=True), activation_mode="OnDemand")
    t0 = time.perf_counter()
    sb = c.create_sandbox(disk=a.image, cpu=a.cpu, memory=a.memory, auto_suspend_seconds=3600,
                          ports=[port], labels=labels_for(a, "wake"))
    sid = sb.sandbox_id
    p = poll_state(sb, {"Running"}, a.poll, 180, t0)
    start_counter(sb, log, sandbox_id=sid)
    srv = exec_retry(sb, SERVER)
    doc = sb.get()
    ports = doc.get("ports") or []
    url = None
    for pt in ports:
        url = pt.get("url") or pt.get("fqdn") or pt.get("publicUrl")
        if url:
            break
    if url and not url.startswith("http"):
        url = "https://" + url
    log.ev("ready", sandbox_id=sid, running_seen_ms=ms(p["t"] - t0), server=srv.get("stdout"), ports=ports, url=url)
    if not url:
        log.ev("no_port_url", doc=doc.as_dict() if hasattr(doc, "as_dict") else dict(doc))
        return 2
    warm = [http_get(url) for _ in range(3)]
    log.ev("warm_requests", results=warm)
    rows = []
    for i in range(a.n):
        before = http_get(url)
        t_stop = time.perf_counter()
        sb.stop()
        ps = poll_state(sb, {"Stopped"}, a.poll, 180, t_stop)
        time.sleep(a.gap)
        st_before = sb.get().state
        r = http_get(url, timeout=120)
        t_after = time.perf_counter()
        st_after = poll_state(sb, {"Running"}, a.poll, 60, t_after)
        try:
            jb, ja = json.loads(before.get("body") or "{}"), json.loads(r.get("body") or "{}")
        except ValueError:
            jb, ja = {}, {}
        row = {"i": i, "stopped_seen_ms": ms(ps["t"] - t_stop), "state_before_request": st_before,
               "wake_status": r.get("status"), "wake_headers_ms": r.get("headers_ms"), "wake_total_ms": r.get("total_ms"),
               "wake_error": r.get("error"), "state_after_request": st_after["state"],
               "counter_before": jb.get("counter"), "counter_after": ja.get("counter"),
               "same_server_pid": jb.get("server_pid") == ja.get("server_pid") and ja.get("server_pid") is not None,
               "same_boot_id": jb.get("boot_id") == ja.get("boot_id") and ja.get("boot_id") is not None,
               "body_after": r.get("body")}
        log.ev("cycle", **row)
        rows.append(row)
        time.sleep(2)
    running_ttfb = [w.get("headers_ms") for w in warm if w.get("status") == 200]
    log.summary({"test": "wake", "client": a.client, "run_tag": a.run_tag, "image": a.image, "url_host": url.split("/")[2],
                 "stopped_gap_s": a.gap, "running_request_headers_ms": stats(running_ttfb),
                 "wake_headers_ms": stats([r["wake_headers_ms"] for r in rows if r["wake_status"] == 200]),
                 "wake_total_ms": stats([r["wake_total_ms"] for r in rows if r["wake_status"] == 200]),
                 "wake_ok": sum(1 for r in rows if r["wake_status"] == 200), "cycles": len(rows),
                 "state_before_request": [r["state_before_request"] for r in rows],
                 "same_server_pid": sum(1 for r in rows if r["same_server_pid"]),
                 "same_boot_id": sum(1 for r in rows if r["same_boot_id"])})
    if not a.keep:
        delete_quietly(sb, log, sandbox_id=sid)
    c.close()
    return 0


# --------------------------------------------------------------------------- cleanup
def t_cleanup(a) -> int:
    log = Log(Path(a.out), "cleanup", a.client)
    c = group_client(a)
    # --all-in-group: the group was created for this run only, so every sandbox in it belongs to the run
    # (snapshot clones carry no label of their own).
    sbs = [s for s in c.list_sandboxes(labels=None if a.all_in_group else {"run": a.run_tag})]
    for s in sbs:
        try:
            c.delete_sandbox(s.id)
            log.ev("delete", sandbox_id=s.id, ok=True)
        except Exception as e:  # noqa: BLE001
            log.ev("delete", sandbox_id=s.id, ok=False, error=f"{type(e).__name__}: {str(e)[:200]}")
    snaps = [s for s in c.list_snapshots()
             if a.all_in_group or (s.get("labels") or {}).get("name", "").startswith(a.run_tag)]
    for s in snaps:
        try:
            c.delete_snapshot(s["id"])
            log.ev("delete_snapshot", snapshot_id=s["id"], ok=True)
        except Exception as e:  # noqa: BLE001
            log.ev("delete_snapshot", snapshot_id=s["id"], ok=False, error=f"{type(e).__name__}: {str(e)[:200]}")
    log.ev("done", sandboxes=len(sbs), snapshots=len(snaps))
    c.close()
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("test", choices=["images", "boot", "suspend", "fork", "burst", "wake", "cleanup"])
    ap.add_argument("--subscription", required=True)
    ap.add_argument("--resource-group", required=True)
    ap.add_argument("--group", required=True, help="sandbox group name")
    ap.add_argument("--region", default="eastasia")
    ap.add_argument("--cred", choices=["cli", "mi"], default="cli", help="cli = az login on this machine; mi = managed identity inside a sandbox")
    ap.add_argument("--client", default="laptop", help="label for where this script runs, e.g. laptop or inregion")
    ap.add_argument("--run-tag", required=True, help="label value put on every sandbox this run creates")
    ap.add_argument("--out", required=True)
    ap.add_argument("--image", default="ubuntu")
    ap.add_argument("--cpu", default="1000m")
    ap.add_argument("--memory", default="2048Mi")
    ap.add_argument("-n", type=int, default=10, help="samples (boot), cycles (suspend, wake)")
    ap.add_argument("--modes", nargs="+", default=["Memory", "Disk"])
    ap.add_argument("--ks", type=int, nargs="+", default=[10, 25], help="fork sizes")
    ap.add_argument("--sizes", type=int, nargs="+", default=[10, 100, 1000], help="burst sizes")
    ap.add_argument("--poll", type=float, default=0.1, help="seconds between GET polls of one sandbox")
    ap.add_argument("--poll-list", type=float, default=1.0, help="seconds between list polls (fork, burst)")
    ap.add_argument("--rate", type=float, default=35.0, help="create/delete requests per second (API limit 3,000 per minute)")
    ap.add_argument("--concurrency", type=int, default=64)
    ap.add_argument("--auto-suspend", type=int, default=60, help="burst sandboxes: idle seconds before auto-suspend")
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--gap", type=float, default=2.0, help="seconds between samples; seconds a sandbox stays stopped")
    ap.add_argument("--hold", type=float, default=0, help="burst: seconds to keep sandboxes running for portal screenshots")
    ap.add_argument("--hold-min", type=int, default=0, help="burst: hold only for sizes at or above this")
    ap.add_argument("--keep", action="store_true", help="do not delete what the test created")
    ap.add_argument("--all-in-group", action="store_true", help="cleanup: delete every sandbox and snapshot in the group")
    a = ap.parse_args(argv)
    print(f"[{now_iso()}] start {a.test} client={a.client} group={a.group} region={a.region} run={a.run_tag} "
          f"argv={' '.join(sys.argv[1:])}", flush=True)
    return {"images": t_images, "boot": t_boot, "suspend": t_suspend, "fork": t_fork, "burst": t_burst,
            "wake": t_wake, "cleanup": t_cleanup}[a.test](a)


if __name__ == "__main__":
    sys.exit(main())
