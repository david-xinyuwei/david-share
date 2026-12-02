"""Scores the harness turns of the capability tests with three agent evaluators of the azure-ai-evaluation package:
intent resolution, task adherence and tool call accuracy. The judge is the agent model of your Foundry resource, called
with your Microsoft Entra sign-in. tools/caps.ps1 runs it after the tests; the record goes to <state>/caps/evals_<time>.json.

    python tools/evals.py --state <state folder>

A turn's tool calls and results and its final answer are what the evaluators read, together with the task and the
turns before it in the same conversation. A failed score is a result, not an error; the run passes when every turn was
scored by all three evaluators, each score with a reason.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import caps_checks  # noqa: E402
from harness import BASH_DESCRIPTION  # noqa: E402

# the tests whose turns are scored; steering is left out: its record joins three messages into one turn
SCORED = ["models", "subagents", "tools", "compaction", "resume", "toolfail_moved", "toolfail_renamed", "stopped", "faults_429x2", "otel"]
KNOWN = {
    "bash": (BASH_DESCRIPTION, {"command": "The bash command. It runs in your workspace folder."}),
    "orders-get_order": ("Return one order by its id: customer, amount, currency and the stored payment token.", {"order_id": "Order id"}),
    "skill": ("Load the instructions of a skill by its name.", {"skill": "Skill name"}),
    "web_fetch": ("Fetch a web page and return its content as text.", {"url": "Address of the page"}),
}


def args_of(call: dict) -> dict:
    a = call.get("arguments")
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except ValueError:
            a = {"value": a}
    return a if isinstance(a, dict) else {}


def definitions(calls: list[dict]) -> list[dict]:
    out = {}
    for c in calls:
        name = c["name"]
        if name in out:
            continue
        desc, params = KNOWN.get(name, (f"Built-in tool {name} of the Copilot harness.", {k: k for k in args_of(c)}))
        out[name] = {"name": name, "description": desc,
                     "parameters": {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in params.items()},
                                    "required": list(params)}}
    return list(out.values())


def conversation(turn: dict) -> tuple[list[dict], list[dict]]:
    """The turn's tool calls and results of the harness itself (not of sub-agents), then its answer, as agent messages."""
    calls = [c for c in turn.get("tool_calls") or [] if not c.get("agent") and c.get("name") not in (None, "?")]
    msgs = []
    for i, c in enumerate(calls, 1):
        cid = f"call_{i}"
        msgs.append({"role": "assistant", "content": [{"type": "tool_call", "tool_call_id": cid, "name": c["name"], "arguments": args_of(c)}]})
        msgs.append({"role": "tool", "tool_call_id": cid, "content": [{"type": "tool_result", "tool_result": c.get("result") or c.get("error") or ""}]})
    msgs.append({"role": "assistant", "content": [{"type": "text", "text": turn.get("answer") or ""}]})
    return msgs, calls


def items(folder: Path) -> list[dict]:
    latest, out = caps_checks.latest_records(folder), []
    for key in SCORED:
        path, rec = latest.get(key, (None, None))
        if rec is None:
            continue
        history = []
        for t in rec.get("turns") or []:
            if not t.get("errors"):
                msgs, calls = conversation(t)
                query = [{"role": "system", "content": rec.get("instructions") or ""}, *history, {"role": "user", "content": t.get("task") or ""}]
                out.append({"record": path.name, "test": key, "turn": t.get("turn"), "task": t.get("task"), "answer": t.get("answer"),
                            "query": query, "response": msgs, "tools": [c["name"] for c in calls], "tool_definitions": definitions(calls)})
            history += [{"role": "user", "content": t.get("task") or ""}, {"role": "assistant", "content": t.get("answer") or ""}]
    return out


