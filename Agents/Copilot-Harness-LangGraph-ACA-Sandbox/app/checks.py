"""Checks on what a deployment did: one harness turn, a conversation across a stop and a resume, the egress policy.

Standard library only. run_once.py uses it inside the sandbox, tools/sbx.py on your machine, and the offline tests
run it on saved records.
"""
from __future__ import annotations

import re

CSV_HEADER = "currency,rate,amount,rate_date"
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
SOURCE = re.compile(r"European Central Bank|ECB|欧洲央行|欧洲中央银行")


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "status": "PASS" if ok else "FAIL", "detail": detail}


def status_of(checks: list[dict]) -> str:
    return "PASS" if checks and all(c["status"] == "PASS" for c in checks) else "FAIL"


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
    """The shell command of a tool call on one line, at most 120 characters."""
    arguments = call.get("arguments")
    text = arguments.get("command") if isinstance(arguments, dict) else str(arguments or "")
    return " ".join((text or "").split())[:120]


def check_run(record: dict) -> list[dict]:
    """The eight checks on the record of the default question (run_once.py run)."""
    answer, errors = record.get("answer") or "", record.get("errors") or []
    usage, calls = record.get("usage") or {}, record.get("tool_calls") or []
    fx_calls, graph_log = record.get("fx_desk_calls") or [], record.get("langgraph_log") or []
    out = [check("turn completed without an error", bool(answer) and not errors,
                 f"{record.get('turn_seconds')} s, {usage.get('model_calls')} model call(s), {usage.get('input_tokens')} input and "
                 f"{usage.get('output_tokens')} output tokens" + (f"; errors: {errors}" if errors else ""))]

    fx_tool = [c for c in calls if c.get("name") == "ask_fx_desk"]
    fx_text = "\n".join(c.get("answer") or "" for c in fx_calls)
    out.append(check("harness called FX Desk through the in-process tool",
                     bool(fx_tool) and all(c.get("success") for c in fx_tool) and bool(fx_calls),
                     f"{len(fx_tool)} tool call(s) taking {', '.join(str(c.get('seconds')) + ' s' for c in fx_tool)}; "
                     f"{len(fx_calls)} graph run(s) taking {', '.join(str(c.get('ms')) + ' ms' for c in fx_calls)} inside LangGraph"))
    dates = sorted(set(DATE.findall(fx_text)))
    out.append(check("FX Desk answered with a rate date", bool(dates), f"dates in FX Desk's answer: {dates}"))
    ran_tools = sorted({line.split()[1] for line in graph_log if line.startswith("tool ") and len(line.split()) > 1})
    out.append(check("the LangGraph graph ran its own rate tool", bool(ran_tools),
                     f"{len(graph_log)} log record(s) of {', '.join(ran_tools) or 'no tool'}" + (f"; last: {graph_log[-1][:120]}" if graph_log else "")))

    lines = (record.get("file") or {}).get("lines")
    header_ok, rows = csv_rows(lines)
    out.append(check("file written in the workspace with USD and CNY rows", header_ok and {"USD", "CNY"} <= set(rows),
                     f"exists {lines is not None}, header ok {header_ok}, rows {sorted(rows)}"))
    pool, missing = numbers_in(fx_text), []
    for currency, cells in rows.items():
        for label, cell in (("rate", cells[1]), ("amount", cells[2])):
            try:
                if not has_number(float(cell.replace(",", "")), pool):
                    missing.append(f"{currency} {label} {cell}")
            except ValueError:
                missing.append(f"{currency} {label} {cell!r} is not a number")
        if cells[3] not in dates:
            missing.append(f"{currency} date {cells[3]}")
    out.append(check("every rate, amount and date in the file comes from FX Desk's answer", bool(rows) and not missing,
                     "all found" if rows and not missing else f"not found: {missing}"))
    printed = [c for c in calls if c.get("shell") and c.get("success") and rows
               and all(f"{currency}," in (c.get("result") or "") and cells[1] in (c.get("result") or "") for currency, cells in rows.items())]
    out.append(check("file printed with the shell", bool(printed),
                     f"{len(printed)} shell call(s) whose output shows both rows" + (f": {command_of(printed[0])}" if printed else "")))
    out.append(check("answer states the rate date and the source",
                     bool(dates) and any(d in answer for d in dates) and bool(SOURCE.search(answer)), f"dates {dates}"))
    return out


def check_refused_by_harness(record: dict) -> list[dict]:
    """The agent was told to fetch a host that is not on the allow-list, with the harness's own permission rules."""
    requests = [(p.get("kind"), p.get("decision")) for p in record.get("permissions") or []]
    calls = record.get("tool_calls") or []
    ran = [c for c in calls if c.get("shell") and c.get("success")]
    return [check("the harness's own rules refuse the request and the command does not run",
                  record.get("permission_handler") == "workspace-only" and any(decision == "reject" for _, decision in requests) and not ran,
                  f"permission handler {record.get('permission_handler')}; requests {requests}; {len(ran)} of {len(calls)} tool call(s) ran; "
                  f"answer {(record.get('answer') or '')[:120]!r}")]


