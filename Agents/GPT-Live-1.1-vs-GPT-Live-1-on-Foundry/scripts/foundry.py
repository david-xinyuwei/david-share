"""Create, check or remove the Foundry resource and the deployments that ab_run.py calls (README, steps 2, 3 and 7).

    python scripts/foundry.py preflight   reads only: your sign-in, the model versions and your quota in the region,
                                          and what already exists
    python scripts/foundry.py up          creates what is missing: the resource group, a Foundry resource that
                                          accepts Microsoft Entra sign-in only, the deployments gpt-live-1,
                                          gpt-live-1.1 and gpt-5.4, and a Foundry User role for you if you have no
                                          role on the resource that can call it
    python scripts/foundry.py check       reads the resource, the deployments and your roles back
    python scripts/foundry.py down        deletes the resource group and purges the Foundry resource

Environment variables (README, step 2): GPTLIVE_RESOURCE_GROUP, GPTLIVE_ACCOUNT, GPTLIVE_REGION (default
canadacentral), GPTLIVE_BACKEND_CAPACITY (default 20, in thousands of tokens per minute) and, optionally,
AZURE_CONFIG_DIR for the Azure CLI profile. Sign in first with az login and az account set.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

RG = os.environ.get("GPTLIVE_RESOURCE_GROUP", "")
ACCOUNT = os.environ.get("GPTLIVE_ACCOUNT", "")
REGION = os.environ.get("GPTLIVE_REGION", "canadacentral")
BACKEND_CAPACITY = int(os.environ.get("GPTLIVE_BACKEND_CAPACITY", "20"))
# deployment name = model name, as ab_run.py expects; (name, version, capacity)
DEPLOYMENTS = [("gpt-live-1", "2026-09-10", 1), ("gpt-live-1.1", "2026-11-19", 1),
               ("gpt-5.4", "2026-03-05", BACKEND_CAPACITY)]
# built-in roles whose data actions cover GPT-Live sessions, text to speech and fast transcription
DATA_ROLES = {"Foundry User", "Azure AI User", "Cognitive Services User"}
AZ = shutil.which("az") or "az"


def az(*args: str, check: bool = True):
    r = subprocess.run([AZ, *args, "--only-show-errors", "-o", "json"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        if check:
            raise SystemExit(f"az {' '.join(args[:4])} failed:\n{r.stderr.strip()[-1500:]}")
        return None
    return json.loads(r.stdout) if r.stdout.strip() else None


def need_env() -> None:
    missing = [n for n, v in (("GPTLIVE_RESOURCE_GROUP", RG), ("GPTLIVE_ACCOUNT", ACCOUNT)) if not v]
    if missing:
        raise SystemExit(f"Set the environment variable {', '.join(missing)} (README, step 2)")


def account():
    if not az("group", "exists", "-n", RG):
        return None
    return az("cognitiveservices", "account", "show", "-g", RG, "-n", ACCOUNT, check=False)


def deployments() -> dict:
    return {d["name"]: d for d in az("cognitiveservices", "account", "deployment", "list", "-g", RG, "-n", ACCOUNT)}


def my_roles(scope: str) -> tuple[str, set]:
    me = az("ad", "signed-in-user", "show")["id"]
    ras = az("role", "assignment", "list", "--scope", scope, "--assignee", me, "--include-inherited")
    return me, {r["roleDefinitionName"] for r in ras}


def preflight() -> bool:
    need_env()
    sub = az("account", "show")
    print(f"signed in as {sub['user']['name']}, subscription {sub['name']}")
    acc = account()
    have = deployments() if acc else {}
    print(f"Foundry resource {ACCOUNT} in {RG}: {'exists' if acc else 'does not exist yet'}")
    models = az("cognitiveservices", "model", "list", "-l", REGION)
    usage = {u["name"]["value"]: u for u in az("cognitiveservices", "usage", "list", "-l", REGION)}
    ok = True
    for name, version, cap in DEPLOYMENTS:
        offer = [m["model"] for m in models if m["model"]["name"] == name and m["model"]["version"] == version
                 and any(s["name"] == "GlobalStandard" for s in m["model"].get("skus", []))]
        u = usage.get(f"OpenAI.GlobalStandard.{name}")
        need = 0 if name in have else cap
        free = u["limit"] - u["currentValue"] if u else 0
        line = (f"{name} {version}: {offer[0].get('lifecycleStatus', '?') if offer else 'NOT OFFERED'} as "
                f"GlobalStandard in {REGION}; quota {u['currentValue']:g} of {u['limit']:g} used" if u else
                f"{name} {version}: {'offered' if offer else 'NOT OFFERED'}; no quota row")
        state = "kept" if name in have else ("OK" if offer and free >= need else "STOP")
        print(f"  {line}; needs {need} -> {state}")
        ok &= state != "STOP"
    print("PREFLIGHT=" + ("PASS" if ok else "FAIL"))
    return ok


def up() -> None:
    if not preflight():
        raise SystemExit("UP=STOP: a model is not offered or the quota is short (lines above); "
                         "pick another region with GPTLIVE_REGION or free the quota")
    if not az("group", "exists", "-n", RG):
        az("group", "create", "-n", RG, "-l", REGION)
        print("created resource group", RG)
    acc = account()
    if acc is None:
        acc = az("cognitiveservices", "account", "create", "-n", ACCOUNT, "-g", RG, "-l", REGION,
                 "--kind", "AIServices", "--sku", "S0", "--custom-domain", ACCOUNT, "--yes")
        print("created Foundry resource", ACCOUNT)
    else:
        print("kept Foundry resource", ACCOUNT)
    if not acc["properties"].get("disableLocalAuth"):
        az("resource", "update", "--ids", acc["id"], "--set", "properties.disableLocalAuth=true")
        print("turned off key sign-in: the scripts use Microsoft Entra tokens only")
    have = deployments()
    for name, version, cap in DEPLOYMENTS:
        if name in have:
            print("kept deployment", name)
            continue
        az("cognitiveservices", "account", "deployment", "create", "-g", RG, "-n", ACCOUNT,
           "--deployment-name", name, "--model-name", name, "--model-version", version, "--model-format", "OpenAI",
           "--sku-name", "GlobalStandard", "--sku-capacity", str(cap))
        print(f"created deployment {name} ({version}, GlobalStandard, capacity {cap})")
    me, roles = my_roles(acc["id"])
    if roles & DATA_ROLES:
        print("kept your role:", ", ".join(sorted(roles & DATA_ROLES)))
    else:
        az("role", "assignment", "create", "--assignee-object-id", me, "--assignee-principal-type", "User",
           "--role", "Foundry User", "--scope", acc["id"])
        print("gave you the Foundry User role on the resource; it can take a few minutes to apply")
    print("UP=PASS")


def check() -> bool:
    need_env()
    acc = account()
    if acc is None:
        print(f"Foundry resource {ACCOUNT} not found in {RG}\nCHECK=FAIL")
        return False
    ok = bool(acc["properties"].get("disableLocalAuth"))
    print(f"Foundry resource {ACCOUNT}: {acc['location']}, key sign-in {'off' if ok else 'ON'}")
    have = deployments()
    for name, version, _ in DEPLOYMENTS:
        d = have.get(name)
        good = bool(d) and d["properties"]["model"]["version"] == version and \
            d["properties"].get("provisioningState") == "Succeeded"
        ok &= good
        print(f"  deployment {name}: " + (f"{d['properties']['model']['version']}, {d['sku']['name']}, "
                                         f"capacity {d['sku']['capacity']}, {d['properties'].get('provisioningState')}"
                                         if d else "missing"))
    _, roles = my_roles(acc["id"])
    ok &= bool(roles & DATA_ROLES)
    print("  your roles that can call it:", ", ".join(sorted(roles & DATA_ROLES)) or "none")
    print(f"  GPT-Live endpoint: wss://{acc['properties'].get('customSubDomainName')}.openai.azure.com"
          "/openai/v1/live/sessions")
    print("CHECK=" + ("PASS" if ok else "FAIL"))
    return ok


def down() -> None:
    need_env()
    acc = account()
    if az("group", "exists", "-n", RG):
        az("group", "delete", "-n", RG, "--yes")
        print("deleted resource group", RG)
    if acc is not None:
        az("cognitiveservices", "account", "purge", "-l", acc["location"], "-g", RG, "-n", ACCOUNT)
        print("purged Foundry resource", ACCOUNT)
    left = [d for d in az("cognitiveservices", "account", "list-deleted") or [] if d.get("name") == ACCOUNT]
    gone = not az("group", "exists", "-n", RG) and not left
    print("DOWN=" + ("PASS" if gone else "FAIL"))
    if not gone:
        raise SystemExit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "preflight":
        raise SystemExit(0 if preflight() else 1)
    if cmd == "up":
        up()
    elif cmd == "check":
        raise SystemExit(0 if check() else 1)
    elif cmd == "down":
        down()
    else:
        raise SystemExit(__doc__)
