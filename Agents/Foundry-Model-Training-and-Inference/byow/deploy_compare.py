"""Bring your own weights, step 3 on the signed-in machine: deploy the registered model, then
the catalog base on the same Managed Compute template as the control, wait until each answers, and run the repo's
50-row GSM8K check on both (infra/verify.py held_out: system + user turns, temperature 0, reasoning_effort none,
max_tokens 800, 4 at a time). Deployments are left running at the end (HELD): byow/delete_deployments.py deletes them.

  python byow/deploy_compare.py run       state -> mc_state.json, log -> mc_run.log (in runs/byow or BYOW_RUN_DIR)
  python byow/deploy_compare.py status
"""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra"))
import foundry as f  # noqa: E402
import verify as v  # noqa: E402

WORK = Path(os.environ.get("BYOW_RUN_DIR") or Path(__file__).resolve().parents[1] / "runs" / "byow")
WORK.mkdir(parents=True, exist_ok=True)
SUB, RG, ACCT, PROJ = (os.environ[k] for k in ("BYOW_SUBSCRIPTION", "BYOW_RESOURCE_GROUP", "BYOW_ACCOUNT", "BYOW_PROJECT"))
PE = f"https://{ACCT}.services.ai.azure.com/api/projects/{PROJ}"
TEMPLATE = "azureml://registries/azure-huggingface/deploymenttemplates/qwen--qwen3-8-27b--256k-nvidia-h100/labels/latest"
VAL_SHA = "698d6db7a70ab03ededea14236bb55c38295cf61ab477767d2bc7720c7a16b1d"
UNITS = [
    # a deployment sent too soon after registration failed with ByowSnapshotMaterializationFailed and its name stayed
    # busy (HTTP 409) for minutes: run this about 10 minutes after the registration
    {"deployment": os.environ.get("BYOW_DEPLOYMENT", "byow-merged"), "upgrade": "OnceNewDefaultVersionAvailable",
     "model": f"azureai://accounts/{ACCT}/projects/{PROJ}/models/{os.environ['BYOW_MODEL']}/versions/{os.environ.get('BYOW_MODEL_VERSION', '1')}"},
    {"deployment": "base-qwen38-v7", "upgrade": "NoAutoUpgrade",
     "model": "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7"},
]
STATE = WORK / "mc_state.json"
ENDING = re.compile(r"####\s*-?[\d,.]+\s*!!!\s*$")
state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"units": {}}


def save():
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def unit(name):
    return state["units"].setdefault(name, {})


def create(sol, u):
    rec = unit(u["deployment"])
    body = {"sku": {"name": "GlobalManagedCompute", "capacity": 1},
            "properties": {"model": u["model"], "deploymentTemplate": TEMPLATE, "acceleratorType": "H100_80GB",
                           "versionUpgradeOption": u["upgrade"]}}
    for _ in range(10):
        code, hdrs, reply = f.http("PUT", sol.target_url(u["deployment"]), body)
        if code != 409:
            break
        f.log(f"{u['deployment']}: account busy (HTTP 409), retry in 30 s")
        time.sleep(30)
    lower = {k.lower(): val for k, val in (hdrs or {}).items()}
    rec.update(createRequest=body, createHttp=code, createReply=f.brief(reply, 800) if code not in (200, 201, 202) else None,
               createAccepted=f.now() if code in (200, 201, 202) else None,
               asyncOperation=lower.get("azure-asyncoperation") or lower.get("location"))
    save()
    f.log(f"{u['deployment']}: create HTTP {code} {'' if code in (200, 201, 202) else f.brief(reply, 400)}")
    return code in (200, 201, 202)


