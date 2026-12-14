"""prompt_cache_key on the 2-instance deployment, sent alongside bench.py's 'loaded' phase (same background load).

Learn, "Production workloads on managed compute" (updated 17 Nov 2026): prompt-aware routing is on by default for
multi-instance deployments; `prompt_cache_key` is an optional affinity hint. bench.py measures the default; this adds
the same probe with a key per prefix. Starts when run.log reports the end of the idle phase of inf-t2-h100x2.
Usage: py -3.13 t2_key.py <run dir>
"""
import json
import random
import sys
import time
from pathlib import Path

import bench as b

run_dir = Path(sys.argv[1])
DEP = "inf-t2-h100x2"
TRIGGER = f"{DEP}: idle, prefix reuse by round"
out = run_dir / "t2_key.jsonl"
note_file = run_dir / "t2_key.log"


def note(message: str) -> None:
    with note_file.open("a", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%S") + " " + message + "\n")


note("waiting for the trigger line")
deadline = time.time() + 100 * 60
while time.time() < deadline:
    text = (run_dir / "run.log").read_text(encoding="utf-8", errors="replace") if (run_dir / "run.log").is_file() else ""
    if TRIGGER in text:
        break
    if f"{DEP}: deleted without" in text or f"{DEP}: error" in text or f"managed compute deployment {DEP}: deletion accepted" in text:
        note("the deployment is not measured; exiting")
        sys.exit(0)
    time.sleep(3)
else:
    note("no trigger before the deadline; exiting")
    sys.exit(0)

sol = b.solution()
seed = f"{DEP}-key-{time.time():.0f}"
docs = [b.document(f"{seed}-{k}", b.ROUTING_TOKENS) for k in range(b.ROUTING_PREFIXES)]
order, rnd = list(range(b.ROUTING_PREFIXES)), random.Random(seed)
note(f"started; {b.ROUTING_PREFIXES} prefixes x {b.ROUTING_ROUNDS} rounds, prompt_cache_key per prefix")
recs = []
for round_no in range(1, b.ROUTING_ROUNDS + 1):
    rnd.shuffle(order)
    for k in order:
        r = b.send(sol, DEP, [{"role": "system", "content": docs[k]}, {"role": "user", "content": f"Question {round_no}: reply with one word."}],
                   16, f"key-p{k}-r{round_no}", {**b.REASONING_OFF, "prompt_cache_key": f"{seed}-{k}"}, keep_headers=True)
        r.update({"prefix": k, "round": round_no, "unit": "t2-key"})
        recs.append(r)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
summary = {f"round{n}": b.hit_summary([r for r in recs if r["round"] == n]) for n in range(1, b.ROUTING_ROUNDS + 1)}
(run_dir / "t2_key_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
note(f"done; reuse by round {[v['hits'] for v in summary.values()]} of {b.ROUTING_PREFIXES}; HTTP {sorted({r['http'] for r in recs})}")
