"""Which instance served each routing probe of the 2-instance deployment (response header azureml-model-session).
Usage: py -3.13 t2_instances.py <run dir>"""
import collections
import json
import sys
from pathlib import Path

import bench as b

run_dir = Path(sys.argv[1])
recs = [json.loads(x) for x in (run_dir / "requests.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
key = [json.loads(x) for x in (run_dir / "t2_key.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
probes = {"idle": [r for r in recs if r.get("unit") == "t2" and str(r.get("tag", "")).startswith("idle-")],
          "loaded": [r for r in recs if r.get("unit") == "t2" and str(r.get("tag", "")).startswith("loaded-")],
          "loaded + prompt_cache_key": key}
names = {}


def inst(r):
    v = (r.get("headers") or {}).get("azureml-model-session")
    if v is None:
        return None
    return names.setdefault(v, f"instance {len(names) + 1}")


lines = []
for phase, rs in probes.items():
    by_prefix = collections.defaultdict(dict)
    for r in rs:
        by_prefix[r["prefix"]][r["round"]] = r
    count = collections.Counter(inst(r) for r in rs)
    same2 = sum(1 for p in by_prefix.values() if 1 in p and 2 in p and inst(p[1]) == inst(p[2]))
    same3 = sum(1 for p in by_prefix.values() if 1 in p and 3 in p and inst(p[1]) == inst(p[3]))
    # does a reuse coincide with landing on the instance of round 1?
    agree = sum(1 for p in by_prefix.values() for n in (2, 3) if n in p and 1 in p and (inst(p[n]) == inst(p[1])) == bool(b.hit(p[n])))
    lines.append(f"{phase}: requests per instance {dict(count)}; round 2 on the instance of round 1: {same2} of {len(by_prefix)}; "
                 f"round 3: {same3} of {len(by_prefix)}; reuse matches 'same instance' in {agree} of {2 * len(by_prefix)} follow-ups; "
                 f"round 1 per instance {dict(collections.Counter(inst(p[1]) for p in by_prefix.values() if 1 in p))}")
sess = [r for r in recs if r.get("unit") == "t2" and str(r.get("tag", "")).startswith("session")]
by_s = collections.defaultdict(dict)
for r in sess:
    by_s[r["session"]][r["turn"]] = r
stay = sum(1 for s in by_s.values() for t in (2, 3, 4) if t in s and 1 in s and inst(s[t]) == inst(s[1]))
lines.append(f"sessions: requests per instance {dict(collections.Counter(inst(r) for r in sess))}; turns 2-4 on the instance of turn 1: {stay} of {3 * len(by_s)}")
bad = [(r.get("tag"), r.get("http"), (r.get("error") or "")[:160]) for r in recs if r.get("unit") == "t2" and r.get("http") != 200]
lines.append(f"t2 requests not answered: {bad}")
lines.append(f"instance names: {names}")
(run_dir / "t2_instances.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
