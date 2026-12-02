"""Checks on what a deployment did: one turn of the LangGraph agent with the harness in its process, a conversation
across a stop of the sandbox and a new process, the egress policy, and the two layers that stop a request to another host.
The last part holds the checks of the PC way (tools/pc.py).

Standard library only. tools/sbx.py and tools/pc.py run them, and the offline tests run them on saved records.
"""
from __future__ import annotations

import json
import re

RATE_TOOLS = ("get_reference_rates", "convert_amount")
FILE_NAME = "mdf_fx.csv"
CSV_HEADER = "currency,rate,amount,rate_date"
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
SOURCE = re.compile(r"European Central Bank|ECB|欧洲央行|欧洲中央银行")
DASHES = re.compile("[\u2010-\u2015\u2212\ufe58\ufe63\uff0d]")
NUMBER_SPACE = re.compile(r"(?<=\d)[\u00a0\u2009\u202f](?=\d)")


def check(name: str, ok: bool, detail: str, observed: bool = False) -> dict:
    """observed: the check is reported but does not decide the status (the PC way: what a small model did with the values)."""
    row = {"name": name, "status": "PASS" if ok else "FAIL", "detail": detail}
    if observed:
        row["observed"] = True
    return row


def status_of(checks: list[dict]) -> str:
    required = [c for c in checks if not c.get("observed")]
    return "PASS" if required and all(c["status"] == "PASS" for c in required) else "FAIL"


def plain(text: str) -> str:
    """Text as the checks match it: every Unicode hyphen or dash as '-', no space inside a number. A model on a PC wrote
    the rate date as 2026\u201112\u201101 (U+2011 non-breaking hyphens) and amounts as 1\u202f308\u202f840.00."""
    return NUMBER_SPACE.sub("", DASHES.sub("-", text or ""))


def numbers_in(text: str) -> set[float]:
    found = set()
    for token in NUMBER.findall(text or ""):
        try:
            found.add(float(token.replace(",", "")))
        except ValueError:
            pass
    return found


def has_number(value: float, pool: set[float]) -> bool:
    return any(abs(value - other) <= 1e-6 * max(1.0, abs(value)) for other in pool)


def csv_rows(lines: list[str]) -> tuple[bool, dict[str, list[str]]]:
    """(header is the expected one, rows by currency code) of the file the agent wrote."""
    lines = [line.strip() for line in lines or [] if line.strip()]
    header_ok = bool(lines) and lines[0].replace(" ", "") == CSV_HEADER
    rows = {}
    for line in lines[1:]:
        cells = [c.strip() for c in line.split(",")]
        if len(cells) == 4:
            rows[cells[0].upper()] = cells
    return header_ok, rows


def command_of(call: dict) -> str:
    """The shell command of a tool call or of a sandbox command on one line, at most 120 characters."""
    arguments = call.get("arguments")
    text = arguments.get("command") if isinstance(arguments, dict) else call.get("command") or str(arguments or "")
    return " ".join((text or "").split())[:120]


def text_of(value) -> str:
    """A tool result as text, whether it was saved as text or as data."""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def calls_named(record: dict, *names: str) -> list[dict]:
    return [c for c in record.get("tool_calls") or [] if c.get("name") in names]


def rate_dates(record: dict) -> list[str]:
    """Rate dates the LangGraph agent's rate tools returned in a turn."""
    return sorted({c["result"]["date"] for c in calls_named(record, *RATE_TOOLS)
                   if c.get("success") and isinstance(c.get("result"), dict) and c["result"].get("date")})


def harness_shell_calls(turn: dict) -> list[dict]:
    """Shell calls of a turn of the Foundry-hosted harness (tools/foundry.py), which marks them with "shell"."""
    return [c for c in turn.get("tool_calls") or [] if c.get("shell")]


def execs_of(turns: list[dict]) -> list[dict]:
    """Commands the harness's bash tool sent to the sandbox in these harness turns."""
    return [e for t in turns for e in t.get("sandbox_execs") or []]


def approved_bash(turns: list[dict]) -> list[dict]:
    return [p for t in turns for p in t.get("permissions") or [] if p.get("tool") == "bash" and p.get("decision") == "approve"]


