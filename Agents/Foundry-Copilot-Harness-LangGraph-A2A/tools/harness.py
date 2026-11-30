"""Create, call and check the Microsoft Copilot harness agent that consults the LangGraph FX Desk over A2A.

  python tools/harness.py create --endpoint <project endpoint> --connection <connection> [--model gpt-5.5] [--agent fx-harness]
  python tools/harness.py ask    --endpoint <project endpoint> [--agent fx-harness] [--question "..."] --out <file.json>
  python tools/harness.py check  --response <file.json> [--app <container app> --resource-group <group>] [--out <file.json>]

Sign-in: the Azure CLI account (az login). The last line each command prints is one JSON object; infra/up.ps1 and
infra/verify.ps1 read it.
"""
from __future__ import annotations

import argparse
import json
import locale
import os
import re
import shutil
import subprocess
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

INSTRUCTIONS = """You are a deal desk assistant.
- For any exchange rate or currency conversion, call the FX Desk agent through its A2A tool. Never estimate or recall rates yourself.
- Quote the rate date and the source exactly as FX Desk returns them.
- When asked for a file, write it in the workspace with your file or shell tools and show its content.
Answer in the language of the user."""

QUESTION = ("Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates "
            "from FX Desk and convert the amount into USD and CNY. Then write mdf_fx.csv in the workspace with the "
            "columns currency,rate,amount,rate_date, print the file with the shell, and tell me the rate date and "
            "the source.")

CSV_HEADER = "currency,rate,amount,rate_date"
SEND_MESSAGE = "___SendMessage"
DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")  # no \b: in "根据2026-11-27" the date follows a word character
NUMBER = re.compile(r"\d+(?:\.\d+)?")
LOG_RECORD = re.compile(r"\bINFO fxdesk a2a_call (\{.*\})\s*$")


# ----------------------------------------------------------------------------------------------- response parsing
def texts(node) -> list[str]:
    """Every "text" value of an A2A message, part list or tool payload, in order."""
    if isinstance(node, dict):
        if isinstance(node.get("text"), str):
            return [node["text"]]
        return [t for v in node.values() for t in texts(v)]
    if isinstance(node, list):
        return [t for v in node for t in texts(v)]
    return []


def _json(value):
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value or "null")
    except (TypeError, json.JSONDecodeError):
        return value


def a2a_calls(response: dict) -> list[dict]:
    """The A2A tool calls of a harness response: the harness lists them as mcp_call items named <connection>___SendMessage."""
    calls = []
    for item in response.get("output") or []:
        if item.get("type") == "mcp_call" and str(item.get("name") or "").endswith(SEND_MESSAGE):
            calls.append({"name": item.get("name"), "status": item.get("status"), "error": item.get("error"),
                          "sent": "\n".join(texts(_json(item.get("arguments")))),
                          "received": "\n".join(texts(_json(item.get("output"))))})
    return calls


def final_text(response: dict) -> str:
    messages = [o for o in response.get("output") or [] if o.get("type") == "message"]
    if not messages:
        return ""
    return "\n".join(c.get("text") or "" for c in messages[-1].get("content") or [] if c.get("type") == "output_text")


def shell_outputs(response: dict) -> list[str]:
    """stdout of each shell call; the harness returns a list of {stdout, stderr, outcome} per call."""
    outs = []
    for o in response.get("output") or []:
        if o.get("type") == "shell_call_output":
            value = o.get("output")
            parts = value if isinstance(value, list) else [{"stdout": value}]
            outs.append("\n".join(str(p.get("stdout") or "") for p in parts if isinstance(p, dict)))
    return outs


def csv_rows(text: str) -> list[dict]:
    """Rows of the currency,rate,amount,rate_date table in a text (a code block or a shell transcript)."""
    lines = [line.strip() for line in text.splitlines()]
    if CSV_HEADER not in lines:
        return []
    rows = []
    for line in lines[lines.index(CSV_HEADER) + 1:]:
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 4 or not parts[0].isalpha():
            break
        rows.append(dict(zip(CSV_HEADER.split(","), parts)))
    return rows


def numbers_in(text: str) -> set[Decimal]:
    """Numbers in a text, with thousands separators removed: "USD 1,314,840.00" gives 1314840.00."""
    return {Decimal(n) for n in NUMBER.findall(re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text))}


