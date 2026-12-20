"""Run the stage 1 and stage 2 writer loops in parallel; GPU evaluations are serialized by flock on the VM."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.environ.get("KDA_OUT", "kda_run"))
os.makedirs(OUT, exist_ok=True)
procs = []
for s in ("1", "2"):
    log = open(os.path.join(OUT, f"stage{s}_stdout.log"), "a", encoding="utf-8")
    procs.append(subprocess.Popen([sys.executable, os.path.join(HERE, "agent_loop.py"), "--stage", s],
                                  stdout=log, stderr=subprocess.STDOUT, cwd=OUT, env={**os.environ, "KDA_OUT": OUT}))
codes = [p.wait() for p in procs]
print("RUN_BOTH_DONE", codes, flush=True)