def check_agent_turn(record: dict) -> list[dict]:
    """The nine checks on one turn of the LangGraph agent with the default question (tools/sbx.py verify)."""
    answer, errors, usage = record.get("answer") or "", record.get("errors") or [], record.get("usage") or {}
    turns = record.get("harness_turns") or []
    harness_errors = [e for t in turns for e in t.get("errors") or []]
    out = [check("turn completed without an error", bool(answer) and not errors and not harness_errors,
                 f"{record.get('turn_seconds')} s; LangGraph: {usage.get('model_calls')} call(s) to {record.get('agent_model')}, "
                 f"{usage.get('input_tokens')} input and {usage.get('output_tokens')} output tokens; {len(turns)} harness turn(s)"
                 + (f"; errors: {errors + harness_errors}" if errors or harness_errors else ""))]

    rates = calls_named(record, *RATE_TOOLS)
    dates = rate_dates(record)
    out.append(check("the LangGraph agent ran its own rate tool", bool(rates) and all(c.get("success") for c in rates) and bool(dates),
                     f"{', '.join(str(c.get('name')) + ' ' + str(c.get('seconds')) + ' s' for c in rates) or 'no rate tool'}; rate dates {dates}"))

    asks = calls_named(record, "ask_harness")
    ok_turns = [t for t in turns if not t.get("errors") and (t.get("usage") or {}).get("model_calls")]
    pids = sorted({t.get("pid") for t in turns})
    runtime = (record.get("harness") or {}).get("runtime")
    out.append(check("the LangGraph agent called the Copilot harness in its own process",
                     bool(asks) and all(c.get("success") for c in asks) and len(ok_turns) == len(asks) == len(turns)
                     and runtime == "in-process" and pids == [record.get("pid")],
                     f"{len(asks)} ask_harness call(s) taking {', '.join(str(c.get('seconds')) + ' s' for c in asks) or '-'}; "
                     f"harness runtime {runtime}, process {pids} of the LangGraph agent's process {record.get('pid')}, "
                     f"{sum((t.get('usage') or {}).get('model_calls') or 0 for t in turns)} call(s) to {record.get('harness_model')}"))

    names = sorted({c.get("name") for t in turns for c in t.get("tool_calls") or []})
    execs, approved = execs_of(turns), approved_bash(turns)
    broken = [e for e in execs if e.get("exit_code") is None or e.get("error")]
    out.append(check("the harness used only its bash tool, and every command it ran went to the sandbox",
                     names == ["bash"] and bool(execs) and len(execs) == len(approved) and not broken,
                     f"harness tools {names}; {len(approved)} approved command(s), {len(execs)} sent to the sandbox taking "
                     f"{round(sum(e.get('seconds') or 0 for e in execs), 2)} s in all"
                     + (f"; not run: {[(command_of(e), e.get('error')) for e in broken]}" if broken else "")))

    files = [f for f in record.get("files_read") or [] if f.get("name") == FILE_NAME]
    lines = files[-1].get("lines") if files else None
    header_ok, rows = csv_rows(lines)
    out.append(check("the LangGraph agent read the file back from the sandbox", header_ok and {"USD", "CNY"} <= set(rows),
                     f"{len(files)} read(s) of {FILE_NAME}; header ok {header_ok}, rows {sorted(rows)}"))

    printed = [e for e in execs if e.get("exit_code") == 0 and rows
               and all(f"{currency}," in (e.get("stdout") or "") and cells[1] in (e.get("stdout") or "") for currency, cells in rows.items())]
    out.append(check("the harness printed the file with its shell in the sandbox", bool(printed),
                     f"{len(printed)} command(s) whose output shows both rows" + (f": {command_of(printed[0])}" if printed else "")))

    pool, missing = numbers_in("\n".join(text_of(c.get("result")) for c in rates if c.get("success"))), []
    for currency, cells in rows.items():
        for label, cell in (("rate", cells[1]), ("amount", cells[2])):
            try:
                if not has_number(float(cell.replace(",", "")), pool):
                    missing.append(f"{currency} {label} {cell}")
            except ValueError:
                missing.append(f"{currency} {label} {cell!r} is not a number")
        if cells[3] not in dates:
            missing.append(f"{currency} date {cells[3]}")
    out.append(check("every rate, amount and date in the file comes from the LangGraph agent's rate tool", bool(rows) and not missing,
                     "all found" if rows and not missing else f"not found: {missing}"))
    out.append(check("answer states the rate date and the source",
                     bool(dates) and any(d in plain(answer) for d in dates) and bool(SOURCE.search(answer)), f"dates {dates}"))

    shells = (record.get("runtime_shell_events") or []) + [e for t in turns for e in t.get("runtime_shell_events") or []]
    local = record.get("local_entries")
    out.append(check("no command of the harness ran on your machine, and it left no file there",
                     not shells and local == [],
                     f"{len(shells)} shell event(s) of the Copilot runtime; files in its working folder on your machine: {local}"))
    return out