def _decimal(value: str) -> Decimal | None:
    try:
        return Decimal(value.replace(",", ""))
    except InvalidOperation:
        return None


def logged_calls(calls: list[dict], records: list[dict]) -> list[dict]:
    """Container log records of these A2A calls: same question and answer (the log keeps the first 500 and 800 characters)."""
    found = []
    for r in records:
        query, answer = str(r.get("query") or "").strip(), str(r.get("answer") or "").strip()
        if query and answer and any(c["sent"].strip().startswith(query) and c["received"].strip().startswith(answer)
                                    for c in calls):
            found.append(r)
    return found


def check_response(response: dict, records: list[dict] | None = None) -> list[dict]:
    """Checks on one harness response for the default question; records are the container's a2a_call log records."""
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    add("harness response completed", response.get("status") == "completed", f"status {response.get('status')!r}")
    calls = a2a_calls(response)
    done = [c for c in calls if c["status"] == "completed" and not c["error"]]
    add("harness called FX Desk through the A2A tool", bool(done),
        f"{len(done)} of {len(calls)} call(s) completed: {', '.join(sorted({c['name'] for c in calls})) or 'none'}")
    received = "\n".join(c["received"] for c in done)
    dates = sorted(set(DATE.findall(received)))
    add("FX Desk answered with a rate date", bool(dates), f"dates in the A2A answer: {dates or 'none'}")

    rows = []
    for source in [final_text(response), *reversed(shell_outputs(response))]:
        rows = csv_rows(source)
        if rows:
            break
    currencies = sorted(r["currency"] for r in rows)
    add("file printed with USD and CNY rows", {"USD", "CNY"} <= set(currencies), f"rows: {currencies or 'none'}")

    known, missing = numbers_in(received), []
    for r in rows:
        for field in ("rate", "amount"):
            value = _decimal(r[field])
            if value is None or value not in known:
                missing.append(f"{r['currency']} {field} {r[field]}")
        if r["rate_date"] not in dates:
            missing.append(f"{r['currency']} rate_date {r['rate_date']}")
    add("every rate, amount and date in the file comes from the A2A answer", bool(rows) and not missing,
        "all found" if rows and not missing else f"not in the A2A answer: {missing or 'no rows'}")

    if records is not None:
        match = logged_calls(done, records)
        add("the container logged the same A2A call", bool(match),
            f"{len(records)} a2a_call record(s) in the log, {len(match)} with the same question and answer"
            + (f"; context id {match[-1].get('context_id')}, {match[-1].get('elapsed_ms')} ms in LangGraph" if match else ""))
    return checks


def log_records(log_text: str) -> list[dict]:
    """The a2a_call records agent/server.py writes to the container console."""
    records = []
    for line in log_text.splitlines():
        m = LOG_RECORD.search(line)
        if m:
            try:
                records.append(json.loads(m.group(1)))
            except json.JSONDecodeError:
                continue
    return records


# ----------------------------------------------------------------------------------------------- Azure calls
def _project(endpoint: str):
    from azure.ai.projects import AIProjectClient
    from azure.identity import AzureCliCredential

    return AIProjectClient(endpoint=endpoint, credential=AzureCliCredential(), allow_preview=True)


def create(a: argparse.Namespace) -> int:
    from azure.ai.projects.models import A2AProtocolVersion, A2ATool, MicrosoftCopilotHarness, PromptAgentDefinition

    project = _project(a.endpoint)
    conn = project.connections.get(a.connection)
    tool = A2ATool(a2a_version=A2AProtocolVersion.V1_0, project_connection_id=conn.id)
    definition = PromptAgentDefinition(model=a.model, instructions=INSTRUCTIONS, tools=[tool], harness=MicrosoftCopilotHarness())
    agent = project.agents.create_version(agent_name=a.agent, definition=definition)
    print(json.dumps({"agent": a.agent, "version": agent.version, "model": a.model, "connection": a.connection,
                      "connectionTarget": conn.target}))
    return 0


