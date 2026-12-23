"""Settings, tokens and REST calls for both services. Standard library only, because perf.py also runs inside a sandbox."""
import http.client
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SETTINGS = HERE / "settings.json" if (HERE / "settings.json").exists() else ROOT / "settings.json"
# token audiences: the Foundry data plane, the ACA Sandboxes data plane, an ACA port that asks for Entra ID
HOSTED, ACA, ACA_PORT = "https://ai.azure.com", "https://dynamicsessions.io", "https://auth.adcproxy.io"
local, tokens, lock = threading.local(), {}, threading.Lock()


def settings() -> dict:
    if not SETTINGS.exists():
        raise SystemExit("settings.json is missing: run python scripts/setup.py first")
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def az(*args: str, check: bool = True):
    """One Azure CLI command, answer as JSON."""
    r = subprocess.run([shutil.which("az") or "az", *args, "-o", "json"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode and check:
        raise SystemExit(f"az {' '.join(args[:4])} failed: {r.stderr.strip()[-900:]}")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def token(resource: str) -> str:
    """The managed identity inside a sandbox, the Azure CLI sign-in on your PC."""
    with lock:
        value, until = tokens.get(resource, ("", 0.0))
        if time.time() > until:
            if os.environ.get("IDENTITY_ENDPOINT"):
                q = urllib.request.Request(f"{os.environ['IDENTITY_ENDPOINT']}?resource={resource}&api-version=2019-08-01",
                                           headers={"X-IDENTITY-HEADER": os.environ["IDENTITY_HEADER"]})
                value = json.load(urllib.request.urlopen(q, timeout=60))["access_token"]
            else:
                value = az("account", "get-access-token", "--resource", resource)["accessToken"]
            tokens[resource] = (value, time.time() + 1800)
        return value


def http_call(method: str, url: str, body=None, headers=None):
    """(status, body, headers) over a connection that stays open per thread and host, as an application would keep it."""
    u = urllib.parse.urlsplit(url)
    pool = local.__dict__.setdefault("pool", {})
    for last in (False, True):
        c = pool.get(u.netloc) or pool.setdefault(u.netloc, http.client.HTTPSConnection(u.netloc, timeout=240))
        try:
            c.request(method, f"{u.path}?{u.query}" if u.query else u.path, body, headers or {})
            r = c.getresponse()
            return r.status, r.read(), {k.lower(): v for k, v in r.getheaders()}
        except (http.client.HTTPException, OSError):
            c.close()
            pool.pop(u.netloc, None)
            if last:
                raise


def _rest(method, url, resource, version, body, raw, headers):
    h = {"Authorization": f"Bearer {token(resource)}", "Content-Type": "application/json", **(headers or {})}
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None if method == "GET" else b""
    return http_call(method, f"{url}{'&' if '?' in url else '?'}api-version={version}", data, h)


def hosted(method: str, path: str, body=None, raw=None, headers=None):
    """Foundry Agent Service. path starts with the agent name; the header opts in to the preview of session compute."""
    return _rest(method, f"{settings()['project']}/agents/{path}", HOSTED, "v1", body, raw, {"Foundry-Features": "SessionCompute=V1Preview", **(headers or {})})


def aca(method: str, path: str, body=None, raw=None, headers=None):
    """ACA Sandboxes data plane. path is relative to the sandbox group."""
    return _rest(method, f"{settings()['group']}/{path}", ACA, "2026-09-01-preview", body, raw, headers)


def ok(answer):
    if not 200 <= answer[0] < 300:
        raise RuntimeError(f"HTTP {answer[0]} {answer[1][:900].decode('utf-8', 'replace')}")
    return answer


def js(answer):
    body = ok(answer)[1]
    return json.loads(body) if body else None
