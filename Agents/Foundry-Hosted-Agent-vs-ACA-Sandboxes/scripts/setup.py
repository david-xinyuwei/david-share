"""Create everything the test needs in one resource group and write settings.json. Running it again reuses what exists.

python scripts/setup.py --resource-group rg-hosted-vs-aca --location swedencentral
"""
import argparse
import hashlib
import json
import os
import tempfile
import time

from azure.ai.projects import AIProjectClient
from azure.containerapps.sandbox import AutoSuspendPolicy, LifecyclePolicy, SandboxGroupClient
from azure.core.exceptions import HttpResponseError, ResourceNotFoundError
from azure.identity import AzureCliCredential

from common import ROOT, SETTINGS, az

ACR_PULL, FOUNDRY_USER, SANDBOX_OWNER = "7f951dda-4ed3-4680-a7ca-43fe172d538d", "53ca6127-db72-4b80-b1b0-d745d6d5456d", "c24cf47c-5077-412d-a19c-45202126392c"
PROVIDERS = ("Microsoft.App", "Microsoft.CognitiveServices", "Microsoft.ContainerRegistry", "Microsoft.Insights", "Microsoft.OperationalInsights")
t0 = time.time()


def say(*text):
    print(f"{time.time() - t0:5.0f} s ", *text, flush=True)


def put(resource_id: str, api: str, body: dict) -> dict:
    """Create or update one Azure resource and wait until it is ready."""
    fd, name = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(body, f)
        az("rest", "--method", "put", "--url", f"https://management.azure.com{resource_id}?api-version={api}", "--body", f"@{name}")
    finally:
        os.unlink(name)
    for _ in range(90):
        r = az("rest", "--method", "get", "--url", f"https://management.azure.com{resource_id}?api-version={api}")
        state = r.get("properties", {}).get("provisioningState", "Succeeded")
        if state == "Succeeded":
            return r
        if state in ("Failed", "Canceled"):
            raise SystemExit(f"{resource_id.rsplit('/', 1)[-1]}: {state} {json.dumps(r['properties'])[:600]}")
        time.sleep(5)
    raise SystemExit(f"{resource_id.rsplit('/', 1)[-1]} is not ready after 450 s")


def role(principal: str, kind: str, role_id: str, scope: str):
    az("role", "assignment", "create", "--assignee-object-id", principal, "--assignee-principal-type", kind, "--role", role_id, "--scope", scope)


