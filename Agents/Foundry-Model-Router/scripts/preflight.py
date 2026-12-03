"""Read-only preflight before the first change: account, resource providers, quota, models, resource group."""
import os
import sys

from azh import az, save, now

sys.stdout.reconfigure(encoding="utf-8")
REGION = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ROUTER_LOCATION", "swedencentral")
rec = {"time": now(), "region": REGION}
acc = az("account", "show")
rec["account"] = {"name": acc["name"], "id": acc["id"], "tenantId": acc["tenantId"], "user": acc["user"]["name"]}
print("account:", acc["name"], acc["id"], "tenant", acc["tenantId"])
for ns in ("Microsoft.CognitiveServices", "Microsoft.Insights"):
    st = az("provider", "show", "--namespace", ns, "--query", "registrationState", out="tsv")
    rec.setdefault("providers", {})[ns] = st
    print("provider", ns, st)
use = az("cognitiveservices", "usage", "list", "-l", REGION, check=False)
rows = []
if isinstance(use, list):
    for u in use:
        n = u["name"]["value"]
        if n in ("OpenAI.GlobalStandard.gpt-5.4-mini", "OpenAI.GlobalStandard.gpt-6-sol", "OpenAI.GlobalStandard.gpt-5.4-nano",
              "OpenAI.GlobalStandard.ModelRouter"):
            rows.append((n, u["currentValue"], u["limit"]))
rec["quota"] = rows
for r in rows:
    print("quota", *r)
models = az("cognitiveservices", "model", "list", "-l", REGION,
            "--query", "[?model.name=='gpt-5.4-mini' || model.name=='gpt-6-sol' || model.name=='gpt-5.4-nano' || model.name=='model-router'].{name:model.name, version:model.version, skus:model.skus[].name}", check=False)
rec["models"] = models
print("models:", models)
rgs = az("group", "list", "--query", "[?name=='%s'].{name:name, location:location}" % os.environ.get("ROUTER_RESOURCE_GROUP", ""))
rec["groups"] = rgs
print("groups:", rgs)
save("preflight.json", rec)
print("PREFLIGHT=DONE")
