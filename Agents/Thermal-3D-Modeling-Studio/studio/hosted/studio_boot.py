"""Backend entry inside the hosted-agent container: the unchanged studio app (app.py) plus two hosted-only adjustments.

1. Model tokens. app.py signs in with the VM's user-assigned identity (AZURE_CLIENT_ID) or the Azure CLI. Inside a
   Microsoft Foundry hosted agent the caller of the models is the agent's own Microsoft Entra identity, which
   DefaultAzureCredential reaches. Only the credential object is replaced; scope, caching and callers stay as they are.
2. Sign-in. The browser signs in at the web front, and the Foundry gateway forwards no cookie to the agent. The agent
   host (agent_main.py) vouches for the signed-in user with a per-process token on the loopback request; this
   middleware turns that into the session cookie app.py checks, made by app.py's own make_session().

Run as:  python -m uvicorn studio_boot:app --host 127.0.0.1 --port 3005
"""
from __future__ import annotations

import hmac
import os
import re

import app as studio

if os.getenv("STUDIO_HOSTED") == "1":
    from azure.identity import DefaultAzureCredential

    studio.tokens._cred = DefaultAzureCredential(exclude_interactive_browser_credential=True)  # noqa: SLF001
    studio.log.info("hosted mode: model tokens come from DefaultAzureCredential (the agent's Entra identity)")

_RELAY_TOKEN = os.getenv("STUDIO_RELAY_TOKEN", "")
_USER_RE = re.compile(r"^[A-Za-z0-9%._~-]{1,128}$")   # the relay percent-encodes the name: always ASCII, never a "|"


@studio.app.middleware("http")
async def trusted_relay(request, call_next):
    """Loopback requests from agent_main.py carry x-studio-relay; they get a session cookie for the user the front signed in."""
    sent = request.headers.get("x-studio-relay", "")
    if _RELAY_TOKEN and sent and hmac.compare_digest(sent, _RELAY_TOKEN):
        user = request.headers.get("x-studio-user") or ""
        if not _USER_RE.match(user):
            user = "relay"
        role = request.headers.get("x-studio-role") or studio.ROLE_VISITOR
        if role not in (studio.ROLE_OWNER, studio.ROLE_VISITOR):
            role = studio.ROLE_VISITOR
        cookie = f"{studio.COOKIE}={studio.make_session(user, role)}".encode("ascii")
        request.scope["headers"] = [(k, v) for k, v in request.scope["headers"] if k != b"cookie"] + [(b"cookie", cookie)]
    return await call_next(request)


app = studio.app