def wait_ready(sol, u, provision_limit_s=9000, serve_limit_s=1500):
    rec, name, t0, last = unit(u["deployment"]), u["deployment"], time.time(), None
    while time.time() - t0 < provision_limit_s:
        code, _, body = f.http("GET", sol.target_url(name))
        st = f.state_of(body) if code == 200 else f"HTTP {code}"
        if st != last:
            f.log(f"{name}: {st}")
            rec.setdefault("states", []).append([f.now(), st])
            save()
            last = st
        if st in ("Succeeded", "Failed", "Canceled"):
            rec.update(final=st, finalAt=f.now(), provisionSeconds=round(time.time() - t0), record=body)
            if st != "Succeeded" and rec.get("asyncOperation"):
                ocode, _, op = f.http("GET", rec["asyncOperation"])
                rec.setdefault("failures", []).append([f.now(), ocode, op])
                f.log(f"{name}: operation status HTTP {ocode}: {f.brief(op, 1200)}")
            save()
            break
        time.sleep(30)
    if last != "Succeeded":
        return False
    t1 = time.time()
    while time.time() - t1 < serve_limit_s:
        code, reply, secs = f.chat(sol, name, v.QUESTION, max_tokens=60)
        if code == 200:
            rec.update(first200=f.now(), secondsAfterSucceeded=round(time.time() - t1), servedModel=reply.get("model"),
                       probeAnswer=f.answer_text(reply)[:200])
            save()
            f.log(f"{name}: HTTP 200 {round(time.time() - t1)} s after Succeeded, served model {reply.get('model')}")
            return True
        rec.setdefault("probeErrors", []).append([f.now(), code, f.brief(reply, 200)])
        save()
        time.sleep(20)
    f.log(f"{name}: no HTTP 200 within {serve_limit_s} s after Succeeded")
    return False


def evaluate(sol, u, rows):
    name = u["deployment"]
    f.log(f"{name}: 50-row GSM8K check started")
    summary, records = v.held_out(sol, name, rows)
    ok = [r for r in records if r["http"] == 200]
    summary["withTrainedEnding"] = sum(bool(ENDING.search((r.get("output") or "").strip())) for r in ok)
    (WORK / f"eval_{name}.json").write_text(json.dumps({"summary": summary, "records": records}, ensure_ascii=False, indent=1), encoding="utf-8")
    unit(name).update(eval=summary, evalAt=f.now())
    save()
    f.log(f"{name}: {json.dumps(summary)}")


def run():
    f._log_file = WORK / "mc_run.log"
    f.use_subscription(SUB)
    sol = f.Solution(SUB, RG, ACCT, PROJ, "", PE, target=UNITS[0]["deployment"])
    raw = f.dataset_bytes("validation", WORK)
    assert hashlib.sha256(raw).hexdigest() == VAL_SHA, "validation file differs from the repo's pinned bytes"
    rows = [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]
    state.update(started=f.now(), template=TEMPLATE, rows=len(rows), stage="BYOW_CREATE")
    save()
    byow, base = UNITS
    attempts = 6
    for attempt in range(1, attempts + 1):
        if create(sol, byow) and wait_ready(sol, byow):
            break
        state["stage"] = f"BYOW_RETRY_{attempt}"
        save()
        if attempt < attempts:
            f.log(f"{byow['deployment']}: not serving; Learn: integrity processing can still be running after registration, wait and retry: retry in 10 min")
            time.sleep(600)
    else:
        state["stage"] = "BYOW_FAILED"
        save()
        f.log(f"STOP: the BYOW deployment did not serve after {attempts} attempts; nothing else is created")
        return
    state["stage"] = "BYOW_SERVING"
    save()
    base_ok = create(sol, base)
    evaluate(sol, byow, rows)
    if base_ok and wait_ready(sol, base):
        evaluate(sol, base, rows)
    code, items = f.list_all(sol.target_url(collection=True))
    state.update(stage="HELD", heldAt=f.now(), deploymentsNow=[[i["name"], f.state_of(i)] for i in items])
    save()
    f.log("HELD: both deployments stay up; byow/delete_deployments.py deletes them")


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run()
    else:
        print(json.dumps({k: state.get(k) for k in ("started", "stage", "heldAt")}, ensure_ascii=False))
        for n, r in state["units"].items():
            print(n, r.get("final"), r.get("provisionSeconds"), r.get("first200"), json.dumps(r.get("eval")), (r.get("states") or [])[-1:])
