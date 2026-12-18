"""Delete the Managed Compute deployments of byow/deploy_compare.py once it has logged HELD (control evaluated).
Model versions, the account and the resource group stay.

  python byow/delete_deployments.py      waits up to 40 min for HELD; log -> mc_cleanup.log, result -> mc_cleanup.json
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra"))
import down  # noqa: E402
import foundry as f  # noqa: E402

WORK = Path(os.environ.get("BYOW_RUN_DIR") or Path(__file__).resolve().parents[1] / "runs" / "byow")
SUB, RG, ACCT, PROJ = (os.environ[k] for k in ("BYOW_SUBSCRIPTION", "BYOW_RESOURCE_GROUP", "BYOW_ACCOUNT", "BYOW_PROJECT"))
PE = f"https://{ACCT}.services.ai.azure.com/api/projects/{PROJ}"
NAMES = [os.environ.get("BYOW_DEPLOYMENT", "byow-merged"), "base-qwen38-v7"]
RUN_LOG, OUT = WORK / "mc_run.log", WORK / "mc_cleanup.json"

f._log_file = WORK / "mc_cleanup.log"
result = {"started": f.now()}
deadline = time.time() + 40 * 60
while time.time() < deadline:
    text = RUN_LOG.read_text(encoding="utf-8")
    if "HELD:" in text or "STOP:" in text:
        break
    time.sleep(15)
text = RUN_LOG.read_text(encoding="utf-8")
if "HELD:" not in text:
    result.update(outcome="NOT_RUN", reason="mc_run.log has no HELD line: the control evaluation did not finish, nothing deleted")
    f.log(result["reason"])
else:
    f.use_subscription(SUB)
    sol = f.Solution(SUB, RG, ACCT, PROJ, "", PE, target=NAMES[0])
    f.log(f"HELD seen; deleting {NAMES}")
    gone = {n: down.delete_and_wait(sol.target_url(n), f"managed compute deployment {n}") for n in NAMES}
    code, items = f.list_all(sol.target_url(collection=True))
    result.update(outcome="PASS" if all(gone.values()) else "FAIL", gone=gone, finished=f.now(),
                  deploymentsNow=[[i["name"], f.state_of(i)] for i in items] if code == 200 else f"list HTTP {code}")
    f.log(f"cleanup {result['outcome']}: {json.dumps(gone)}; left: {result['deploymentsNow']}")
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
