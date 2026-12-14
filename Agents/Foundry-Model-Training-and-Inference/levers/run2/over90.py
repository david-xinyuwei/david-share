"""Retry of plan A's "output past 90 s" check: the 17:29 attempt (counting to 3000, reasoning off) stopped after
103 tokens, so it never ran past 90 s. One A100 deployment of Qwen3.8-27B v7, a question that makes the model reason
for thousands of tokens, one streamed request (max_tokens 12000) and one not streamed (max_tokens 8000) at the same
time, then delete.   py -3.13 over90.py <run dir>   (billed; deletes abc-x-a100 in `finally`)
"""
import concurrent.futures as cf
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench2 as b2  # noqa: E402

b, f, ct, down = b2.b, b2.f, b2.ct, b2.down
NAME, TEMPLATE, ACC = "abc-x-a100", "qwen--qwen3-8-27b--256k-nvidia-a100", "A100_80GB"
QUESTION = ("How many positive integers n <= 1,000,000 have the property that n and n+1 both have exactly four positive "
            "divisors? Work it out carefully and give the exact count.")
run_dir = Path(sys.argv[1])
run_dir.mkdir(parents=True, exist_ok=True)
f._log_file = run_dir / "run.log"
state = {"started": f.now(), "status": "RUNNING", "deployment": NAME}


def save():
    (run_dir / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


sol = b.solution()
write = b.Writer(run_dir / "requests.jsonl")
url, created = sol.target_url(NAME), False
save()
try:
    models_url, _ = ct.registry()
    version, _ = ct.model_record(models_url, "qwen--qwen3.8-27b", "7")
    request = {"sku": {"name": "GlobalManagedCompute", "capacity": 1},
               "properties": {"model": f"azureml://registries/{ct.REGISTRY}/models/qwen--qwen3.8-27b/versions/{version}",
                              "deploymentTemplate": f"azureml://registries/{ct.REGISTRY}/deploymenttemplates/{TEMPLATE}/labels/latest",
                              "acceleratorType": ACC, "versionUpgradeOption": "NoAutoUpgrade"}}
    code, body = b.put(url, request, NAME)
    if code not in (200, 201, 202):
        raise f.Stop(f"create rejected: HTTP {code} {f.brief(body, 300)}")
    created = True
    state["createAccepted"] = f.now()
    b.log(f"{NAME}: create accepted (HTTP {code}); 1 x A100, 3.95 USD per hour at list price")
    save()
    cap_at = time.time() + 45 * 60
    st = b.wait_state(url, b.PROVISION_MINUTES, cap_at, NAME)
    if st != "Succeeded":
        raise f.Stop(f"provisioning ended {st}")
    state["succeededAt"] = f.now()
    ok, detail = b.first_200(sol, NAME, b.READY_MINUTES, cap_at)
    if not ok:
        raise f.Stop(detail)
    b.log(f"{NAME}: first HTTP 200 after {detail}")
    msgs = [{"role": "user", "content": QUESTION}]

    def streamed():
        r = write("x-a100", b.send(sol, NAME, msgs, 12000, "over90-streamed-reasoning", timeout=600))
        return {k: r.get(k) for k in ("http", "totalSeconds", "firstTokenSeconds", "completionTokens", "tokensPerSecond",
                                      "finishReason", "error", "answerChars", "reasoningChars")}

    def unstreamed():
        code, reply, sec = b2.post(sol, {"model": NAME, "messages": msgs, "max_tokens": 8000, "temperature": 0}, 600)
        ch = b2.message_of(reply)
        rec = {"tag": "over90-unstreamed-reasoning", "http": code, "totalSeconds": sec, "finishReason": ch.get("finish_reason"),
               "completionTokens": ((reply or {}).get("usage") or {}).get("completion_tokens") if isinstance(reply, dict) else None,
               "error": None if code == 200 else f.brief(reply, 500)}
        write("x-a100", rec)
        return rec

    with cf.ThreadPoolExecutor(2) as pool:
        a, c = pool.submit(streamed), pool.submit(unstreamed)
        state["results"] = {"streamed": a.result(), "notStreamed": c.result()}
    r = state["results"]
    b.log(f"{NAME}: streamed HTTP {r['streamed']['http']} after {r['streamed']['totalSeconds']} s, {r['streamed']['completionTokens']} "
          f"tokens, finish {r['streamed']['finishReason']}, error {r['streamed']['error']}; not streamed HTTP {r['notStreamed']['http']} "
          f"after {r['notStreamed']['totalSeconds']} s, finish {r['notStreamed']['finishReason']}, error {r['notStreamed']['error']}")
    state["stage"] = "MEASURED"
except Exception as e:  # noqa: BLE001
    state.update(stage="ERROR", cause=f"{type(e).__name__}: {e}")
    b.log(f"{NAME}: {state['cause']}")
finally:
    if created:
        state["deleteRequested"] = f.now()
        save()
        state["deleted"] = down.delete_and_wait(url, f"managed compute deployment {NAME}")
        state["goneAt"] = f.now() if state["deleted"] else None
    code, _, body = f.http("GET", url)
    state.update(status="DONE", finished=f.now(), readback=f"HTTP {code}")
    save()
    b.log(f"{NAME}: done; read back HTTP {code}")
