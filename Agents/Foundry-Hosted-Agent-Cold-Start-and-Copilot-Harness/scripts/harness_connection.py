"""Create the OpenAPI project connection the harness agent needs to call the hosted agent, and grant the role.

Usage: python harness_connection.py <out_dir>
The service rejected BRK240's inline managed_identity auth for a Copilot harness agent (2026-11-28, HTTP 400),
so this follows Learn "Connect OpenAPI tools" (updated 2026-11-26): an OpenAPI connection with
authType ProjectManagedIdentity, audience https://ai.azure.com, and the Foundry Agent Consumer role for the
project's managed identity on the project. Writes connection_result.json.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

EP = os.environ["FOUNDRY_PROJECT_ENDPOINT"].rstrip("/")
# https://<account>.services.ai.azure.com/api/projects/<project>
ACCOUNT = EP.split("//", 1)[1].split(".", 1)[0]
PROJECT = EP.rsplit("/", 1)[1]
SUB_RG = os.environ["AZURE_RESOURCE_GROUP"]
CONNECTION = os.environ.get("HARNESS_CONNECTION_NAME", "deal-economics-mi")
TARGET_AGENT = os.environ.get("HARNESS_TARGET_AGENT", "deal-economics-on")
FOUNDRY_AGENT_CONSUMER = "eed3b665-ab3a-47b6-8f48-c9382fb1dad6"


def az_json(args):
    out = subprocess.run(["az.cmd" if os.name == "nt" else "az", *args, "-o", "json"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def arm(method, path, token, body=None):
    req = urllib.request.Request(f"https://management.azure.com{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    sub = az_json(["account", "show"])["id"]
    token = az_json(["account", "get-access-token", "--resource", "https://management.azure.com"])["accessToken"]
    project_id = (f"/subscriptions/{sub}/resourceGroups/{SUB_RG}/providers/Microsoft.CognitiveServices"
                  f"/accounts/{ACCOUNT}/projects/{PROJECT}")
    result = {"project_id_suffix": project_id.split("/resourceGroups/")[1]}

    st, proj = arm("GET", f"{project_id}?api-version=2025-06-01", token)
    principal = (proj.get("identity") or {}).get("principalId")
    result["project_get"] = st
    result["project_identity_type"] = (proj.get("identity") or {}).get("type")
    result["project_principal_id"] = principal
    if not principal:
        raise SystemExit(f"project has no managed identity: HTTP {st} {json.dumps(proj)[:300]}")

    conn_id = f"{project_id}/connections/{CONNECTION}"
    body = {"properties": {"category": "OpenAPI", "authType": "ProjectManagedIdentity",
                           "target": f"{EP}/agents/{TARGET_AGENT}/endpoint/protocols/openai",
                           "audience": "https://ai.azure.com", "metadata": {"type": "openapi"}}}
    st, conn = arm("PUT", f"{conn_id}?api-version=2025-06-01", token, body)
    result["connection_put"] = st
    result["connection"] = {k: v for k, v in (conn.get("properties") or {}).items() if k != "credentials"}
    result["connection_id_suffix"] = conn_id.split("/resourceGroups/")[1]

    ra_path = f"{project_id}/providers/Microsoft.Authorization/roleAssignments/{uuid.uuid4()}?api-version=2022-04-01"
    st, ra = arm("PUT", ra_path, token, {"properties": {
        "roleDefinitionId": f"/subscriptions/{sub}/providers/Microsoft.Authorization/roleDefinitions/{FOUNDRY_AGENT_CONSUMER}",
        "principalId": principal, "principalType": "ServicePrincipal"}})
    result["role_assignment_put"] = st
    result["role_assignment"] = ra.get("error") or {"role": "Foundry Agent Consumer", "scope": "project"}
    (out / "connection_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    # The tool definition needs the full ID; print it on its own line for the next step.
    print("CONNECTION_ID=" + conn_id)


if __name__ == "__main__":
    main()