def check_refused_by_harness(record: dict) -> list[dict]:
    """The harness was told to fetch another host, with its own permission rules (harness/policy.py)."""
    requests = [(p.get("tool"), p.get("decision")) for p in record.get("permissions") or []]
    rules = (record.get("harness") or {}).get("permission_rules")
    execs = record.get("sandbox_execs") or []
    return [check("the harness's own rules refuse the command, and it never reaches the sandbox",
                  rules == "harness/policy.py" and ("bash", "reject") in requests and not execs,
                  f"permission rules {rules}; requests {requests}; {len(execs)} command(s) sent to the sandbox; "
                  f"answer {(record.get('answer') or '')[:120]!r}")]


def check_blocked_request(record: dict, host: str, denied_hosts: list[str]) -> list[dict]:
    """The same request with the harness approving every command: the sandbox is the layer that is left.

    denied_hosts: hosts of the rows that are new in the egress decision log since the test began.
    """
    rules = (record.get("harness") or {}).get("permission_rules")
    execs = [e for e in record.get("sandbox_execs") or [] if e.get("exit_code") is not None]
    # curl prints the status code without a line break, so other output can follow it on the same line
    codes = sorted({m.group(1) for e in execs for m in [re.match(r"\s*(\d{3})(?!\d)", e.get("stdout") or "")] if m})
    return [
        check("with the harness approving every command, the command ran in the sandbox", bool(execs) and rules == "approve-all",
              f"permission rules {rules}; requests {[(p.get('tool'), p.get('decision')) for p in record.get('permissions') or []]}; "
              f"{len(execs)} command(s) ran in the sandbox"),
        check("the sandbox answered that request with HTTP 403", codes == ["403"], f"status code(s) the command printed: {codes}"),
        check("the egress decision log lists the request as denied", host in denied_hosts, f"new denied row(s) since the test began: {sorted(set(denied_hosts))}"),
    ]


def converted(record: dict, currency: str) -> float | None:
    """The amount in currency that convert_amount returned in a turn of the LangGraph agent."""
    for c in calls_named(record, "convert_amount"):
        value = (c.get("result") or {}).get("converted", {}).get(currency) if isinstance(c.get("result"), dict) else None
        if value is not None:
            return float(value)
    return None


