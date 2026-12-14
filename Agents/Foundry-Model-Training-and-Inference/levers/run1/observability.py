"""BRK246 public slide 15 "Zero-config observability from first request": what Azure Monitor recorded for this run's
deployments (read-only; metrics stay queryable after the deployments are deleted). Usage: observability.py <run dir>"""
import collections
import json
import sys
from pathlib import Path
from urllib.parse import quote

import bench as b

run_dir = Path(sys.argv[1])
f = b.f
f._log_file = run_dir / "observability.log"
sol = b.solution()
SPAN = "2026-12-04T02:20:00Z/2026-12-04T03:15:00Z"
out = {"span": SPAN, "account": sol.account}

code, _, defs = f.http("GET", f"{sol.account_id}/providers/microsoft.insights/metricDefinitions?api-version=2018-01-01")
defs = defs.get("value", []) if code == 200 and isinstance(defs, dict) else []
out["definitions"] = [{"name": d["name"]["value"], "display": d["name"].get("localizedValue"), "unit": d.get("unit"),
                       "aggregations": d.get("supportedAggregationTypes"), "dimensions": [x["value"] for x in d.get("dimensions") or []]}
                      for d in defs]
print(f"metric definitions: {len(defs)} (HTTP {code})")
wanted = [d for d in out["definitions"] if "ModelDeploymentName" in d["dimensions"]]
print("with a deployment dimension: " + ", ".join(f"{d['name']} ({d['unit']})" for d in wanted))

reqs = [json.loads(x) for x in (run_dir / "requests.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
reqs += [json.loads(x) for x in (run_dir / "t2_key.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
dep_of = {"t1-a100": "inf-t1-a100", "t1-h100": "inf-t1-h100", "t1-h200": "inf-t1-h200", "t2": "inf-t2-h100x2", "t2-key": "inf-t2-h100x2"}
client = collections.defaultdict(lambda: {"requests": 0, "http200": 0, "promptTokens": 0, "completionTokens": 0})
for r in reqs:
    dep = r.get("model") if r.get("unit") == "t3" else dep_of.get(r.get("unit"))
    c = client[dep]
    c["requests"] += 1
    c["http200"] += r.get("http") == 200
    c["promptTokens"] += r.get("promptTokens") or 0
    c["completionTokens"] += r.get("completionTokens") or 0
out["client"] = client

out["metrics"] = {}
for d in wanted:
    agg = "Total" if "Total" in (d["aggregations"] or []) else (d["aggregations"] or ["Average"])[0]
    extra = ["Average", "Maximum"] if d["unit"] in ("MilliSeconds", "Seconds", "CountPerSecond") else []
    aggs = ",".join(dict.fromkeys([agg, *[a for a in extra if a in (d["aggregations"] or [])]]))
    flt = quote("ModelDeploymentName eq '*'")
    url = (f"{sol.account_id}/providers/microsoft.insights/metrics?api-version=2018-01-01&metricnames={quote(d['name'])}"
           f"&timespan={SPAN}&interval=PT5M&aggregation={aggs}&$filter={flt}")
    code, _, body = f.http("GET", url)
    series = {}
    for m in (body or {}).get("value", []) if code == 200 and isinstance(body, dict) else []:
        for ts in m.get("timeseries", []):
            dep = next((x["value"] for x in ts.get("metadatavalues", []) if x["name"]["value"].lower() == "modeldeploymentname"), "?")
            if not dep.startswith("inf-"):
                continue
            points = ts.get("data", [])
            s = {}
            for a in aggs.split(","):
                vals = [p.get(a.lower()) for p in points if p.get(a.lower()) is not None]
                if vals:
                    s[a] = round(sum(vals), 3) if a == "Total" else round(max(vals) if a == "Maximum" else sum(vals) / len(vals), 3)
            series[dep] = s
    out["metrics"][d["name"]] = {"http": code, "unit": d["unit"], "aggregations": aggs, "byDeployment": series}
    print(f"{d['name']} [{d['unit']}; {aggs}]: HTTP {code}; " + "; ".join(f"{k} {v}" for k, v in sorted(series.items())))
print("client side: " + "; ".join(f"{k}: {v['requests']} requests, {v['http200']} HTTP 200, prompt {v['promptTokens']}, completion {v['completionTokens']}"
                                  for k, v in sorted(client.items(), key=lambda x: str(x[0]))))
(run_dir / "observability.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
