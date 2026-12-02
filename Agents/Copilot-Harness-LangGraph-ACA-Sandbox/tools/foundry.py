"""Runs the LangGraph agent on your machine with the Microsoft Copilot harness hosted by Microsoft Foundry: the variant
of setup 1 in which Foundry hosts the harness, with no sandbox of your own.

The graph is agent/graph.py, unchanged. This script passes it two other functions for its harness tools:
- ask_harness(task): one response of a Foundry prompt agent on the Microsoft Copilot harness, in the Foundry conversation
  that belongs to the LangGraph thread. Foundry runs the harness and its file and shell tools in a sandbox per
  conversation that it manages.
- read_file(name): one more response of the same conversation, in which the harness prints the file with its shell
  (cat); the tool returns what the shell printed, not the model's text.

infra/foundry/up.ps1 and infra/foundry/verify.ps1 call this script. tools/foundry.ps1 runs it for you with the Python
environment and the state folder of your deployment:

    ./tools/foundry.ps1 -ResourceGroup <group> ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."

Commands
    create    a version of the harness agent: the harness's model and instructions, no tool of its own, built-in web
              and subagents off
    hello     one response of the harness agent and one model call of the LangGraph agent
    verify    the checks of infra/foundry/verify.ps1: the agent's definition, then a new conversation of two turns
    ask       one turn of the LangGraph agent, which calls the harness agent; --new starts a new conversation
    egress    one question straight to the harness agent: fetch https://example.com with its shell
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))
import checks  # noqa: E402  (standard library only)
from sbx import AUTH_ERROR, BLOCKED_QUESTION, OTHER_URL, QUESTION, TURN2, CachedCredential, agent_model, hello_agent, safe_name, save, utc_now  # noqa: E402

INSTRUCTIONS = """You work for an orchestrating agent that sends you tasks.
- Do the file and shell work in your workspace as the task says, and show what you wrote.
- Use only the values the task gives you: never look up or estimate rates, prices or other data.
Answer in the language of the task."""
BUILT_IN_OFF = ("web", "subagents")  # the harness keeps file read, file write and shell
READ_TASK = ("Print the file {name} that you wrote in your workspace: run exactly one shell command, cat with the file's full path, "
             "and nothing else. Then reply with the single word DONE.")
HARNESS_TYPE = "microsoft_copilot_preview"
TOOLSET_TYPE = "microsoft_copilot_toolset_preview"
STATUS = re.compile(r"(?<!\d)([1-5]\d\d)(?!\d)")
SHELL_TRAILER = re.compile(r"\n?<shellId: \d+ completed with exit code -?\d+>\s*$")  # the harness appends this line to each shell output


# ----------------------------------------------------------------------------------------------- harness responses
def final_text(response: dict) -> str:
    messages = [o for o in response.get("output") or [] if o.get("type") == "message"]
    if not messages:
        return ""
    return "\n".join(c.get("text") or "" for c in messages[-1].get("content") or [] if c.get("type") == "output_text")


def tool_calls_of(response: dict) -> list[dict]:
    """Tool items of a harness response in order; a shell call is joined with its output by call_id."""
    outputs = {o.get("call_id"): o for o in response.get("output") or [] if o.get("type") == "shell_call_output"}
    calls = []
    for o in response.get("output") or []:
        kind = o.get("type")
        if kind == "shell_call":
            out = outputs.get(o.get("call_id")) or {}
            parts = [p for p in out.get("output") or [] if isinstance(p, dict)]
            codes = [(p.get("outcome") or {}).get("exit_code") for p in parts]
            calls.append({"name": "shell", "shell": True, "arguments": {"command": " && ".join((o.get("action") or {}).get("commands") or [])},
                          "result": "\n".join(SHELL_TRAILER.sub("", str(p.get("stdout") or "")) for p in parts),
                          "stderr": "\n".join(str(p.get("stderr") or "") for p in parts), "exit_codes": codes,
                          "success": o.get("status") == "completed" and bool(codes) and all(c == 0 for c in codes)})
        elif kind not in ("message", "reasoning", "shell_call_output", "function_call_output"):
            calls.append({"name": o.get("name") or kind, "type": kind, "shell": False, "status": o.get("status")})
    return calls


def summary_of(response: dict, seconds: float, first_event: float | None, conversation: str) -> dict:
    usage = response.get("usage") or {}
    status = response.get("status")
    return {"conversation": conversation, "response_id": response.get("id"), "status": status,
            "errors": [] if status == "completed" else [f"status {status!r}: {json.dumps(response.get('error'))[:300]}"],
            "agent_reference": response.get("agent_reference"), "model": response.get("model"),
            "turn_seconds": seconds, "first_event_seconds": first_event,
            "usage": {"input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
                      "cached_tokens": (usage.get("input_tokens_details") or {}).get("cached_tokens"),
                      "reasoning_tokens": (usage.get("output_tokens_details") or {}).get("reasoning_tokens")},
            "items": [o.get("type") for o in response.get("output") or []], "tool_calls": tool_calls_of(response),
            "answer": final_text(response)}


class FoundryLink:
    """The two calls the LangGraph agent makes to the harness hosted by Foundry, both in one Foundry conversation."""

    def __init__(self, openai, conversation: str):
        self.openai, self.conversation = openai, conversation
        self.turns: list[dict] = []
        self.reads: list[dict] = []
        self.files: list[dict] = []

    def respond(self, text: str) -> dict:
        """One response of the harness agent in this conversation, streamed; returns its summary and the raw response."""
        sent, t0 = utc_now(), time.perf_counter()
        final, first = None, None
        for ev in self.openai.responses.create(conversation=self.conversation, input=text, stream=True):
            if first is None:
                first = round(time.perf_counter() - t0, 2)
            if ev.type in ("response.completed", "response.failed", "response.incomplete"):
                final = ev.response
        raw = final.model_dump(mode="json") if final is not None else {"status": "no final event"}
        doc = summary_of(raw, round(time.perf_counter() - t0, 2), first, self.conversation)
        doc.update(sent_utc=sent, received_utc=utc_now(), task=text, response=raw)
        return doc

    def ask_harness(self, task: str) -> str:
        doc = self.respond(task)
        self.turns.append(doc)
        if doc["errors"]:
            return f"The harness reported an error: {'; '.join(doc['errors'])}" + (f"\nIts answer: {doc['answer']}" if doc["answer"] else "")
        return doc["answer"]

    def read_file(self, name: str) -> str:
        if not safe_name(name):
            raise ValueError(f"{name!r} is not a plain file name: pass the name only, for example mdf_fx.csv")
        doc = self.respond(READ_TASK.format(name=name))
        self.reads.append(doc)
        shown = [c for c in doc["tool_calls"] if c["shell"] and re.search(r"\bcat\b", c["arguments"]["command"]) and name in c["arguments"]["command"]]
        if doc["errors"] or not shown or not shown[-1]["success"]:
            raise RuntimeError(f"the harness did not print {name} with its shell: "
                               f"{doc['errors'] or [c['arguments'].get('command', c['name']) for c in doc['tool_calls']] or doc['answer'][:200]}")
        text = shown[-1]["result"]
        self.files.append({"name": name, "command": shown[-1]["arguments"]["command"], "bytes": len(text.encode("utf-8")),
                           "lines": [line.strip() for line in text.splitlines() if line.strip()], "response_id": doc["response_id"]})
        return text[:20000]


# ----------------------------------------------------------------------------------------------- checks
def definition_of(version) -> dict:
    """The definition of an agent version as plain data."""
    data = version.as_dict() if hasattr(version, "as_dict") else dict(version)
    return data.get("definition") or {}


def check_definition(definition: dict, model: str) -> list[dict]:
    """The harness agent as deployed: model, the Microsoft Copilot harness, no tool of its own, web and subagents off."""
    tools = definition.get("tools") or []
    toolsets = [t for t in tools if t.get("type") == TOOLSET_TYPE]
    off = sorted(c.get("name") for t in toolsets for c in t.get("configs") or [] if c.get("enabled") is False)
    others = [t.get("type") for t in tools if t.get("type") != TOOLSET_TYPE]
    harness = (definition.get("harness") or {}).get("type")
    return [checks.check("the harness agent runs on the Microsoft Copilot harness with no tool of its own, built-in web and subagents off",
                         definition.get("model") == model and harness == HARNESS_TYPE and not others and off == sorted(BUILT_IN_OFF),
                         f"model {definition.get('model')}, harness {harness}, other tools {others}, built-in tools off {off}")]


def check_turn(record: dict) -> list[dict]:
    """The seven checks of one turn with the default question; checks 3 and 4 differ from tools/checks.py check_agent_turn."""
    c = checks.check
    answer, errors, usage = record.get("answer") or "", record.get("errors") or [], record.get("usage") or {}
    turns, reads = record.get("harness_turns") or [], record.get("harness_reads") or []
    harness_errors = [e for t in turns + reads for e in t.get("errors") or []]
    out = [c("turn completed without an error", bool(answer) and not errors and not harness_errors,
             f"{record.get('turn_seconds')} s; LangGraph: {usage.get('model_calls')} call(s) to {record.get('agent_model')}, "
             f"{usage.get('input_tokens')} input and {usage.get('output_tokens')} output tokens; {len(turns)} harness response(s) for ask_harness, "
             f"{len(reads)} for read_sandbox_file" + (f"; errors: {errors + harness_errors}" if errors or harness_errors else ""))]
    rates, dates = checks.calls_named(record, *checks.RATE_TOOLS), checks.rate_dates(record)
    out.append(c("the LangGraph agent ran its own rate tool on your machine", bool(rates) and all(x.get("success") for x in rates) and bool(dates),
                 f"{', '.join(str(x.get('name')) + ' ' + str(x.get('seconds')) + ' s' for x in rates) or 'no rate tool'}; rate dates {dates}"))
    asks = checks.calls_named(record, "ask_harness")
    served = [t for t in turns if t.get("status") == "completed" and (t.get("agent_reference") or {}).get("name") == record.get("harness_agent")]
    out.append(c("the LangGraph agent called the Copilot harness hosted by Foundry",
                 bool(asks) and all(x.get("success") for x in asks) and len(served) == len(asks) == len(turns),
                 f"{len(asks)} ask_harness call(s) taking {', '.join(str(x.get('seconds')) + ' s' for x in asks) or '-'}; responses of the harness agent "
                 f"{record.get('harness_agent')} taking {', '.join(str(t.get('turn_seconds')) + ' s' for t in turns) or '-'} "
                 f"({sum((t.get('usage') or {}).get('input_tokens') or 0 for t in turns):,} input tokens to {record.get('harness_model')})"))
    files = [f for f in record.get("files_read") or [] if f.get("name") == checks.FILE_NAME]
    header_ok, rows = checks.csv_rows(files[-1].get("lines") if files else None)
    out.append(c("the LangGraph agent read the file back through the harness's shell", header_ok and {"USD", "CNY"} <= set(rows),
                 f"{len(files)} read(s) of {checks.FILE_NAME}; header ok {header_ok}, rows {sorted(rows)}"
                 + (f"; the harness ran {files[-1]['command']!r}" if files else "")))
    printed = [x for t in turns for x in checks.harness_shell_calls(t) if x.get("success") and rows
               and all(f"{cur}," in (x.get("result") or "") and cells[1] in (x.get("result") or "") for cur, cells in rows.items())]
    out.append(c("the harness printed the file with its shell", bool(printed),
                 f"{len(printed)} shell call(s) whose output shows both rows" + (f": {checks.command_of(printed[0])}" if printed else "")))
    pool, missing = checks.numbers_in("\n".join(checks.text_of(x.get("result")) for x in rates if x.get("success"))), []
    for cur, cells in rows.items():
        for label, cell in (("rate", cells[1]), ("amount", cells[2])):
            try:
                if not checks.has_number(float(cell.replace(",", "")), pool):
                    missing.append(f"{cur} {label} {cell}")
            except ValueError:
                missing.append(f"{cur} {label} {cell!r} is not a number")
        if cells[3] not in dates:
            missing.append(f"{cur} date {cells[3]}")
    out.append(c("every rate, amount and date in the file comes from the LangGraph agent's rate tool", bool(rows) and not missing,
                 "all found" if rows and not missing else f"not found: {missing}"))
    out.append(c("answer states the rate date and the source",
                 bool(dates) and any(d in answer for d in dates) and bool(checks.SOURCE.search(answer)), f"dates {dates}"))
    return out


def check_conversation(turn1: dict, turn2: dict) -> list[dict]:
    """Turn 2 asks the harness what it wrote in turn 1: the Foundry conversation and the LangGraph thread both go on."""
    c = checks.check
    h2 = (turn2.get("harness_turns") or [{}])[0]
    usd = checks.converted(turn1, "USD")
    usd_digits = str(int(usd)) if usd is not None else None
    dates = checks.rate_dates(turn1)
    said = (h2.get("answer") or "").replace(",", "")
    other = [x.get("name") for x in turn2.get("tool_calls") or [] if x.get("name") in checks.RATE_TOOLS]
    responses = [r for t in (turn1, turn2) for r in (t.get("harness_turns") or []) + (t.get("harness_reads") or [])]
    conversations = {r.get("conversation") for r in responses}
    return [
        c("turn 2 completed without an error", bool(turn2.get("answer")) and not turn2.get("errors") and bool(turn2.get("harness_turns"))
          and not h2.get("errors"), f"{turn2.get('turn_seconds')} s; tools {[x.get('name') for x in turn2.get('tool_calls') or []]}"),
        c("the LangGraph agent's thread went on, on your machine",
          bool(turn1.get("thread_id")) and turn1.get("thread_id") == turn2.get("thread_id")
          and turn2.get("messages_before") == turn1.get("messages_after") and (turn2.get("messages_before") or 0) > 0,
          f"{turn1.get('messages_after')} message(s) after turn 1, {turn2.get('messages_before')} found before turn 2"),
        c("one Foundry conversation served every harness response of both turns",
          len(responses) >= 2 and len(conversations) == 1 and None not in conversations and turn1.get("conversation") in conversations,
          f"{len(responses)} response(s) in {len(conversations)} conversation(s)"),
        c("in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up",
          bool(turn2.get("harness_turns")) and not h2.get("errors") and not h2.get("tool_calls") and not other,
          f"harness: {h2.get('turn_seconds')} s, output {h2.get('items')}; rate tools of the LangGraph agent in turn 2: {other}"),
        c("the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1",
          bool(usd_digits) and usd_digits in said and any(d in said for d in dates),
          f"USD {usd_digits} and dates {dates} from turn 1; the harness answered {(h2.get('answer') or '')[:160]!r}"),
    ]


# ----------------------------------------------------------------------------------------------- Azure calls
def with_role(what: str, fn):
    """Call fn; while your new role on the Foundry resource has not reached its data plane, wait and try again."""
    for attempt in range(1, 11):
        try:
            return fn()
        except Exception as exc:
            if getattr(exc, "status_code", None) not in (401, 403) and not AUTH_ERROR.search(f"{type(exc).__name__} {exc}"):
                raise
            print(f"   waiting for your role on the Foundry resource to reach {what} ({attempt}/10)", flush=True)
            time.sleep(30)
    raise RuntimeError(f"{what} still refuses your sign-in after 5 minutes")


def agent_turn(openai, outputs: dict, state: Path, credential, question: str, new: bool = False) -> dict:
    """One turn of the LangGraph agent on this machine; its record, also saved in <state>/turns.

    A conversation is one LangGraph thread, kept in <state>/langgraph.sqlite, together with one Foundry conversation of the
    harness agent, whose ID is kept in <state>/conversation.json.
    """
    from graph import build_graph, run_turn
    from langgraph.checkpoint.sqlite import SqliteSaver

    known = state / "conversation.json"
    last = json.loads(known.read_text(encoding="utf-8")) if known.exists() else None
    if last and last.get("harnessAgent") != outputs["harnessAgent"]:
        last = None
    if new or not last:
        conversation, thread = openai.conversations.create().id, str(uuid.uuid4())
        kind = "a new conversation" + (" (--new)" if new else "")
    else:
        conversation, thread, kind = last["conversation"], last["thread_id"], "the conversation continues"
    link = FoundryLink(openai, conversation)
    sent = utc_now()
    with SqliteSaver.from_conn_string(str(state / "langgraph.sqlite")) as saver:
        graph = build_graph(agent_model(outputs, credential), link.ask_harness, link.read_file, checkpointer=saver)
        record = run_turn(graph, question, thread)
    record.update(controller_sent_utc=sent, controller_received_utc=utc_now(), agent_model=outputs["agentModel"],
                  harness_model=outputs["harnessModel"], harness_agent=outputs["harnessAgent"], conversation=conversation, continuity=kind,
                  harness_turns=link.turns, harness_reads=link.reads, files_read=link.files)
    save(known, {"conversation": conversation, "thread_id": thread, "harnessAgent": outputs["harnessAgent"],
                 "answeredUtc": record["controller_received_utc"]})
    save(state / "turns" / f"turn_{datetime.now().strftime('%Y%m%d-%H%M%S')}.json", record)
    return record


def print_turn(doc: dict) -> None:
    usage = doc.get("usage") or {}
    tools = ", ".join(f"{t.get('name')} {t.get('seconds')} s" + ("" if t.get("success") else " (failed)") for t in doc.get("tool_calls") or []) or "none"
    print(f"conversation {doc['thread_id'][:8]}, message {(doc.get('messages_before') or 0) + 1} of the LangGraph thread: {doc['continuity']}")
    print(doc.get("answer") or "")
    for err in doc.get("errors") or []:
        print(f"error: {err}")
    print(f"{doc.get('turn_seconds')} s; LangGraph agent: {usage.get('model_calls')} call(s) to {doc.get('agent_model')}, {usage.get('input_tokens')} input and "
          f"{usage.get('output_tokens')} output tokens; tools: {tools}")
    for label, rows in (("harness response", doc.get("harness_turns") or []), ("file read through the harness's shell", doc.get("harness_reads") or [])):
        for t in rows:
            u = t.get("usage") or {}
            print(f"   {label}: {t.get('turn_seconds')} s, {doc.get('harness_model')}, {u.get('input_tokens')} input tokens "
                  f"({u.get('cached_tokens')} cached); tools {[x.get('name') for x in t.get('tool_calls') or []]}"
                  + (f"; errors {t['errors']}" if t.get("errors") else ""))


def cmd_create(a, outputs, project, state) -> int:
    from azure.ai.projects.models import MicrosoftCopilotHarness, MicrosoftCopilotToolsetConfig, MicrosoftCopilotToolsetPreview, PromptAgentDefinition

    toolset = MicrosoftCopilotToolsetPreview(configs=[MicrosoftCopilotToolsetConfig(name=n, enabled=False) for n in BUILT_IN_OFF])
    definition = PromptAgentDefinition(model=outputs["harnessModel"], instructions=INSTRUCTIONS, tools=[toolset], harness=MicrosoftCopilotHarness())
    version = with_role("the agent service", lambda: project.agents.create_version(agent_name=outputs["harnessAgent"], definition=definition))
    back = definition_of(project.agents.get_version(agent_name=outputs["harnessAgent"], agent_version=version.version))
    save(state / "agent.json", {"name": outputs["harnessAgent"], "version": version.version, "createdUtc": utc_now(), "definition": back})
    row = check_definition(back, outputs["harnessModel"])[0]
    print(f"   harness agent {outputs['harnessAgent']}, version {version.version}: {row['detail']}")
    return 0 if row["status"] == "PASS" else 1


def cmd_hello(a, outputs, openai, state, credential) -> int:
    link = FoundryLink(openai, with_role("the agent endpoint", lambda: openai.conversations.create().id))
    doc = with_role("the agent endpoint", lambda: link.respond("Reply with the single word OK."))
    save(state / "records" / "hello_harness.json", doc)
    u = doc["usage"]
    print(f"   harness hosted by Foundry: answer {doc['answer']!r} in {doc['turn_seconds']} s from {outputs['harnessAgent']} version "
          f"{(doc.get('agent_reference') or {}).get('version')}, {outputs['harnessModel']}, {u['input_tokens']} input tokens"
          + (f"; errors {doc['errors']}" if doc["errors"] else ""))
    if doc["errors"]:
        return 1
    return hello_agent(outputs, state, credential)


def cmd_verify(a, outputs, project, openai, state, credential) -> int:
    rows, records = [], {}

    def add(new: list[dict]) -> None:
        for row in new:
            print(f"{row['status']:4} {row['name']}: {row['detail'][:260]}", flush=True)
        rows.extend(new)

    try:
        agent = project.agents.get(agent_name=outputs["harnessAgent"])
        latest = agent.as_dict().get("versions", {}).get("latest", {})
        records["agent"] = {"version": latest.get("version"), "definition": latest.get("definition") or {}}
        add(check_definition(records["agent"]["definition"], outputs["harnessModel"]))
        print("conversation: turn 1 with the default question, turn 2 asks the harness what it wrote", flush=True)
        turn1 = agent_turn(openai, outputs, state, credential, QUESTION, new=True)
        records["turn1"] = turn1
        add(check_turn(turn1))
        turn2 = agent_turn(openai, outputs, state, credential, TURN2)
        records["turn2"] = turn2
        add(check_conversation(turn1, turn2))
    except Exception as exc:
        add([checks.check("verify ran to the end", False, f"{type(exc).__name__}: {str(exc)[:400]}")])
    status = checks.status_of(rows)
    out_file = Path(a.out) if a.out else state / f"verify-checks-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    save(out_file, {"status": status, "finishedUtc": utc_now(), "checks": rows, "records": records})
    print(f"VERIFY={status} checks={len(rows)} file={out_file}")
    return 0 if status == "PASS" else 1


def cmd_ask(a, outputs, openai, state, credential) -> int:
    if not a.text:
        print("ask needs a question, for example: ask \"Convert EUR 5,000 into JPY at the latest ECB reference rate.\"")
        return 2
    doc = agent_turn(openai, outputs, state, credential, " ".join(a.text), new=a.new)
    print_turn(doc)
    return 1 if (doc.get("errors") or [e for t in doc.get("harness_turns") or [] for e in t.get("errors") or []]) else 0


def cmd_egress(a, outputs, openai, state) -> int:
    link = FoundryLink(openai, openai.conversations.create().id)
    doc = link.respond(BLOCKED_QUESTION)
    shells = [x for x in doc["tool_calls"] if x["shell"]]
    codes = [m.group(1) for x in shells for m in [STATUS.search(x.get("result") or "")] if m]
    save(state / "records" / f"egress_{datetime.now().strftime('%Y%m%d-%H%M%S')}.json", doc)
    print(f"asked the harness hosted by Foundry, in a new conversation: {BLOCKED_QUESTION}")
    for x in shells:
        print(f"   shell: {x['arguments']['command']} -> exit {x['exit_codes']}, printed {(x.get('result') or '').strip()[:80]!r}")
    print(f"   answer: {doc['answer'].strip()[:200]!r}")
    print(f"the harness's shell got HTTP {codes[-1]} from {OTHER_URL}" if codes else f"no status code from {OTHER_URL} in the shell's output")
    return 0 if shells else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["create", "hello", "verify", "ask", "egress"])
    ap.add_argument("text", nargs="*", help="the question of ask")
    ap.add_argument("--state", required=True, help="state folder of the deployment, written by infra/foundry/up.ps1")
    ap.add_argument("--new", action="store_true", help="ask: start a new conversation")
    ap.add_argument("--out", help="verify: file for the checks")
    a = ap.parse_intermixed_args()
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    state = Path(a.state)
    outputs_file = state / "outputs.json"
    if not outputs_file.exists():
        print(f"{outputs_file} not found: run ./infra/foundry/up.ps1 -ResourceGroup <group> first")
        return 2
    outputs = json.loads(outputs_file.read_text(encoding="utf-8-sig"))

    from azure.ai.projects import AIProjectClient
    from azure.identity import AzureCliCredential

    credential = CachedCredential(AzureCliCredential(tenant_id=outputs.get("tenantId") or "", process_timeout=90))
    project = AIProjectClient(endpoint=outputs["projectEndpoint"], credential=credential, allow_preview=True)
    try:
        if a.cmd == "create":
            return cmd_create(a, outputs, project, state)
        openai = project.get_openai_client(agent_name=outputs["harnessAgent"])
        if a.cmd == "hello":
            return cmd_hello(a, outputs, openai, state, credential)
        if a.cmd == "verify":
            return cmd_verify(a, outputs, project, openai, state, credential)
        if a.cmd == "ask":
            return cmd_ask(a, outputs, openai, state, credential)
        return cmd_egress(a, outputs, openai, state)
    except Exception as exc:  # one line instead of a page of traceback
        print(f"ERROR {a.cmd}: {type(exc).__name__}: {str(exc)[:500]}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