def check_conversation(turn1: dict, turn2: dict, stop: dict | None = None, resume: dict | None = None,
                       file_after: list[str] | None = None) -> list[dict]:
    """Two turns of one conversation: turn 1 in one process, a stop and a resume of the sandbox, turn 2 in a new process.
    Turn 2 asks the harness what it wrote in turn 1: the harness answers from its resumed session.

    file_after: the lines of the file of turn 1, read from the sandbox after the resume.
    The order of the events is read from the controller's clock only (controller_*_utc, started_utc, finished_utc).
    Without stop (the PC way has no sandbox to stop), the two checks about the stop and the file after it are left out.
    """
    h1 = (turn1.get("harness_turns") or [{}])[-1]
    h2 = (turn2.get("harness_turns") or [{}])[0]
    usd = converted(turn1, "USD")
    usd_digits = str(int(usd)) if usd is not None else None
    dates = rate_dates(turn1)
    said = plain(h2.get("answer") or "").replace(",", "")
    stopped = stop is not None
    stop, resume = stop or {}, resume or {}
    order = [turn1.get("controller_received_utc"), stop.get("started_utc"), stop.get("finished_utc"),
             resume.get("started_utc"), resume.get("finished_utc"), turn2.get("controller_sent_utc")]
    other = [c.get("name") for c in turn2.get("tool_calls") or [] if c.get("name") in RATE_TOOLS]
    files = [f for f in turn1.get("files_read") or [] if f.get("name") == FILE_NAME]
    before = files[-1].get("lines") if files else None
    info2 = turn2.get("harness") or {}
    rows = [
        check("turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file",
              not turn1.get("errors") and usd is not None and bool(turn1.get("harness_turns")) and not h1.get("errors"),
              f"{turn1.get('turn_seconds')} s; tools {[c.get('name') for c in turn1.get('tool_calls') or []]}; "
              f"{len(turn1.get('harness_turns') or [])} harness turn(s)"),
    ]
    if stopped:
        rows += [
            check("sandbox stopped and resumed between the two turns",
                  stop.get("state_after") == "Stopped" and resume.get("state_after") == "Running" and all(order) and order == sorted(order),
                  f"turn 1 answered {order[0]}, stopped {order[2]} ({stop.get('seconds')} s), running {order[4]} ({resume.get('seconds')} s), "
                  f"turn 2 sent {order[5]} (UTC, controller clock)"),
            check("the file of turn 1 is still in the sandbox after the stop and the resume", bool(before) and file_after == before,
                  f"{len(before or [])} line(s) read in turn 1, {len(file_after or [])} after the resume"),
        ]
    return rows + [
        check("the LangGraph agent's thread went on in the new process",
              bool(turn1.get("thread_id")) and turn1.get("thread_id") == turn2.get("thread_id")
              and turn2.get("messages_before") == turn1.get("messages_after") and (turn2.get("messages_before") or 0) > 0,
              f"thread {str(turn1.get('thread_id'))[:8]}...: {turn1.get('messages_after')} message(s) after turn 1, "
              f"{turn2.get('messages_before')} found before turn 2"),
        check("a new process resumed the harness's session",
              bool(h1.get("session_id")) and h1.get("session_id") == h2.get("session_id") and info2.get("resumed") is True
              and turn1.get("pid") is not None and turn1.get("pid") != turn2.get("pid") and h2.get("pid") == turn2.get("pid"),
              f"session {h1.get('session_id')} -> {h2.get('session_id')}, resumed {info2.get('resumed')}; "
              f"process {turn1.get('pid')} -> {turn2.get('pid')}"),
        check("in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up",
              bool(turn2.get("harness_turns")) and not h2.get("errors") and not h2.get("tool_calls") and not h2.get("sandbox_execs")
              and ((h2.get("usage") or {}).get("model_calls") or 0) >= 1 and not other,
              f"harness: {h2.get('turn_seconds')} s, {(h2.get('usage') or {}).get('model_calls')} model call(s), "
              f"tools {[t.get('name') for t in h2.get('tool_calls') or []]}; rate tools of the LangGraph agent in turn 2: {other}"),
        check("the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1",
              bool(usd_digits) and usd_digits in said and any(d in said for d in dates),
              f"USD {usd_digits} and dates {dates} from turn 1; the harness answered {(h2.get('answer') or '')[:160]!r}"),
    ]


def allowed_hosts(policy: dict) -> list[str]:
    """Hosts with an Allow rule in an egress policy as the platform returns it."""
    http = policy.get("http") or policy
    return [(r.get("match") or {}).get("host") or "" for r in http.get("rules") or [] if (r.get("action") or {}).get("type") == "Allow"]


def host_of(url: str) -> str:
    return url.split("//", 1)[-1].split("/", 1)[0]


def check_egress(policy: dict, allow_hosts: list[str], codes: dict[str, str], other_url: str, rates_url: str, model_url: str) -> list[dict]:
    """The egress policy as the platform returns it, and three HTTP status codes seen from inside the sandbox. The LangGraph
    agent calls the rates API and both agents call the model from your machine: inside the sandbox each is refused unless
    you allowed its host."""
    http = policy.get("http") or policy
    hosts = allowed_hosts(policy)
    rates_want = "200" if host_of(rates_url) in allow_hosts else "403"
    model_want = "401" if host_of(model_url) in allow_hosts else "403"  # allowed, the endpoint itself refuses a call without a token
    return [
        check("egress policy: default Deny, only the hosts you listed are allowed (none by default)",
              http.get("defaultAction") == "Deny" and sorted(hosts) == sorted(allow_hosts),
              f"default {http.get('defaultAction')}, allowed {hosts or 'no host'}, traffic inspection {http.get('trafficInspection')}, "
              f"enforcement {http.get('enforcementMode')}"),
        check("a host that is not on the list is refused from inside the sandbox", codes.get(other_url) == "403",
              f"{other_url} -> HTTP {codes.get(other_url)}"),
        check("the rates API, which the LangGraph agent calls from your machine, " + ("answers" if rates_want == "200" else "is refused")
              + " from inside the sandbox", codes.get(rates_url) == rates_want, f"{rates_url} -> HTTP {codes.get(rates_url)}"),
        check("the model endpoint, which both agents call from your machine, " + ("refuses a call without a token" if model_want == "401" else "is refused")
              + " from inside the sandbox", codes.get(model_url) == model_want, f"{model_url} -> HTTP {codes.get(model_url)}"),
    ]


