#!/usr/bin/env python3
"""Run aca_sbx_perf.py inside a sandbox in the same region (the "sandbox inception" pattern of
Azure-Samples/azure-container-apps-sandboxes python/samples/04-swarms/01-sandbox-inception).

The orchestrator sandbox lives in its own sandbox group whose system-assigned managed identity holds
'Container Apps SandboxGroup Data Owner' on the test group, so no credential is copied into it.

  start   create the orchestrator sandbox, upload aca_sbx_perf.py, install the SDK from PyPI
  launch  start a phase (boot, suspend, fork, burst) in the background inside the orchestrator
  watch   print the orchestrator's run log until the phase writes PHASE_DONE (an exec every few
          seconds also keeps the orchestrator from going idle)
  pull    copy /root/out from the orchestrator to a local folder (SHA-256 recorded)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from azure.identity import AzureCliCredential
from azure.containerapps.sandbox import SandboxGroupClient, endpoint_for_region

HERE = Path(__file__).resolve().parent
SDK_SPEC = "azure-containerapps-sandbox==1.0.0b1 azure-identity aiohttp"

PHASES = {
    "boot": "boot -n 10 --image ubuntu",
    "suspend": "suspend -n 10 --modes Memory Disk --image ubuntu",
    "fork": "fork --ks 10 25 --poll-list 0.5 --image ubuntu",
    "burst": "burst --sizes 10 100 1000 --cpu 250m --memory 512Mi --poll-list 1 --image ubuntu",
}


def out_of(r) -> str:
    return (getattr(r, "stdout", None) or "") + (("\nSTDERR: " + r.stderr) if getattr(r, "stderr", None) else "")


def orch_client(a) -> SandboxGroupClient:
    return SandboxGroupClient(endpoint_for_region(a.region), AzureCliCredential(process_timeout=60),
                              subscription_id=a.subscription, resource_group=a.resource_group,
                              sandbox_group=a.orch_group)


def find_orchestrator(c: SandboxGroupClient, tag: str):
    for s in c.list_sandboxes(labels={"run": tag, "role": "orchestrator"}):
        return c.get_sandbox_client(s.id)
    sys.exit("no orchestrator sandbox found; run start first")


def cmd_start(a) -> int:
    c = orch_client(a)
    t0 = time.perf_counter()
    sb = c.create_sandbox(disk=a.image, cpu="1000m", memory="2048Mi", auto_suspend_seconds=3600,
                          labels={"run": a.run_tag, "role": "orchestrator"})
    print(f"orchestrator {sb.sandbox_id} created in {time.perf_counter() - t0:.2f} s, state {sb.get().state}")
    src = (HERE / "aca_sbx_perf.py").read_bytes()
    sb.write_file("/root/aca_sbx_perf.py", src)
    print(f"uploaded aca_sbx_perf.py ({len(src)} bytes, sha256 {hashlib.sha256(src).hexdigest()[:16]})")
    r = sb.exec("python3 --version; pip --version")
    print(out_of(r).strip())
    t1 = time.perf_counter()
    r = sb.exec(f"pip install --quiet --break-system-packages {SDK_SPEC} > /root/pip.log 2>&1; echo exit=$?; "
                "python3 -c \"import importlib.metadata as m; print('sdk', m.version('azure-containerapps-sandbox'), "
                "'identity', m.version('azure-identity'), 'aiohttp', m.version('aiohttp'))\"")
    print(f"pip install in {time.perf_counter() - t1:.1f} s: {out_of(r).strip()}")
    r = sb.exec("env | grep -E '^(IDENTITY_ENDPOINT|MSI_ENDPOINT|AZURE_)' | cut -d= -f1; "
                "cat /proc/cpuinfo | grep -m1 'model name'; nproc")
    print("identity env keys and cpu:", out_of(r).strip().replace("\n", " | "))
    c.close()
    return 0


def cmd_launch(a) -> int:
    c = orch_client(a)
    sb = find_orchestrator(c, a.run_tag)
    common = (f"--subscription {a.subscription} --resource-group {a.resource_group} --group {a.group} "
              f"--region {a.region} --cred mi --client inregion --run-tag {a.run_tag} --out /root/out")
    extra = a.extra or ""
    line = (f"mkdir -p /root/out; echo \"PHASE_START {a.phase} $(date -u +%FT%T.%3NZ)\" >> /root/out/run_all.log; "
            f"python3 /root/aca_sbx_perf.py {PHASES[a.phase]} {extra} {common} > /root/out/{a.phase}.console 2>&1; "
            f"echo \"PHASE_DONE {a.phase} exit=$? $(date -u +%FT%T.%3NZ)\" >> /root/out/run_all.log")
    sb.write_file(f"/root/run_{a.phase}.sh", ("#!/bin/bash\n" + line + "\n").encode())
    r = sb.exec(f"(setsid nohup bash /root/run_{a.phase}.sh > /dev/null 2>&1 < /dev/null &); sleep 1; "
                f"tail -n 2 /root/out/run_all.log")
    print(out_of(r).strip())
    c.close()
    return 0


def cmd_watch(a) -> int:
    c = orch_client(a)
    sb = find_orchestrator(c, a.run_tag)
    last, t0 = "", time.perf_counter()
    while True:
        try:
            r = sb.exec(f"tail -n 1 /root/out/{a.phase}.console 2>/dev/null; grep -c . /root/out/run_all.log; "
                        f"grep 'PHASE_DONE {a.phase}' /root/out/run_all.log | tail -n 1")
            text = out_of(r).strip()
        except Exception as e:  # noqa: BLE001
            text = f"exec error: {type(e).__name__}: {str(e)[:150]}"
        if text != last:
            print(f"[{time.perf_counter() - t0:6.0f} s] {text[:600]}", flush=True)
            last = text
        if f"PHASE_DONE {a.phase}" in text or time.perf_counter() - t0 > a.max_seconds:
            break
        time.sleep(a.every)
    c.close()
    return 0


def cmd_pull(a) -> int:
    c = orch_client(a)
    sb = find_orchestrator(c, a.run_tag)
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    listing = sb.exec("cd /root/out && for f in *; do echo \"$f $(sha256sum \"$f\" | cut -d' ' -f1)\"; done")
    manifest = []
    for row in out_of(listing).strip().splitlines():
        name, digest = row.rsplit(" ", 1)
        data = sb.read_file(f"/root/out/{name}")
        (dest / name).write_bytes(data)
        local = hashlib.sha256(data).hexdigest()
        manifest.append({"file": name, "bytes": len(data), "sha256_sandbox": digest, "sha256_local": local,
                         "equal": local == digest})
        print(f"{name}: {len(data)} bytes, sha256 equal={local == digest}")
    (dest / "_pull_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    c.close()
    return 0 if all(m["equal"] for m in manifest) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["start", "launch", "watch", "pull"])
    ap.add_argument("--subscription", required=True)
    ap.add_argument("--resource-group", required=True)
    ap.add_argument("--group", required=True, help="test sandbox group the orchestrator works on")
    ap.add_argument("--orch-group", required=True, help="sandbox group that holds the orchestrator")
    ap.add_argument("--region", default="eastasia")
    ap.add_argument("--run-tag", required=True)
    ap.add_argument("--image", default="python-3.14")
    ap.add_argument("--phase", choices=list(PHASES), default="boot")
    ap.add_argument("--extra", default="", help="extra arguments for aca_sbx_perf.py")
    ap.add_argument("--every", type=float, default=15)
    ap.add_argument("--max-seconds", type=float, default=1800)
    ap.add_argument("--dest", default=".")
    a = ap.parse_args(argv)
    return {"start": cmd_start, "launch": cmd_launch, "watch": cmd_watch, "pull": cmd_pull}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
