"""Can the LoRA adapter trained outside Foundry (registered unmerged with byow/register.py) be served as
an adapter, without merging?

Creates a LoRA-enabled target deployment of the catalog base model version 7 (template lora-256k-nvidia-2xh100,
2 x H100), attaches the external adapter as an adapter deployment, and if it serves, runs the repo's 50-row check on the
adapter and on the target's base model. Both deployments are deleted at the end, also after a failure.

  python byow/try_unmerged_adapter.py      state -> lora_state.json, log -> lora_run.log (in runs/byow or BYOW_RUN_DIR)
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra"))
import down  # noqa: E402
import foundry as f  # noqa: E402
import verify as v  # noqa: E402

WORK = Path(os.environ.get("BYOW_RUN_DIR") or Path(__file__).resolve().parents[1] / "runs" / "byow")
WORK.mkdir(parents=True, exist_ok=True)
SUB, RG, ACCT, PROJ = (os.environ[k] for k in ("BYOW_SUBSCRIPTION", "BYOW_RESOURCE_GROUP", "BYOW_ACCOUNT", "BYOW_PROJECT"))
PE = f"https://{ACCT}.services.ai.azure.com/api/projects/{PROJ}"
BASE = "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7"
ADAPTER = f"azureai://accounts/{ACCT}/projects/{PROJ}/models/{os.environ['BYOW_ADAPTER_MODEL']}/versions/{os.environ.get('BYOW_ADAPTER_VERSION', '1')}"
TARGET, ADAPTER_DEP = "extlora-lora-target", "extlora-lora-target-ext"
VAL_SHA = "698d6db7a70ab03ededea14236bb55c38295cf61ab477767d2bc7720c7a16b1d"
STATE = WORK / "lora_state.json"
state = {"units": {}}


def save():
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def put_retry(url, body):
    for _ in range(20):  # the account accepts one write at a time
        code, hdrs, reply = f.http("PUT", url, body)
        if code != 409:
            return code, hdrs, reply
        time.sleep(30)
    return code, hdrs, reply


def wait_state(url, name, limit_s):
    t0, last, body = time.time(), None, None
    while time.time() - t0 < limit_s:
        code, _, body = f.http("GET", url)
        st = f.state_of(body) if code == 200 else f"HTTP {code}"
        if st != last:
            f.log(f"{name}: {st}")
            state["units"].setdefault(name, {}).setdefault("states", []).append([f.now(), st])
            save()
            last = st
        if st in ("Succeeded", "Failed", "Canceled"):
            break
        time.sleep(20)
    state["units"].setdefault(name, {}).update(final=last, finalAt=f.now(), seconds=round(time.time() - t0), record=body)
    save()
    return last


def first_200(sol, name, limit_s=1500):
    t0 = time.time()
    while time.time() - t0 < limit_s:
        code, reply, _ = f.chat(sol, name, v.QUESTION, max_tokens=60)
        if code == 200:
            state["units"][name].update(first200=f.now(), secondsAfterSucceeded=round(time.time() - t0),
                                        servedModel=reply.get("model"), probeAnswer=f.answer_text(reply)[:200])
            save()
            f.log(f"{name}: HTTP 200 {round(time.time() - t0)} s after Succeeded, served model {reply.get('model')}")
            return True
        state["units"][name].setdefault("probeErrors", []).append([f.now(), code, f.brief(reply, 300)])
        save()
        time.sleep(20)
    f.log(f"{name}: no HTTP 200 within {limit_s} s after Succeeded")
    return False


def evaluate(sol, name, rows):
    f.log(f"{name}: 50-row GSM8K check started")
    summary, records = v.held_out(sol, name, rows)
    (WORK / f"eval_{name}.json").write_text(json.dumps({"summary": summary, "records": records}, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    state["units"][name].update(eval=summary, evalAt=f.now())
    save()
    f.log(f"{name}: {json.dumps(summary)}")


def run(sol, rows):
    body = {"sku": {"name": "GlobalManagedCompute", "capacity": 1},
            "properties": {"model": BASE, "deploymentTemplate": f.LORA_TEMPLATE, "acceleratorType": f.ACCELERATOR,
                           "versionUpgradeOption": "NoAutoUpgrade"}}
    code, _, reply = put_retry(sol.target_url(TARGET), body)
    state["units"][TARGET] = {"createRequest": body, "createHttp": code, "createAccepted": f.now() if code in (200, 201, 202) else None,
                              "createReply": None if code in (200, 201, 202) else reply}
    save()
    f.log(f"{TARGET}: create HTTP {code} {'' if code in (200, 201, 202) else f.brief(reply, 600)}")
    if code not in (200, 201, 202):
        state["outcome"] = "TARGET_REJECTED"
        return
    if wait_state(sol.target_url(TARGET), TARGET, 90 * 60) != "Succeeded" or not first_200(sol, TARGET):
        state["outcome"] = "TARGET_NOT_SERVING"
        return
    request = {"properties": {"sourceModelId": ADAPTER, "targetDeploymentName": TARGET}}
    code, _, reply = put_retry(sol.adapter_url(ADAPTER_DEP), request)
    state["units"][ADAPTER_DEP] = {"createRequest": request, "createHttp": code, "createAt": f.now(),
                                   "createReply": reply if isinstance(reply, (dict, list)) else f.brief(reply, 2000)}
    save()
    f.log(f"{ADAPTER_DEP}: create HTTP {code} {f.brief(reply, 800) if code not in (200, 201, 202) else ''}")
    if code not in (200, 201, 202):
        state["outcome"] = "ADAPTER_REFUSED"
        return
    if wait_state(sol.adapter_url(ADAPTER_DEP), ADAPTER_DEP, 30 * 60) != "Succeeded":
        state["outcome"] = "ADAPTER_NOT_SUCCEEDED"
        return
    if not first_200(sol, ADAPTER_DEP, 900):
        state["outcome"] = "ADAPTER_NOT_SERVING"
        return
    evaluate(sol, ADAPTER_DEP, rows)
    evaluate(sol, TARGET, rows)
    state["outcome"] = "ADAPTER_SERVES"


def main():
    f._log_file = WORK / "lora_run.log"
    f.use_subscription(SUB)
    sol = f.Solution(SUB, RG, ACCT, PROJ, "", PE, target=TARGET)
    raw = f.dataset_bytes("validation", WORK)
    assert hashlib.sha256(raw).hexdigest() == VAL_SHA, "validation file differs from the repo's pinned bytes"
    rows = [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]
    state.update(started=f.now(), template=f.LORA_TEMPLATE, base=BASE, adapter=ADAPTER)
    save()
    try:
        run(sol, rows)
    except Exception as e:  # noqa: BLE001 - record and still delete
        state["outcome"] = f"ERROR {type(e).__name__}: {e}"
        f.log(state["outcome"])
    finally:
        save()
        f.log(f"OUTCOME {state.get('outcome')}; deleting the test deployments")
        gone = {}
        code, _, _ = f.http("GET", sol.adapter_url(ADAPTER_DEP))
        if code != 404:
            gone[ADAPTER_DEP] = down.delete_and_wait(sol.adapter_url(ADAPTER_DEP), f"adapter deployment {ADAPTER_DEP}", 40)
        gone[TARGET] = down.delete_and_wait(sol.target_url(TARGET), f"managed compute deployment {TARGET}", 120)
        code, items = f.list_all(sol.target_url(collection=True))
        state.update(cleanup=gone, cleanupAt=f.now(), deploymentsNow=[[i["name"], f.state_of(i)] for i in items] if code == 200 else code)
        save()
        f.log(f"CLEANUP {'PASS' if all(gone.values()) else 'FAIL'}: {json.dumps(gone)}; left {state['deploymentsNow']}")


if __name__ == "__main__":
    main()