def patient(what: str, call, seconds: int = 900):
    """A new role assignment takes a while to work: try again as long as the answer is about permission."""
    end = time.time() + seconds
    while True:
        try:
            return call()
        except ResourceNotFoundError:
            raise
        except HttpResponseError as e:
            text = str(e)
            if time.time() > end or not (e.status_code in (401, 403) or any(w in text for w in ("nauthorized", "Forbidden", "denied", "authenticate"))):
                raise SystemExit(f"{what} failed: {text[:900]}") from e
            say(f"{what}: permission is not active yet, next try in 20 s")
            time.sleep(20)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--resource-group", required=True)
    p.add_argument("--location", default="swedencentral")
    p.add_argument("--prefix", default="hva", help="first part of every name this test creates (letters and digits)")
    a = p.parse_args()

    account = az("account", "show")
    sub, tenant = account["id"], account["tenantId"]
    me = az("ad", "signed-in-user", "show")["id"]
    missing = [n for n in PROVIDERS if (az("provider", "show", "-n", n) or {}).get("registrationState") != "Registered"]
    if missing:
        raise SystemExit("register these resource providers first: " + "; ".join(f"az provider register -n {n}" for n in missing))
    unique = hashlib.sha256(f"{sub}/{a.resource_group}".encode()).hexdigest()[:8]
    base = f"/subscriptions/{sub}/resourceGroups/{a.resource_group}/providers"
    registry, foundry, group = f"{a.prefix}{unique}", f"{a.prefix}-{unique}", f"{a.prefix}-sandboxes"
    acr_id = f"{base}/Microsoft.ContainerRegistry/registries/{registry}"
    account_id = f"{base}/Microsoft.CognitiveServices/accounts/{foundry}"
    project_id, group_id = f"{account_id}/projects/compare", f"{base}/Microsoft.App/sandboxGroups/{group}"
    ai_id, law_id = f"{base}/Microsoft.Insights/components/{a.prefix}-insights", f"{base}/Microsoft.OperationalInsights/workspaces/{a.prefix}-logs"
    where = {"location": a.location, "identity": {"type": "SystemAssigned"}}

    az("group", "create", "-n", a.resource_group, "-l", a.location)
    put(acr_id, "2023-07-01", {"location": a.location, "sku": {"name": "Basic"}, "properties": {"adminUserEnabled": False}})
    say("resource group and registry ready")
    put(account_id, "2025-06-01", {**where, "kind": "AIServices", "sku": {"name": "S0"}, "properties": {
        "customSubDomainName": foundry, "allowProjectManagement": True, "publicNetworkAccess": "Enabled", "disableLocalAuth": True}})
    project = put(project_id, "2025-06-01", {**where, "properties": {"displayName": "Hosted agent and ACA sandbox"}})
    put(law_id, "2023-09-01", {"location": a.location, "properties": {"sku": {"name": "PerGB2018"}, "retentionInDays": 30}})
    insights = put(ai_id, "2020-02-02", {"location": a.location, "kind": "web", "properties": {"Application_Type": "web", "WorkspaceResourceId": law_id}})
    put(f"{project_id}/connections/insights", "2025-06-01", {"properties": {
        "category": "AppInsights", "target": ai_id, "authType": "ApiKey", "isSharedToAll": True,
        "credentials": {"key": insights["properties"]["ConnectionString"]}, "metadata": {"ApiType": "Azure", "ResourceId": ai_id}}})
    say("Foundry project ready, traces go to Application Insights")
    sandboxes = put(group_id, "2026-07-01", {**where, "properties": {"enableDetailedMetrics": True}})
    say("sandbox group ready")
    for principal, kind, role_id, scope in (
            (me, "User", FOUNDRY_USER, account_id), (me, "User", SANDBOX_OWNER, group_id),
            (project["identity"]["principalId"], "ServicePrincipal", ACR_PULL, acr_id),
            (sandboxes["identity"]["principalId"], "ServicePrincipal", ACR_PULL, acr_id),
            (sandboxes["identity"]["principalId"], "ServicePrincipal", FOUNDRY_USER, account_id),
            (sandboxes["identity"]["principalId"], "ServicePrincipal", SANDBOX_OWNER, group_id)):
        role(principal, kind, role_id, scope)
    say("6 role assignments ready")

    existing = az("acr", "repository", "list", "-n", registry, check=False) or []
    for image in ("worker", "worker_job"):
        if image not in existing:
            az("acr", "build", "-r", registry, "-t", f"{image}:1", str(ROOT / image), "--no-logs")
        say(f"image {image}:1 is in the registry")

    cred = AzureCliCredential(process_timeout=90)
    endpoint, plane = f"https://{foundry}.services.ai.azure.com/api/projects/compare", f"https://management.{a.location}.azuredevcompute.io"
    agents = AIProjectClient(endpoint=endpoint, credential=cred, allow_preview=True).agents
    names = {k: f"{a.prefix}-{k}" for k in ("plain", "snapshot", "job")}
    for key, name in names.items():
        try:
            patient("reading agents", lambda n=name: agents.get(n))
        except ResourceNotFoundError:
            image = "worker_job" if key == "job" else "worker"
            patient("creating an agent", lambda: agents.create_version(name, {"definition": {
                "kind": "hosted", "container_configuration": {"image": f"{registry}.azurecr.io/{image}:1"}, "cpu": "1", "memory": "2Gi",
                "protocol_versions": [{"protocol": "invocations", "version": "2.0.0"}], "environment_variables": {"PYTHONNOUSERSITE": "1"},
                "session_configuration": {"idle_timeout_seconds": 120 if key == "job" else 900},
                "compute_primitives": {"exec": True, "ports": True}, **({"enable_memory_snapshot": True} if key == "snapshot" else {})}}))
        while (status := str(agents.get_version(name, "1").status).lower().rsplit(".", 1)[-1]) != "active":
            if status == "failed":
                raise SystemExit(f"agent {name} failed: {agents.get_version(name, '1').as_dict()}")
            time.sleep(3)
        say(f"hosted agent {name} is active")

    boxes = SandboxGroupClient(plane, cred, subscription_id=sub, resource_group=a.resource_group, sandbox_group=group)
    disk = next((d for d in patient("reading disk images", lambda: list(boxes.list_disk_images())) if d.name == f"{a.prefix}-worker"), None)
    if disk is None:
        disk = patient("importing the image", lambda: boxes.begin_create_disk_image(
            f"{registry}.azurecr.io/worker:1", name=f"{a.prefix}-worker", managed_identity_client_id="system").result())
    say("the same image is a disk image of the sandbox group")
    warm = next((s for s in boxes.list_snapshots() if (s.labels or {}).get("name") == f"{a.prefix}-warm"), None)
    if warm is None:
        source = boxes.create_sandbox(disk=None, disk_id=disk.id, cpu="1000m", memory="2048Mi", labels={"name": f"{a.prefix}-source"})
        for _ in range(60):
            if source.exec("curl -s -m 2 http://localhost:3000/").stdout.startswith("{"):
                break
            time.sleep(1)
        warm = source.create_snapshot(name=f"{a.prefix}-warm")
        source.delete()
    say("snapshot of a sandbox whose application answers is ready")
    client = next((b for b in boxes.list_sandboxes(labels={"name": f"{a.prefix}-client"})), None)
    if client is None:
        c = boxes.create_sandbox(disk="python-3.12", cpu="2000m", memory="4096Mi", labels={"name": f"{a.prefix}-client"})
        c.set_lifecycle_policy(LifecyclePolicy(auto_suspend=AutoSuspendPolicy(enabled=False)))
        c.stop()
        client = c.get()
    say("client sandbox in the same region is ready and stopped")

    SETTINGS.write_text(json.dumps({
        "subscription": sub, "tenant": tenant, "resourceGroup": a.resource_group, "location": a.location, "prefix": a.prefix, "account": foundry,
        "project": endpoint, "plane": plane, "sandboxGroup": group, "group": f"{plane}{group_id.split('/providers')[0]}/sandboxGroups/{group}",
        "groupIdentity": sandboxes["identity"]["principalId"], "agents": names, "disk": disk.id, "snapshot": warm.id, "client": client.id}, indent=1), encoding="utf-8")
    say(f"DONE, settings are in {SETTINGS.name}")


if __name__ == "__main__":
    main()
