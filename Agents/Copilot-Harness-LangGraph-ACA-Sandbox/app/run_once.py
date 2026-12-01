"""One question to the harness inside the sandbox, then exit.

    python run_once.py ping
    python run_once.py hello --foundry https://<resource>.openai.azure.com
    python run_once.py run   --foundry https://<resource>.openai.azure.com --out /root/out
    python run_once.py ask   --foundry https://<resource>.openai.azure.com --out /root/out --question "..." [--approve-all]

ping   starts the Copilot runtime and pings it. The first start downloads the runtime, so it runs before egress is locked.
hello  one model call without a tool: the managed identity, its role on the Foundry resource and the path to the model.
run    the default question, with the eight checks of checks.check_run.
ask    any question. --approve-all approves every permission request; infra/verify.ps1 -Full uses it to show that the
       sandbox's egress policy still refuses a request once the harness's own permission rules let the command through.

The last line is RUN=PASS or RUN=FAIL. With --out the record goes to <out>/run_<mode>_<UTC time>.json.
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.metadata
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import checks
import harness

QUESTION = ("Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates "
            "from FX Desk and convert the amount into USD and CNY. Then write mdf_fx.csv in the workspace with the "
            "columns currency,rate,amount,rate_date, print the file with the shell, and tell me the rate date and "
            "the source.")
HELLO = "Reply with the single word OK. Do not call any tool."


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["ping", "hello", "run", "ask"])
    ap.add_argument("--foundry", help="https://<resource>.openai.azure.com")
    ap.add_argument("--harness-model", default="gpt-5.5", help="deployment the harness calls")
    ap.add_argument("--agent-model", default="gpt-4.1-mini", help="deployment the LangGraph agent calls")
    ap.add_argument("--question", help="the question of ask")
    ap.add_argument("--out", help="folder for the record")
    ap.add_argument("--timeout", type=float, default=420.0, help="seconds to wait for the turn")
    ap.add_argument("--approve-all", action="store_true", help="approve every permission request (test only)")
    a = ap.parse_args()

    if a.mode == "ping":
        started = time.time()
        message = await harness.ping()
        print(f"PING=OK sdk={importlib.metadata.version('microsoft-copilot-sdk')} message={message!r} in {time.time() - started:.1f} s")
        return 0
    if not a.foundry:
        ap.error("--foundry is required")
    if a.mode == "ask" and not a.question:
        ap.error("ask needs --question")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    workspace = harness.BASE / f"ws_{stamp}"
    h = harness.Harness(a.foundry, workspace=workspace, harness_model=a.harness_model, agent_model=a.agent_model,
                        approve_all=a.approve_all, timeout=a.timeout)
    question = {"hello": HELLO, "run": QUESTION}.get(a.mode) or a.question
    try:
        await h.start()
        try:
            turn = await h.turn(question)
        finally:
            await h.close()
    except Exception as exc:  # no session: say why in one line
        print(f"ERROR {type(exc).__name__}: {str(exc)[:600]}")
        print("RUN=FAIL")
        return 1

    record = {"script": "app/run_once.py", "mode": a.mode, "started_utc": stamp, **h.info, **turn}
    if a.mode == "run":
        csv_file = workspace / "mdf_fx.csv"
        if csv_file.exists():
            lines = [line.strip() for line in csv_file.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
            record["file"] = {"path": str(csv_file), "lines": lines}
        record["checks"] = checks.check_run(record)
    else:
        usage = record["usage"]
        record["checks"] = [checks.check(
            "turn completed without an error", bool(record["answer"]) and not record["errors"],
            f"{record['turn_seconds']} s, {usage['model_calls']} model call(s), {usage['input_tokens']} input and "
            f"{usage['output_tokens']} output tokens" + (f"; errors: {record['errors']}" if record["errors"] else ""))]
    record["status"] = checks.status_of(record["checks"])

    where = ""
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        file = out / f"run_{a.mode}_{stamp}.json"
        file.write_text(json.dumps(record, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8", newline="\n")
        where = f" record={file}"
    for c in record["checks"]:
        print(f"{c['status']:4} {c['name']}: {c['detail'][:300]}")
    print(f"tools: {[(c['name'], c.get('success'), c.get('seconds')) for c in record['tool_calls']]}")
    print(f"permissions: {[(p['kind'], p['decision']) for p in record['permissions']]}")
    print(f"answer: {record['answer'][:500]!r}")
    print(f"RUN={record['status']}{where}")
    return 0 if record["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