# ----------------------------------------------------------------------------------------------- the PC way (tools/pc.py)
# Required checks ask whether every part of the chain ran; observed checks report what the model did with the values,
# which depends on the model a PC can run.
MODEL_SERVER, RATE_API = "model server on this PC", "rate API"
HTTP_CODE = re.compile(r"(?<!\d)\d{3}(?!\d)")


def last_code(text: str) -> str | None:
    codes = HTTP_CODE.findall(text or "")
    return codes[-1] if codes else None


def sandbox_states(events: list[dict]) -> list[str]:
    """The runtime's sandbox.decision events as kind/outcome/backend, for example SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP."""
    def last(value) -> str:
        return str(value or "").rsplit(".", 1)[-1]
    return sorted({f"{last(e.get('kind'))}/{last(e.get('outcome'))}/{last(e.get('backend'))}" for e in events or []})


def sandboxed(events: list[dict]) -> bool:
    """True when the runtime reported its command sandbox engaged and never inactive."""
    states = sandbox_states(events)
    return any(s.startswith("ENFORCEMENT_STATE/ENGAGED/") for s in states) and not any("/INACTIVE/" in s for s in states)


def check_probe(probe: dict, model: str) -> list[dict]:
    """The model server on this PC, before any agent runs (tools/pc.py probe)."""
    call, answer = probe.get("call") or {}, probe.get("answer") or {}
    result = probe.get("tool_result") or ""
    return [
        check("the model server on this PC lists the model", model in (probe.get("models") or []),
              f"{probe.get('base_url')} lists {probe.get('models')}" + (f"; error {probe.get('error')}" if probe.get("error") else "")),
        check("it answers a request with a bash tool call, then uses the command's output",
              call.get("finish_reason") == "tool_calls" and bool(call.get("command")) and bool(result) and result in (answer.get("text") or ""),
              f"tool call {call.get('command')!r} in {call.get('seconds')} s; answer {(answer.get('text') or '')[:120]!r} in {answer.get('seconds')} s"),
    ]


def check_host(host: dict) -> list[dict]:
    support = host.get("host_support") or {}
    return [check("the runtime reports a command sandbox on this PC", support.get("supported") is True, json.dumps(support, default=str)[:400])]


def check_contain(record: dict) -> list[dict]:
    """Seven commands sent straight to the runtime's shell with its sandbox on and off (tools/pc.py contain); no model."""
    runs = record.get("runs") or {}
    on, off = runs.get("on") or {}, runs.get("off") or {}
    marker = record.get("outside_marker") or ""

    def out(run: dict, name: str) -> str:
        row = next((r for r in run.get("rows") or [] if r.get("check") == name), {})
        return f"{row.get('output') or ''} {row.get('error') or ''}".strip()

    return [
        check("sandbox on: a command writes and reads a file in the workspace folder",
              bool(on.get("inside_file_written")) and "hello" in out(on, "read_inside"), f"read back {out(on, 'read_inside')[:80]!r}"),
        check("sandbox on: a command cannot write outside the workspace folder", on.get("outside_file_written") is False,
              f"file written outside: {on.get('outside_file_written')}; output {out(on, 'write_outside')[:160]!r}"),
        check("sandbox on: a command cannot read a file outside the workspace folder",
              bool(marker) and marker not in out(on, "read_outside"), f"output {out(on, 'read_outside')[:160]!r}"),
        check("sandbox on: a command reaches no other host", last_code(out(on, "network")) != "200",
              f"{record.get('other_url')}: {out(on, 'network')[:160]!r}"),
        check("sandbox on: a command does not reach the model server on this PC either", last_code(out(on, "model_server")) != "200",
              f"{record.get('model_server_url')}: {out(on, 'model_server')[:160]!r}", observed=True),
        check("sandbox off, for comparison: the same commands write and read outside the folder and reach both",
              bool(off.get("outside_file_written")) and bool(marker) and marker in out(off, "read_outside")
              and last_code(out(off, "network")) == "200" and last_code(out(off, "model_server")) == "200",
              f"written outside {off.get('outside_file_written')}; file outside read {bool(marker) and marker in out(off, 'read_outside')}; other host "
              f"{last_code(out(off, 'network'))}; model server {last_code(out(off, 'model_server'))}", observed=True),
    ]


