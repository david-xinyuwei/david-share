"""Bring your own weights, step 2 on the signed-in machine (AzureCliCredential: sign in with az login first).

The three calls of azure-ai-projects 2.12.1 BetaModelsOperations.create, split so that the upload runs on the VM that holds
the weights (no sign-in on the VM):
  start  <name> <version>                          pending_upload; SAS URI -> private file outside the project, blob URI -> state
  commit <name> <version> <weight_type> [k=v ...]  pending_create_version (blob URI, weight type, base model), then poll get()
  show   <name> <version>                          get(): artifact profile, validation status and warnings

  python byow/register.py start <model name> 1
"""
import json
import os
import sys
import time
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import LoraConfig, ModelPendingUploadRequest, ModelVersion, PendingUploadType
from azure.ai.projects.operations._patch_models import BetaModelsOperations
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import AzureCliCredential

ENDPOINT = f"https://{os.environ['BYOW_ACCOUNT']}.services.ai.azure.com/api/projects/{os.environ['BYOW_PROJECT']}"
BASE = "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7"
WORK = Path(os.environ.get("BYOW_RUN_DIR") or Path(__file__).resolve().parents[1] / "runs" / "byow")
WORK.mkdir(parents=True, exist_ok=True)
SECRET_DIR = Path(os.environ.get("BYOW_SECRET_DIR") or Path.home() / ".byow")
SECRET_DIR.mkdir(mode=0o700, exist_ok=True)
cmd, name, version = sys.argv[1], sys.argv[2], sys.argv[3]
state_file = WORK / f"register_{name}_v{version}.json"
state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {"name": name, "version": version}
project = AIProjectClient(endpoint=ENDPOINT, credential=AzureCliCredential())


def save():
    state_file.write_text(json.dumps(state, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def record(mv):
    d = mv.as_dict() if hasattr(mv, "as_dict") else dict(mv)
    return {k: v for k, v in d.items() if k != "blobUri"} | {"blobUri_host": str(d.get("blobUri", "")).split("?")[0][:120]}


if cmd == "start":
    pending = project.beta.models.pending_upload(
        name=name, version=version,
        pending_upload_request=ModelPendingUploadRequest(pending_upload_type=PendingUploadType.TEMPORARY_BLOB_REFERENCE))
    sas, blob_uri, pid = BetaModelsOperations._extract_pending_upload_targets(pending)
    (SECRET_DIR / f"sas_{name}_v{version}.txt").write_text(sas, encoding="ascii")
    state.update(started=time.strftime("%Y-%m-%dT%H:%M:%S%z"), blob_uri=blob_uri, pending_upload_id=pid)
    save()
    print(f"PENDING_UPLOAD name={name} version={version} id={pid} blob={blob_uri.split('?')[0]}")
elif cmd == "commit":
    weight_type = sys.argv[4]
    extra = dict(a.split("=", 1) for a in sys.argv[5:])
    lora = None
    if "lora_rank" in extra:
        lora = LoraConfig(rank=int(extra.pop("lora_rank")), alpha=int(extra.pop("lora_alpha")),
                          target_modules=extra.pop("lora_target_modules").split(","), dropout=float(extra.pop("lora_dropout", 0)))
    description = extra.pop("description", None)
    if extra.pop("format", "azd") == "sdk":
        # azure-ai-projects 2.12.1 ModelVersion: top-level baseModel. On 18 Dec 2026 the service stored no base model from it
        # and a deployment answered 400 "does not have base model information".
        body = ModelVersion(blob_uri=state["blob_uri"], weight_type=weight_type, base_model=BASE, lora_config=lora,
                            description=description, tags=extra).as_dict()
    else:
        # Request body of the azd extension azure.ai.models (custom_create.go, RegisterModelRequest).
        body = {"blobUri": state["blob_uri"], "weightType": weight_type, "description": description,
                "derivedModelInformation": {"baseModel": BASE},
                "tags": {"baseArchitecture": BASE.split("/models/")[1].split("/")[0], **extra}}
        if lora:
            body["loraConfig"] = lora.as_dict()
    state["create_body"] = {k: v for k, v in body.items() if k != "blobUri"}
    t0 = time.time()
    project.beta.models.pending_create_version(name=name, version=version, model_version=body)
    state.update(commit_sent=time.strftime("%Y-%m-%dT%H:%M:%S%z"), weight_type=weight_type)
    save()
    while True:
        try:
            mv = project.beta.models.get(name=name, version=version)
            break
        except ResourceNotFoundError:
            if time.time() - t0 > 3600:
                sys.exit("REGISTER_TIMEOUT: version did not appear within 60 minutes")
            time.sleep(15)
    state.update(registered_after_s=round(time.time() - t0, 1), model=record(mv))
    save()
    print("REGISTERED", json.dumps(state["model"], ensure_ascii=False, default=str)[:3000])
elif cmd == "show":
    mv = project.beta.models.get(name=name, version=version)
    state.update(shown=time.strftime("%Y-%m-%dT%H:%M:%S%z"), model=record(mv))
    save()
    print(json.dumps(state["model"], ensure_ascii=False, indent=1, default=str)[:6000])
