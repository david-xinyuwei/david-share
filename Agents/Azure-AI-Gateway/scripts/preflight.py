"""Read-only preflight before the first change: account, CLI extension, providers, regions, quota, existing gateways."""
import os
import sys

from azh import az, save, now

sys.stdout.reconfigure(encoding="utf-8")
REGION = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("AIGW_LOCATION", "swedencentral")
rec = {"time": now(), "region": REGION}
acc = az("account", "show")
rec["account"] = {"name": acc["name"], "id": acc["id"], "tenantId": acc["tenantId"], "user": acc["user"]["name"]}
print("account:", acc["name"], acc["id"], "tenant", acc["tenantId"])
ext = az("extension", "show", "--name", "aigateway", check=False)
rec["aigateway_extension"] = ext.get("version") if isinstance(ext, dict) and "version" in ext else ext
print("aigateway extension:", rec["aigateway_extension"])
for ns in ("Microsoft.ApiManagement", "Microsoft.CognitiveServices", "Microsoft.Insights", "Microsoft.OperationalInsights"):
    st = az("provider", "show", "--namespace", ns, "--query", "registrationState", out="tsv")
    rec.setdefault("providers", {})[ns] = st
    print("provider", ns, st)
regions = az("provider", "show", "--namespace", "Microsoft.ApiManagement",
             "--query", "resourceTypes[?resourceType=='aigateways'].locations | [0]")
rec["aigateway_regions"] = regions
print("aigateway regions:", len(regions), regions)
gws = az("resource", "list", "--resource-type", "Microsoft.ApiManagement/aigateways", check=False)
rec["existing_gateways"] = [(g["name"], g["location"], g["resourceGroup"]) for g in gws] if isinstance(gws, list) else gws
print("existing gateways:", rec["existing_gateways"])
use = az("cognitiveservices", "usage", "list", "-l", REGION, check=False)
rows = []
if isinstance(use, list):
    for u in use:
        n = u["name"]["value"]
        if n in ("OpenAI.GlobalStandard.gpt-5.4-mini", "OpenAI.GlobalStandard.gpt-6-sol"):
            rows.append((n, u["currentValue"], u["limit"]))
rec["quota"] = rows
for r in rows:
    print("quota", *r)
models = az("cognitiveservices", "model", "list", "-l", REGION,
            "--query", "[?model.name=='gpt-5.4-mini' || model.name=='gpt-6-sol'].{name:model.name, version:model.version, skus:model.skus[].name}", check=False)
rec["models"] = models
print("models:", models)
rgs = az("group", "list", "--query", "[?name=='%s'].{name:name, location:location}" % os.environ.get("AIGW_RESOURCE_GROUP", ""))
rec["groups"] = rgs
print("groups:", rgs)
save("preflight.json", rec)
print("PREFLIGHT=DONE")
