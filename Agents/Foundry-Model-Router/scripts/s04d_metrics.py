"""Azure Monitor ModelRequests on the test Foundry account, per minute, split by ModelDeploymentName and ModelName.

    python s04d_metrics.py <start UTC> <end UTC>
Shows which deployment served the routed requests: router-managed capacity has no deployment of ours to count against.
"""
import json
import os
import sys

from azh import az, save

sys.stdout.reconfigure(encoding="utf-8")
start, end = sys.argv[1], sys.argv[2]
fid = az("cognitiveservices", "account", "show", "-g", os.environ["ROUTER_RESOURCE_GROUP"], "-n", os.environ["ROUTER_FOUNDRY_ACCOUNT"])["id"]
rows = []
for dim in ("ModelDeploymentName", "ModelName"):
    m = az("monitor", "metrics", "list", "--resource", fid, "--metric", "ModelRequests", "--interval", "PT1M",
           "--start-time", start, "--end-time", end, "--aggregation", "Total", "--filter", f"{dim} eq '*'")
    for ts in m["value"][0]["timeseries"]:
        key = {d["name"]["value"]: d["value"] for d in ts["metadatavalues"]}
        for pt in ts["data"]:
            if pt.get("total"):
                rows.append({"split": dim, **key, "minute": pt["timeStamp"], "requests": pt["total"]})
for r in rows:
    print(f"{r['minute']}  {r['split']:20} {r.get(r['split'].lower(), r.get(r['split'], ''))!s:28} {r['requests']:>4}")
totals = {}
for r in rows:
    k = (r["split"], r.get(r["split"].lower(), r.get(r["split"])))
    totals[k] = totals.get(k, 0) + r["requests"]
print("totals:")
for (split, name), n in sorted(totals.items()):
    print(f"  {split:20} {name!s:28} {n:>4}")
save(f"s04d_metrics_{start.replace(':', '')}_{end.replace(':', '')}.json", {"start": start, "end": end, "rows": rows,
     "totals": [{"split": s, "name": n, "requests": v} for (s, n), v in totals.items()]})