def ask(a: argparse.Namespace) -> int:
    openai = _project(a.endpoint).get_openai_client(agent_name=a.agent)
    conversation = openai.conversations.create()
    print(f"conversation {conversation.id}\nquestion: {a.question}", flush=True)
    t0 = time.perf_counter()
    events, final = [], None
    for ev in openai.responses.create(conversation=conversation.id, input=a.question, stream=True):
        t = round(time.perf_counter() - t0, 2)
        row = {"t_s": t, "type": ev.type}
        item = getattr(ev, "item", None)
        if item is not None:
            row.update(item_type=getattr(item, "type", None), item_status=getattr(item, "status", None),
                       item_name=getattr(item, "name", None) or getattr(item, "server_label", None))
        events.append(row)
        if ev.type.endswith(".delta"):
            continue
        print(f"[{t:7.2f} s] {ev.type}" + (f"  {row['item_type']} {row['item_name'] or ''} {row['item_status'] or ''}".rstrip()
                                           if item is not None else ""), flush=True)
        if ev.type in ("response.completed", "response.failed", "response.incomplete"):
            final = ev.response
    total = round(time.perf_counter() - t0, 2)
    response = final.model_dump(mode="json") if final is not None else {}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"question": a.question, "conversation": conversation.id, "total_s": total,
                               "events": events, "response": response}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("answer:\n" + final_text(response))
    print(json.dumps({"status": response.get("status"), "total_s": total, "a2aCalls": len(a2a_calls(response)),
                      "usage": response.get("usage"), "out": str(out)}))
    return 0 if response.get("status") == "completed" else 1


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        # Azure CLI on Windows writes non-ASCII text in the system code page.
        return raw.decode(locale.getpreferredencoding(False), "replace")


def container_log(app: str, group: str, subscription: str | None) -> str:
    az = shutil.which("az")
    if not az:
        raise SystemExit("Azure CLI (az) not found")
    cmd = [az, "containerapp", "logs", "show", "-n", app, "-g", group, "--type", "console", "--tail", "300",
           "--format", "text", "--only-show-errors"] + (["--subscription", subscription] if subscription else [])
    env = {**os.environ, "AZURE_EXTENSION_USE_DYNAMIC_INSTALL": "yes_without_prompt"}
    r = subprocess.run(cmd, capture_output=True, env=env, timeout=300)
    if r.returncode:
        raise SystemExit(f"az containerapp logs show failed: {_decode(r.stderr).strip()[-500:]}")
    return _decode(r.stdout)


def check(a: argparse.Namespace) -> int:
    saved = json.loads(Path(a.response).read_text(encoding="utf-8"))
    response = saved.get("response", saved)
    records = None
    if a.app and a.resource_group:
        for attempt in range(3):
            log = container_log(a.app, a.resource_group, a.subscription)
            records = log_records(log)
            if logged_calls(a2a_calls(response), records) or attempt == 2:
                break
            time.sleep(15)
        Path(a.response).with_suffix(".container-log.txt").write_text(log, encoding="utf-8")
    checks = check_response(response, records)
    for c in checks:
        print(f"{c['status']}  {c['name']}: {c['detail']}")
    status = "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL"
    result = {"status": status, "checks": checks}
    if a.out:
        Path(a.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result))
    return 0 if status == "PASS" else 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create", help="create a version of the harness agent with the A2A tool")
    c.add_argument("--endpoint", required=True, help="Foundry project endpoint")
    c.add_argument("--connection", required=True, help="RemoteA2A connection of the project")
    c.add_argument("--model", default="gpt-5.5")
    c.add_argument("--agent", default="fx-harness")
    q = sub.add_parser("ask", help="ask the harness agent one question and save its response")
    q.add_argument("--endpoint", required=True)
    q.add_argument("--agent", default="fx-harness")
    q.add_argument("--question", default=QUESTION)
    q.add_argument("--out", required=True)
    k = sub.add_parser("check", help="check a saved response (and the container log) for the default question")
    k.add_argument("--response", required=True)
    k.add_argument("--app")
    k.add_argument("--resource-group")
    k.add_argument("--subscription")
    k.add_argument("--out")
    a = p.parse_args(argv)
    return {"create": create, "ask": ask, "check": check}[a.command](a)


if __name__ == "__main__":
    raise SystemExit(main())
