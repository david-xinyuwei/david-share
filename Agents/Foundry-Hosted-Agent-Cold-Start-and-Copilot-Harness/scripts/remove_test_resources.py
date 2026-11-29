"""List, and with --delete remove, what the steps of this repository created in your Foundry project.

Usage: python scripts/remove_test_resources.py            list only (default)
       python scripts/remove_test_resources.py --delete   delete the agents, skills, connection and role assignment
Needs FOUNDRY_PROJECT_ENDPOINT, AZURE_RESOURCE_GROUP and an az login with rights to delete them.
The model deployment and the project itself are not touched.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import AzureCliCredential

EP = os.environ["FOUNDRY_PROJECT_ENDPOINT"].rstrip("/")
ACCOUNT = EP.split("//", 1)[1].split(".", 1)[0]
PROJECT = EP.rsplit("/", 1)[1]
RG = os.environ["AZURE_RESOURCE_GROUP"]
REPO = Path(__file__).resolve().parents[1]
CONNECTION = os.environ.get("HARNESS_CONNECTION_NAME", "deal-economics-mi")
SKILLS = ["pricing-policy", "counterproposal"]
FOUNDRY_AGENT_CONSUMER = "eed3b665-ab3a-47b6-8f48-c9382fb1dad6"


def az_json(args):
    return json.loads(subprocess.run(["az.cmd" if os.name == "nt" else "az", *args, "-o", "json"],
                                     capture_output=True, text=True, check=True).stdout)


def arm(method, path, token):
    req = urllib.request.Request(f"https://management.azure.com{path}", method=method,
                                 headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    delete = "--delete" in sys.argv
    project = AIProjectClient(endpoint=EP, credential=AzureCliCredential(process_timeout=90), allow_preview=True)
    agents = [s["agent"] for s in json.loads((REPO / "config" / "hosted_agents.json").read_text(encoding="utf-8"))]
    agents.append(os.environ.get("HARNESS_AGENT", "deal-desk-harness"))
    existing = {a.name for a in project.agents.list()}
    for name in agents:
        state = "exists" if name in existing else "not found"
        print(f"agent {name}: {state}")
        if delete and name in existing:
            print("   deleted:", project.agents.delete(agent_name=name, force=True).as_dict())
    skills = {s.name for s in project.beta.skills.list()}
    for name in SKILLS:
        print(f"skill {name}: {'exists' if name in skills else 'not found'}")
        if delete and name in skills:
            print("   deleted:", project.beta.skills.delete(name).as_dict())

    sub = az_json(["account", "show"])["id"]
    token = az_json(["account", "get-access-token", "--resource", "https://management.azure.com"])["accessToken"]
    project_id = (f"/subscriptions/{sub}/resourceGroups/{RG}/providers/Microsoft.CognitiveServices"
                  f"/accounts/{ACCOUNT}/projects/{PROJECT}")
    st, _ = arm("GET", f"{project_id}/connections/{CONNECTION}?api-version=2025-06-01", token)
    print(f"connection {CONNECTION}: {'exists' if st == 200 else f'not found (HTTP {st})'}")
    if delete and st == 200:
        print("   deleted: HTTP", arm("DELETE", f"{project_id}/connections/{CONNECTION}?api-version=2025-06-01", token)[0])
    st, proj = arm("GET", f"{project_id}?api-version=2025-06-01", token)
    principal = (proj.get("identity") or {}).get("principalId")
    st, ras = arm("GET", f"{project_id}/providers/Microsoft.Authorization/roleAssignments?api-version=2022-04-01"
                         f"&$filter=atScope()", token)
    mine = [r for r in ras.get("value", []) if r["properties"]["principalId"] == principal
            and r["properties"]["roleDefinitionId"].endswith(FOUNDRY_AGENT_CONSUMER)
            and r["properties"]["scope"].lower() == project_id.lower()]
    print(f"role assignment Foundry Agent Consumer -> project identity at project scope: {len(mine)}")
    for r in mine:
        if delete:
            print("   deleted: HTTP", arm("DELETE", f"{r['id']}?api-version=2022-04-01", token)[0])
    if not delete:
        print("nothing deleted; run with --delete to remove the items marked 'exists'")


if __name__ == "__main__":
    main()
