"""Settings and HTTP helpers shared by the scripts in this folder.

Every setting comes from an environment variable (README, step 2). Tokens come from the signed-in Azure CLI
(`az account get-access-token`), so no script stores a key; setup_alert_path.py --check reads the Event Grid topic
key once, in memory, to publish its test event. Python 3.10 or later, standard library only.
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request

COST_CONTROL_API = "2026-11-15-preview"  # Learn, "Create cost controls programmatically"
ACCOUNT_API = "2024-10-01"
EVENTGRID_API = "2025-02-15"
SERVICEBUS_API = "2022-10-01-preview"
ARM = "https://management.azure.com"
ARM_RESOURCE = "https://management.azure.com/"
COGNITIVE_RESOURCE = "https://cognitiveservices.azure.com"
SERVICEBUS_RESOURCE = "https://servicebus.azure.net"
HERE = os.path.dirname(os.path.abspath(__file__))
_tokens = {}


def cfg(name, default=None):
    """An environment variable, or `default`; stops with the variable's name when it is required and missing."""
    value = os.environ.get(name, "").strip() or default
    if value is None:
        raise SystemExit(f"Set the environment variable {name} (README, step 2).")
    return value


def out_dir():
    path = os.path.abspath(cfg("OUT_DIR", "out"))
    os.makedirs(path, exist_ok=True)
    return path


def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def stamp():
    return utcnow().strftime("%Y%m%d-%H%M%S")


def save(name, obj):
    path = os.path.join(out_dir(), name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    return path


def append_jsonl(name, obj):
    with open(os.path.join(out_dir(), name), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def token(resource):
    """An access token of the signed-in Azure CLI user, reused for 30 minutes."""
    hit = _tokens.get(resource)
    if hit and time.time() - hit[1] < 1800:
        return hit[0]
    az = shutil.which("az") or shutil.which("az.cmd")
    if not az:
        raise SystemExit("The Azure CLI (az) is not on PATH.")
    p = subprocess.run([az, "account", "get-access-token", "--subscription", cfg("AZURE_SUBSCRIPTION_ID"),
                        "--resource", resource, "--query", "accessToken", "-o", "tsv"], capture_output=True)
    if p.returncode:
        raise SystemExit("az account get-access-token failed: " + p.stderr.decode("utf-8", "replace")[-400:])
    tok = p.stdout.decode().strip()
    _tokens[resource] = (tok, time.time())
    return tok


def http(method, url, resource=None, body=None, headers=None, timeout=180, raw_body=None):
    """Returns (status, parsed body, response headers with lower-case names, elapsed seconds)."""
    h = {"Content-Type": "application/json"}
    if resource:
        h["Authorization"] = f"Bearer {token(resource)}"
    h.update(headers or {})
    data = raw_body if raw_body is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            status, hdrs = r.status, {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        status, hdrs = e.code, {k.lower(): v for k, v in e.headers.items()}
    elapsed = time.perf_counter() - t0
    try:
        parsed = json.loads(raw) if raw.strip() else None
    except ValueError:
        parsed = raw
    return status, parsed, hdrs, elapsed


def arm(method, path, api, body=None, headers=None):
    url = f"{ARM}{path}{'&' if '?' in path else '?'}api-version={api}"
    s, b, h, _ = http(method, url, ARM_RESOURCE, body, headers)
    return s, b, h


def rg_id(group=None):
    return f"/subscriptions/{cfg('AZURE_SUBSCRIPTION_ID')}/resourceGroups/{group or cfg('AZURE_RESOURCE_GROUP')}"


def account_id():
    return f"{rg_id()}/providers/Microsoft.CognitiveServices/accounts/{cfg('FOUNDRY_RESOURCE')}"


def cost_control_id(name=None):
    return f"{account_id()}/costControls/{name or cfg('COST_CONTROL')}"


def account():
    s, b, _ = arm("GET", account_id(), ACCOUNT_API)
    if s != 200:
        raise SystemExit(f"Foundry resource {cfg('FOUNDRY_RESOURCE')}: HTTP {s} {str(b)[:300]}")
    return b


def chat_url():
    a = account()
    sub = a.get("properties", {}).get("customSubDomainName") or cfg("FOUNDRY_RESOURCE")
    return f"https://{sub}.openai.azure.com/openai/v1/chat/completions"


def put_and_wait(path, api, body, label, tries=90):
    """PUT a resource, then GET it every 5 s until its provisioningState is final."""
    s, b, _ = arm("PUT", path, api, body)
    if s not in (200, 201, 202):
        raise SystemExit(f"{label}: PUT HTTP {s} {str(b)[:600]}")
    state = None
    for _ in range(tries):
        s, b, _ = arm("GET", path, api)
        state = (b or {}).get("properties", {}).get("provisioningState") if isinstance(b, dict) else None
        if s == 200 and state in ("Succeeded", "Failed", "Canceled", None):
            break
        time.sleep(5)
    print(f"{label}: {state or 'ready'}", flush=True)
    if state not in ("Succeeded", None):
        raise SystemExit(f"{label} ended {state}")
    return b