def check_blocked_request(record: dict, host: str, denied_hosts: list[str]) -> list[dict]:
    """The same request with the harness approving every permission request: the sandbox is the layer that is left.

    denied_hosts: hosts of the rows that are new in the egress decision log since the test began.
    """
    shell = [c for c in record.get("tool_calls") or [] if c.get("shell")]
    ran = [c for c in shell if c.get("success")]
    # curl prints the status code without a line break, so the runtime's own trailer can follow it on the same line
    codes = sorted({m.group(1) for c in ran for m in [re.match(r"\s*(\d{3})(?!\d)", c.get("result") or "")] if m})
    return [
        check("with the harness approving every request, the agent's shell command ran", bool(ran) and record.get("permission_handler") == "approve-all",
              f"permission handler {record.get('permission_handler')}; requests {[(p.get('kind'), p.get('decision')) for p in record.get('permissions') or []]}; "
              f"{len(ran)} of {len(shell)} shell call(s) ran"),
        check("the sandbox answered that request with HTTP 403", codes == ["403"], f"status code(s) the command printed: {codes}"),
        check("the egress decision log lists the request as denied", host in denied_hosts, f"new denied row(s) since the test began: {sorted(set(denied_hosts))}"),
    ]


def clock_gap(turn: dict) -> float | None:
    """Seconds the service's wall clock is ahead of its monotonic clock. The monotonic clock stands still while the
    sandbox is stopped, so the gap grows by about the time the process was frozen."""
    wall, mono = turn.get("wall_uptime_seconds"), turn.get("monotonic_uptime_seconds")
    return None if wall is None or mono is None else round(wall - mono, 1)


def check_conversation(turn1: dict, turn2: dict, stop: dict, resume: dict) -> list[dict]:
    """Two turns of the long-running service with a stop and a resume of the sandbox between them.

    The order of the four events is read from the controller's clock only (controller_*_utc, started_utc,
    finished_utc), so a clock difference between the controller and the sandbox cannot change the result.
    """
    usd = next((m for line in turn1.get("langgraph_log") or [] if line.startswith("tool convert_amount")
                for m in [re.search(r"'USD': ([\d.]+)", line)] if m), None)
    usd_digits = str(int(float(usd.group(1)))) if usd else None
    dates = sorted(set(DATE.findall(turn1.get("answer") or "")))
    plain2 = (turn2.get("answer") or "").replace(",", "")
    order = [turn1.get("controller_received_utc"), stop.get("started_utc"), stop.get("finished_utc"),
             resume.get("started_utc"), resume.get("finished_utc"), turn2.get("controller_sent_utc")]
    return [
        check("turn 1 finished and called FX Desk",
              not turn1.get("errors") and any(t.get("name") == "ask_fx_desk" and t.get("success") for t in turn1.get("tool_calls") or []),
              f"{turn1.get('turn_seconds')} s, {(turn1.get('usage') or {}).get('model_calls')} model call(s), "
              f"tools {[t.get('name') for t in turn1.get('tool_calls') or []]}"),
        check("sandbox stopped and resumed between the two turns",
              stop.get("state_after") == "Stopped" and resume.get("state_after") == "Running" and all(order) and order == sorted(order),
              f"turn 1 answered {order[0]}, stopped {order[2]} ({stop.get('seconds')} s), running {order[4]} ({resume.get('seconds')} s), "
              f"turn 2 sent {order[5]} (UTC, controller clock)"),
        check("turn 2 was served by the same process",
              turn1.get("pid") is not None and turn1.get("pid") == turn2.get("pid")
              and turn1.get("process_started_utc") == turn2.get("process_started_utc") and turn2.get("turn") == (turn1.get("turn") or 0) + 1,
              f"pid {turn1.get('pid')} -> {turn2.get('pid')}, started {turn2.get('process_started_utc')}, turn {turn1.get('turn')} -> {turn2.get('turn')}; "
              f"its wall clock was {clock_gap(turn1)} s ahead of its monotonic clock at turn 1 and {clock_gap(turn2)} s at turn 2"),
        check("turn 2 called no tool",
              not turn2.get("errors") and not turn2.get("tool_calls") and ((turn2.get("usage") or {}).get("model_calls") or 0) >= 1,
              f"{turn2.get('turn_seconds')} s, {(turn2.get('usage') or {}).get('model_calls')} model call(s), "
              f"tools {[t.get('name') for t in turn2.get('tool_calls') or []]}"),
        check("turn 2 repeats the USD amount and the rate date of turn 1",
              bool(usd_digits) and usd_digits in plain2 and any(d in plain2 for d in dates),
              f"USD {usd_digits} and dates {dates} from turn 1; turn 2 answered {(turn2.get('answer') or '')[:160]!r}"),
    ]


def allowed_hosts(policy: dict) -> list[str]:
    """Hosts with an Allow rule in an egress policy as the platform returns it."""
    http = policy.get("http") or policy
    return [(r.get("match") or {}).get("host") or "" for r in http.get("rules") or [] if (r.get("action") or {}).get("type") == "Allow"]


def check_egress(policy: dict, allow_hosts: list[str], codes: dict[str, str], other_url: str, rates_url: str, model_url: str) -> list[dict]:
    """The egress policy as the platform returns it, and three HTTP status codes seen from inside the sandbox."""
    http = policy.get("http") or policy
    hosts = allowed_hosts(policy)
    return [
        check("egress policy: default Deny, only the model endpoint and the listed hosts allowed",
              http.get("defaultAction") == "Deny" and sorted(hosts) == sorted(allow_hosts),
              f"default {http.get('defaultAction')}, allowed {hosts}, traffic inspection {http.get('trafficInspection')}, "
              f"enforcement {http.get('enforcementMode')}"),
        check("a host that is not on the list is refused from inside the sandbox", codes.get(other_url) == "403",
              f"{other_url} -> HTTP {codes.get(other_url)}"),
        check("the rates API answers from inside the sandbox", codes.get(rates_url) == "200", f"{rates_url} -> HTTP {codes.get(rates_url)}"),
        check("the model endpoint is reachable from inside and refuses a call without a token", codes.get(model_url) == "401",
              f"{model_url} -> HTTP {codes.get(model_url)}"),
    ]