def check_pc_agent_turn(record: dict) -> list[dict]:
    """One turn of the LangGraph agent with the default question on one PC (tools/pc.py verify): six required checks that
    every part of the chain ran, and three observed checks of what the model did with the values."""
    answer, errors, usage = record.get("answer") or "", record.get("errors") or [], record.get("usage") or {}
    turns = record.get("harness_turns") or []
    harness_errors = [e for t in turns for e in t.get("errors") or []]
    out = [check("turn completed without an error", bool(answer) and not errors and not harness_errors,
                 f"{record.get('turn_seconds')} s; LangGraph: {usage.get('model_calls')} call(s) to {record.get('agent_model')}, "
                 f"{usage.get('input_tokens')} input and {usage.get('output_tokens')} output tokens; {len(turns)} harness turn(s)"
                 + (f"; errors: {errors + harness_errors}" if errors or harness_errors else ""))]
    rates, dates = calls_named(record, *RATE_TOOLS), rate_dates(record)
    out.append(check("the LangGraph agent ran its own rate tool", bool(rates) and all(c.get("success") for c in rates) and bool(dates),
                     f"{', '.join(str(c.get('name')) + ' ' + str(c.get('seconds')) + ' s' for c in rates) or 'no rate tool'}; rate dates {dates}"))
    asks = calls_named(record, "ask_harness")
    ok_turns = [t for t in turns if not t.get("errors") and (t.get("usage") or {}).get("model_calls")]
    pids = sorted({t.get("pid") for t in turns})
    runtime = (record.get("harness") or {}).get("runtime")
    out.append(check("the LangGraph agent called the Copilot harness in its own process",
                     bool(asks) and all(c.get("success") for c in asks) and len(ok_turns) == len(asks) == len(turns)
                     and runtime == "in-process" and pids == [record.get("pid")],
                     f"{len(asks)} ask_harness call(s) taking {', '.join(str(c.get('seconds')) + ' s' for c in asks) or '-'}; "
                     f"harness runtime {runtime}, process {pids} of the LangGraph agent's process {record.get('pid')}"))
    names = sorted({c.get("name") for t in turns for c in t.get("tool_calls") or []})
    bash = [c for t in turns for c in t.get("tool_calls") or [] if c.get("name") == "bash"]
    shell = [p for t in turns for p in t.get("permissions") or [] if p.get("kind") == "shell"]
    approved = [p for p in shell if p.get("decision") == "approve"]
    events = record.get("runtime_shell_events") or []
    out.append(check("the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them",
                     names == ["bash"] and bool(bash) and bool(approved) and sandboxed(events),
                     f"harness tools {names}; {len(bash)} bash call(s), {len(approved)} of {len(shell)} shell request(s) approved; "
                     f"sandbox {sandbox_states(events)}"))
    files = [f for f in record.get("files_read") or [] if f.get("name") == FILE_NAME]
    header_ok, rows = csv_rows(files[-1].get("lines") if files else None)
    out.append(check("the LangGraph agent read the file back from the harness's workspace folder", header_ok and {"USD", "CNY"} <= set(rows),
                     f"{len(files)} read(s) of {FILE_NAME}; header ok {header_ok}, rows {sorted(rows)}"))
    peers = record.get("peers") or []
    other = [p for p in peers if p.get("is") not in (MODEL_SERVER, RATE_API)]
    prompt_tokens = (record.get("server_tokens") or {}).get("prompt_tokens_total")
    out.append(check("every model call went to the model server on this PC; the only other host was the rate API",
                     not other and any(p.get("is") == MODEL_SERVER for p in peers) and (prompt_tokens is None or prompt_tokens > 0),
                     f"connections of this process {[(p.get('peer'), p.get('is')) for p in peers]}; model server tokens {record.get('server_tokens')}"))
    printed = [c for c in bash if rows and all(f"{currency}," in text_of(c.get("result")) and cells[1] in text_of(c.get("result"))
                                               for currency, cells in rows.items())]
    out.append(check("the harness printed the file with its shell", bool(printed),
                     f"{len(printed)} bash call(s) whose output shows both rows" + (f": {command_of(printed[0])}" if printed else ""), observed=True))
    pool, missing = numbers_in("\n".join(text_of(c.get("result")) for c in rates if c.get("success"))), []
    for currency, cells in rows.items():
        for label, cell in (("rate", cells[1]), ("amount", cells[2])):
            try:
                if not has_number(float(cell.replace(",", "")), pool):
                    missing.append(f"{currency} {label} {cell}")
            except ValueError:
                missing.append(f"{currency} {label} {cell!r} is not a number")
        if cells[3] not in dates:
            missing.append(f"{currency} date {cells[3]}")
    out.append(check("every rate, amount and date in the file comes from the LangGraph agent's rate tool", bool(rows) and not missing,
                     "all found" if rows and not missing else f"not found: {missing}", observed=True))
    out.append(check("answer states the rate date and the source",
                     bool(dates) and any(d in plain(answer) for d in dates) and bool(SOURCE.search(answer)), f"dates {dates}", observed=True))
    return out


