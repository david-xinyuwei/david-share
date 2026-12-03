"""Shared az helper of the Python scripts: JSON in/out, raw files under the run folder (ROUTER_OUT, default out/)."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

AZ = shutil.which("az.cmd") or shutil.which("az")
ENV = dict(os.environ)
RUN = Path(os.environ.get("ROUTER_OUT") or Path(__file__).resolve().parent.parent / "out")
RAW = RUN / "raw"
RAW.mkdir(parents=True, exist_ok=True)


def az(*args, check=True, out="json"):
    p = subprocess.run([AZ, *args, "-o", out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        if check:
            raise RuntimeError("az %s failed: %s" % (" ".join(args[:4]), p.stderr.strip()[-1500:]))
        return {"_error": p.stderr.strip()[-1500:], "_rc": p.returncode}
    if out != "json":
        return p.stdout.strip()
    return json.loads(p.stdout) if p.stdout.strip() else None


def az_wait(label, *args, every=20):
    """Long ARM operation with heartbeat lines, so the terminal does not look idle."""
    t0 = time.time()
    p = subprocess.Popen([AZ, *args, "-o", "json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", env=ENV, stdin=subprocess.DEVNULL)
    while True:
        try:
            o, e = p.communicate(timeout=every)
            break
        except subprocess.TimeoutExpired:
            print("  %s: running %d s" % (label, time.time() - t0), flush=True)
    data = None
    if p.returncode == 0 and o.strip():
        try:
            data = json.loads(o)
        except ValueError:
            data = o.strip()[:2000]
    return {"rc": p.returncode, "seconds": round(time.time() - t0, 1), "data": data, "err": e.strip()[-1500:]}


def token(resource):
    return az("account", "get-access-token", "--resource", resource)["accessToken"]


def save(name, obj):
    path = RAW / name
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")