def score(evaluator, key: str, item: dict) -> dict:
    t0 = time.perf_counter()
    try:
        if key == "tool_call_accuracy" and not item["tools"]:
            return {"skipped": "no tool call in this turn"}
        kwargs = {"query": item["query"], "response": item["response"]}
        if item["tool_definitions"]:
            kwargs["tool_definitions"] = item["tool_definitions"]
        r = evaluator(**kwargs)
        return {"score": r.get(key), "result": r.get(f"{key}_result"), "reason": r.get(f"{key}_reason"),
                "threshold": r.get(f"{key}_threshold"), "seconds": round(time.perf_counter() - t0, 2)}
    except Exception as exc:  # the judge's own retries ran out, or it returned no score
        return {"error": f"{type(exc).__name__}: {str(exc)[:400]}", "seconds": round(time.perf_counter() - t0, 2)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state", required=True, help="state folder of the deployment, written by infra/up.ps1")
    ap.add_argument("--workers", type=int, default=6, help="evaluator calls at the same time")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    from azure.ai.evaluation import IntentResolutionEvaluator, TaskAdherenceEvaluator, ToolCallAccuracyEvaluator
    from azure.identity import AzureCliCredential

    # the judge's deployment answers HTTP 429 when the evaluators exceed its tokens per minute; the evaluator retries
    # and logs every retry with a stack trace. A score whose retries ran out is still counted below as an error.
    logging.getLogger("azure.ai.evaluation").setLevel(logging.ERROR)

    state = Path(a.state)
    outputs = json.loads((state / "outputs.json").read_text(encoding="utf-8-sig"))
    credential = AzureCliCredential(tenant_id=outputs.get("tenantId") or "", process_timeout=90)
    judge = {"azure_endpoint": outputs["foundryEndpoint"].rstrip("/"), "azure_deployment": outputs["agentModel"], "api_version": "2024-10-21"}
    evaluators = {"intent_resolution": IntentResolutionEvaluator(judge, credential=credential),
                  "task_adherence": TaskAdherenceEvaluator(judge, credential=credential),
                  "tool_call_accuracy": ToolCallAccuracyEvaluator(judge, credential=credential)}
    todo = items(state / "caps")
    started, t0 = datetime.now(timezone.utc).isoformat(timespec="seconds"), time.perf_counter()
    print(f"{len(todo)} harness turn(s) from {len({i['record'] for i in todo})} record(s), 3 evaluators, judge {outputs['agentModel']}")
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures = {(i, k): pool.submit(score, e, k, item) for i, item in enumerate(todo) for k, e in evaluators.items()}
        for (i, k), f in futures.items():
            todo[i].setdefault("scores", {})[k] = f.result()
    summary = {k: {"pass": 0, "fail": 0, "skipped": 0, "error": 0} for k in evaluators}
    for item in todo:
        for k, s in item["scores"].items():
            bucket = "error" if "error" in s else "skipped" if "skipped" in s else ("pass" if str(s.get("result")).lower() == "pass" else "fail")
            summary[k][bucket] += 1
        print(f"{item['test']:<18} turn {item['turn']}: " + ", ".join(f"{k} {s.get('score', '-')} {s.get('result') or s.get('skipped') or s.get('error')}"
                                                              for k, s in item["scores"].items()))
    errors = [(i["test"], i["turn"], k, s["error"]) for i in todo for k, s in i["scores"].items() if "error" in s]
    scored = [s for i in todo for s in i["scores"].values() if "score" in s]
    row = {"name": "every harness turn was scored by the three evaluators, each score with a reason",
           "status": "PASS" if todo and not errors and all(s.get("reason") for s in scored) else "FAIL",
           "detail": f"{len(todo)} turn(s) from {len({i['record'] for i in todo})} record(s); {len(scored)} score(s) in "
                     f"{round(time.perf_counter() - t0)} s; errors {errors[:3]}"}
    doc = {"about": "Agent evaluators of azure-ai-evaluation on the harness turns of the capability tests, tools/evals.py", "started_utc": started,
           "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "judge": judge, "summary": summary, "checks": [row],
           "status": row["status"], "items": [{k: v for k, v in i.items() if k not in ("query", "response")} | {"messages_scored": len(i["response"])}
                                              for i in todo]}
    out = state / "caps" / f"evals_{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary))
    print(f"{row['status']} {row['name']}: {row['detail']}")
    print(f"EVALS={doc['status']} record={out}")
    return 0 if doc["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
