"""Can the models that Foundry training registered in a project be downloaded?

For each one, ask Foundry for read credentials to the storage behind it (Get model asset credentials,
POST <project endpoint>/models/<name>/versions/<version>/credentials), first with the address in the model's own
record, then with that address plus a trailing slash and with its container. Read-only: it creates and changes nothing
and starts no compute. A credential that Foundry returns is never printed or saved; only its permissions and expiry are.

  python download/check_download.py --resource-group <name>        the project that infra/up.py created
  python download/check_download.py --project-endpoint <URL>       any project: https://<account>.services.ai.azure.com/api/projects/<project>
  --model <name>   check this model only (repeatable); default: every model whose record says managedBy FineTuning

Result: runs/download/download_check.json in this repository.
"""
import argparse
import json
import sys
import urllib.parse
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "infra"))
import foundry as f  # noqa: E402

PREVIEW = {"Foundry-Features": "Models=V1Preview"}
SAS_KEPT = ("sv", "sp", "sr", "st", "se", "spr")  # what a reader may see of a credential; the signature is dropped
RESULT_FILE = "runs/download/download_check.json"


def address_forms(blob_uri: str) -> list[tuple[str, str]]:
    """The model's storage address as its record gives it, with a trailing slash, and its container."""
    uri = blob_uri.rstrip("/")
    parts = urllib.parse.urlsplit(uri)
    container = f"{parts.scheme}://{parts.netloc}/{parts.path.lstrip('/').split('/', 1)[0]}"
    return [("address in its record", uri), ("same address with a trailing slash", uri + "/"),
            ("container of that address", container)]


def sas_summary(sas_uri: str) -> dict:
    """Permissions, scope and expiry of a SAS URL, without its signature."""
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(sas_uri).query)
    return {k: query[k][0] for k in SAS_KEPT if k in query}


def trained_models(models: list[dict], names: list[str]) -> list[dict]:
    """The models to check: those named, or every model that Foundry training registered (managedBy FineTuning)."""
    if names:
        by_name = {m.get("name"): m for m in models}
        unknown = [n for n in names if n not in by_name]
        if unknown:
            raise f.Stop(f"--model {unknown[0]}: the project has no model with this name. "
                         f"Its models: {', '.join(sorted(n for n in by_name if n)) or 'none'}")
        return [by_name[n] for n in names]
    chosen = sorted((m for m in models if m.get("managedBy") == "FineTuning"), key=lambda m: m.get("name") or "")
    if not chosen:
        raise f.Stop("The project has no model registered by Foundry training. Train an adapter first (step 3).")
    return chosen


def downloadable(record: dict) -> bool:
    """True when one form of the address got credentials that allow reading."""
    return any(a["http"] == 200 and "r" in a.get("sas", {}).get("sp", "") for a in record["attempts"])


def check(project_endpoint: str, model: dict) -> dict:
    """Ask for read credentials with each form of the model's storage address; record the answers."""
    record = {"name": model.get("name"), "version": model.get("version"), "weightType": model.get("weightType"),
              "managedBy": model.get("managedBy"), "systemManaged": model.get("systemManaged"),
              "createdAt": (model.get("systemData") or {}).get("createdAt"),
              "baseModel": (model.get("derivedModelInformation") or {}).get("baseModel"), "attempts": []}
    if not model.get("blobUri"):
        raise f.Stop(f"{record['name']}: the model's record has no storage address (blobUri)")
    url = f"{project_endpoint}/models/{record['name']}/versions/{record['version']}/credentials?api-version=v1"
    for label, address in address_forms(model["blobUri"]):
        code, headers, body = f.http("POST", url, {"blobUri": address}, audience=f.AI_AUDIENCE, headers=PREVIEW)
        attempt = {"form": label, "http": code}
        if code == 200 and isinstance(body, dict):
            attempt["sas"] = sas_summary(((body.get("blobReference") or {}).get("credential") or {}).get("sasUri", ""))
        else:
            error = (body.get("error") or {}) if isinstance(body, dict) else {}
            attempt["errorCode"] = error.get("code") or headers.get("x-ms-error-code")
            attempt["message"] = error.get("message") or f.brief(body, 300)
        record["attempts"].append(attempt)
    record["canBeDownloaded"] = downloadable(record)
    return record


def main() -> int:
    p = argparse.ArgumentParser(description="Check whether the models that Foundry training registered can be downloaded.")
    where = p.add_mutually_exclusive_group(required=True)
    where.add_argument("--resource-group", help="resource group of infra/up.py")
    where.add_argument("--project-endpoint", help="https://<account>.services.ai.azure.com/api/projects/<project>")
    p.add_argument("--subscription", help="name or ID; default: the Azure CLI's current subscription")
    p.add_argument("--model", action="append", default=[], help="model name to check (repeatable)")
    args = p.parse_args()

    account = f.use_subscription(args.subscription)
    sol = (f.require_solution(account["id"], args.resource_group, f.DEFAULT_TARGET) if args.resource_group
           else SimpleNamespace(project_endpoint=args.project_endpoint.rstrip("/")))
    models = f.project_models(sol)
    chosen = trained_models(models, args.model)
    f.log(f"Project {sol.project_endpoint}: {len(models)} model(s), {len(chosen)} to check")

    result = {"started": f.now(), "projectEndpoint": sol.project_endpoint, "modelsInProject": len(models), "models": []}
    for model in chosen:
        f.log(f"{model.get('name')} version {model.get('version')}: weightType {model.get('weightType')}, "
              f"managedBy {model.get('managedBy')}, systemManaged {model.get('systemManaged')}")
        record = check(sol.project_endpoint, model)
        for a in record["attempts"]:
            if a["http"] == 200:
                f.log(f"  credentials for the {a['form']}: granted with HTTP 200, permissions '{a['sas'].get('sp')}', "
                      f"valid until '{a['sas'].get('se')}'")
            else:
                f.log(f"  credentials for the {a['form']}: refused with HTTP {a['http']} '{a['errorCode']}': '{a['message']}'")
        f.log(f"  {record['name']}: " + ("can be downloaded" if record["canBeDownloaded"] else
                                         "cannot be downloaded: no form of its address got read credentials"))
        result["models"].append(record)
    result["finished"] = f.now()
    path = REPO / RESULT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    yes = sum(1 for r in result["models"] if r["canBeDownloaded"])
    print(f"\nRESULT: {yes} of {len(chosen)} model(s) can be downloaded   details: {RESULT_FILE}")
    return 0


if __name__ == "__main__":
    f.main_guard(main)