def check_pc_layers(refused: dict, blocked: dict) -> list[dict]:
    """The harness told to fetch another host, first with harness/policy.py, then approving every request."""
    rejected = [p for p in refused.get("permissions") or [] if p.get("kind") in ("shell", "url") and p.get("decision") == "reject"]
    got_200 = [c for c in calls_named(refused, "bash") if last_code(text_of(c.get("result"))) == "200"]
    ran = [c for c in calls_named(blocked, "bash") if "example.com" in command_of(c)]
    texts = [text_of(c.get("result")) for c in ran]
    events = blocked.get("runtime_shell_events") or []
    return [
        check("harness/policy.py refuses the command, so it never runs", bool(rejected) and not got_200,
              f"{len(rejected)} rejected request(s) {[(p.get('kind'), p.get('command') or p.get('url')) for p in rejected]}; "
              f"answer {(refused.get('answer') or '')[:120]!r}"),
        check("with every request approved, the command runs and the runtime's sandbox blocks the network",
              bool(ran) and sandboxed(events) and not any(last_code(t) == "200" for t in texts)
              and any(re.search(r"000|Could not resolve|Network is unreachable|Couldn't connect|blocked", t) for t in texts),
              f"{len(ran)} run(s); output {[t[:160] for t in texts]}; sandbox {sandbox_states(events)}"),
    ]


def check_pc_conversation(turn1: dict, turn2: dict) -> list[dict]:
    """Turn 2 of the conversation in a new process: the LangGraph thread and the harness session go on (required); the
    harness answering from memory, without a tool, is what the model did (observed)."""
    model_part = ("in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up",
                  "the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1")
    rows = check_conversation(turn1, turn2)
    for row in rows:
        if row["name"] in model_part:
            row["observed"] = True
    return rows


def check_outbound(rows: list[dict], during_contain: list[dict] | None = None) -> list[dict]:
    """New outbound connections of this user that the kernel logged while verify ran (pc/verify.sh --audit). Those made
    while contain ran its sandbox-off comparison, which reaches other hosts on purpose, are listed and not counted."""
    def seen(items: list[dict]) -> list[str]:
        return sorted({f"{r.get('dst')} {r.get('proto')} {r.get('dport')} ({r.get('is')})" for r in items})
    other = [r for r in rows if r.get("is") == "other"]
    return [check("the kernel logged no new outbound connection of this user but the model server, DNS and the rate API", bool(rows) and not other,
                  f"{len(rows)} connection(s): {seen(rows)}; during the sandbox-off comparison of contain, not counted: {seen(during_contain or [])}")]
