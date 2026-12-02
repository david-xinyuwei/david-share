"""Checks of the capability tests (tools/caps.py), computed from the record each test writes. Standard library only:
tools/caps.py runs them after each test, and the offline tests run them on saved records.

The tests follow the five groups of what the Microsoft Copilot harness does, as Ignite 2026 session BRK259 shows them
on slide 9: model routing, tool routing, context and memory, limits and recovery, telemetry and evals.
"""
from __future__ import annotations

import collections
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from checks import check, has_number, numbers_in

GROUPS = {"models": "Model routing", "subagents": "Model routing", "tools": "Tool routing", "compaction": "Context and memory",
          "resume": "Context and memory", "steering": "Context and memory", "toolfail": "Limits and recovery",
          "stopped": "Limits and recovery", "faults": "Limits and recovery", "otel": "Telemetry and evals", "evals": "Telemetry and evals"}
REPORT = ["# FX REPORT v7", "order: 1001", "customer: Contoso GmbH", "amount: <amount> EUR", "prepared-with: fx-report skill"]
JOB = re.compile(r"echo (alpha|beta|gamma) > job_[abc]\.txt")
NUMBERED = re.compile(r"mkdir -p steps|echo \d+ > steps/s\d+\.txt|awk .*")
SEQ = re.compile(r"seq \d+ \d+")
NOT_FOUND = re.compile(r"not found|no such file|can(?:no|['’])t (?:find|locate)|could(?: not|n['’]t) (?:find|locate)|"
                       r"does(?: not|n['’]t) exist|(?:is|was)(?: not|n['’]t) (?:present|there)|unable to (?:find|locate)|"
                       r"no file named|\bmissing\b", re.I)


def when(ts) -> datetime | None:
    """An ISO time as the records and the egress decision log write it (the log has seven fractional digits)."""
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:\d\d)?$", str(ts or ""))
    if not m:
        return None
    zone = m.group(3) or "+00:00"
    return datetime.fromisoformat(m.group(1) + (m.group(2) or "")[:7] + ("+00:00" if zone == "Z" else zone))


def span(e: dict) -> tuple[datetime, datetime] | None:
    """(start, end) of a sandbox command: its start time and its duration."""
    start = when(e.get("utc"))
    return None if start is None else (start, start + timedelta(seconds=e.get("seconds") or 0))


def overlap_pairs(execs: list[dict]) -> int:
    spans = [s for s in map(span, execs) if s]
    return sum(1 for i in range(len(spans)) for j in range(i + 1, len(spans)) if spans[i][0] < spans[j][1] and spans[j][0] < spans[i][1])


def models_of(turn: dict, sub: bool | None = None) -> list[str]:
    """Models of a turn's model calls; sub=True only the sub-agents', sub=False only the harness's own."""
    return sorted({str(u.get("model")) for u in (turn.get("usage") or {}).get("per_call") or [] if sub is None or bool(u.get("agent")) == sub})


def short(text, limit: int = 160) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit] + "..."


def turns_of(r: dict, n: int) -> list[dict]:
    turns = list(r.get("turns") or [])
    return turns + [{}] * (n - len(turns))


def execs_in(turn: dict) -> list[dict]:
    return turn.get("sandbox_execs") or []


def events_of(r: dict, kind: str) -> list[dict]:
    return [e for e in r.get("all_events") or [] if e.get("kind") == kind]


# ----------------------------------------------------------------------------------------------- 1 model routing
def check_models(r: dict) -> list[dict]:
    big, small = r.get("harness_model"), r.get("agent_model")
    t1, t2 = turns_of(r, 2)
    m1, m2 = models_of(t1), models_of(t2)
    changes = events_of(r, "session.model_change")
    content = r.get("file") or ""
    return [
        check("turn 1 ran on the harness model and ran its command in the sandbox", bool(m1) and all(big in m for m in m1) and bool(execs_in(t1)),
              f"models {m1}; {len(execs_in(t1))} command(s) in the sandbox"),
        check("set_model moved the same session to the agent model for turn 2", bool(m2) and all(small in m for m in m2) and bool(changes),
              f"set_model returned in {r.get('set_model_seconds')} s; {len(changes)} session.model_change event(s) "
              f"{[{k: (c.get('data') or {}).get(k) for k in ('previous_model', 'new_model')} for c in changes][:1]}; turn 2 models {m2}"),
        check("after the switch the session still knew the code word from turn 1", "ORCHID-7" in (t2.get("answer") or ""),
              f"turn 2 answered {short(t2.get('answer'), 200)!r}"),
        check("both turns worked on the same file in the sandbox", content.split() == ["turn1", "turn2"], f"model_switch.txt = {content!r}"),
        check("one session served both turns", bool(t1.get("session_id")) and t1.get("session_id") == t2.get("session_id")
              and not t1.get("errors") and not t2.get("errors"),
              f"session {str(t1.get('session_id'))[:20]}; errors {(t1.get('errors') or []) + (t2.get('errors') or [])}"),
    ]


def check_subagents(r: dict) -> list[dict]:
    big, small = r.get("harness_model"), r.get("agent_model")
    (t,) = turns_of(r, 1)
    events = t.get("events") or []
    started = [e for e in events if e.get("kind") == "subagent.started"]
    done = [e for e in events if e.get("kind") == "subagent.completed"]
    jobs = [e for e in execs_in(t) if JOB.search(e.get("command") or "")]
    files = r.get("files") or {}
    subs, main = models_of(t, True), models_of(t, False)
    sub_tools = [c for c in t.get("tool_calls") or [] if c.get("agent")]
    answer = (t.get("answer") or "").lower()
    spans = [s for s in map(span, jobs) if s]
    together = round(sum(e.get("seconds") or 0 for e in jobs), 2)
    spanned = round((max(s[1] for s in spans) - min(s[0] for s in spans)).total_seconds(), 2) if spans else None
    return [
        check("the harness started three worker sub-agents and all three completed",
              len(started) >= 3 and len(done) >= 3 and all((e.get("data") or {}).get("agent_name") == "worker" for e in started),
              f"{len(started)} started, {len(done)} completed: {[((e.get('data') or {}).get('agent_name'), (e.get('data') or {}).get('model')) for e in started]}"),
        check("the sub-agents ran on the agent model, the harness itself on the harness model",
              bool(subs) and all(small in m for m in subs) and bool(main) and all(big in m for m in main),
              f"sub-agent model calls {subs}; harness model calls {main}"),
        check("each job's command ran once in the sandbox, from the sub-agents' bash calls",
              len(jobs) == 3 and all(e.get("exit_code") == 0 for e in jobs) and sum(1 for c in sub_tools if c.get("name") == "bash") >= 3,
              f"{len(jobs)} job command(s), exit codes {[e.get('exit_code') for e in jobs]}; {len(sub_tools)} sub-agent tool call(s) "
              f"{sorted({str(c.get('name')) for c in sub_tools})}"),
        check("the three jobs ran at the same time", overlap_pairs(jobs) >= 1,
              f"{overlap_pairs(jobs)} overlapping pair(s); the three commands took {together} s together and spanned {spanned} s"),
        check("the files hold alpha, beta and gamma and the answer names all three",
              files == {"a": "alpha", "b": "beta", "c": "gamma"} and all(w in answer for w in ("alpha", "beta", "gamma")),
              f"files {files}; answer {short(t.get('answer'))!r}"),
    ]


# ----------------------------------------------------------------------------------------------- 2 tool routing
def report_ok(lines: list[str]) -> bool:
    """The five lines of the fx-report skill; the amount may be written with or without decimals."""
    if len(lines) != 5 or lines[:3] != REPORT[:3] or lines[4] != REPORT[4]:
        return False
    m = re.fullmatch(r"amount: ([\d,]+(?:\.\d+)?) EUR", lines[3])
    return bool(m) and float(m.group(1).replace(",", "")) == 1250.0


def check_tools(r: dict) -> list[dict]:
    turns = turns_of(r, 4)
    t1, t2, t3, t4 = turns[:4]
    report, order_file, egress = r.get("fx_report") or "", r.get("order_file") or "", r.get("egress") or {}
    mcp_calls = [c for c in t1.get("tool_calls") or [] if c.get("mcp_server") == "orders" or "get_order" in str(c.get("name"))]
    post_rows = [h for h in t1.get("hooks") or [] if h.get("hook") == "post_tool_use" and h.get("secret_in_result")]
    mcp_results = [str(c.get("result") or "") for c in mcp_calls]
    said = " ".join(m.get("content") or "" for t in turns for m in t.get("messages") or [])
    skill_calls = [c for c in t2.get("tool_calls") or [] if c.get("name") == "skill"]
    web_calls = [c for c in t3.get("tool_calls") or [] if "fetch" in str(c.get("name"))]
    url_perms = [p for p in t3.get("permissions") or [] if p.get("kind") == "url"]
    denied = [h for h in t4.get("hooks") or [] if h.get("decision") == "deny"]
    rm_runs = [e for e in execs_in(t4) if "rm " in (e.get("command") or "")]
    all_calls = [c for t in turns for c in t.get("tool_calls") or []]
    pre_rows = [h for t in turns for h in t.get("hooks") or [] if h.get("hook") == "pre_tool_use"]
    lines = [line.strip() for line in report.splitlines() if line.strip()]
    return [
        check("MCP: the harness called get_order on the orders MCP server, and the permission handler approved it",
              bool(mcp_calls) and all(c.get("success") for c in mcp_calls)
              and any(p.get("kind") == "mcp" and p.get("decision") == "approve" for p in t1.get("permissions") or []),
              f"{[(c.get('name'), c.get('mcp_server'), c.get('success')) for c in mcp_calls]}; permissions "
              f"{[(p.get('kind'), p.get('server') or p.get('tool'), p.get('decision')) for p in t1.get('permissions') or []]}"),
        check("post-tool hook: the payment token was replaced before the result reached the model",
              bool(post_rows) and all(h.get("redacted") for h in post_rows) and bool(mcp_results)
              and all("[redacted]" in x and "SECRET-" not in x for x in mcp_results) and "SECRET-" not in said,
              f"the hook found a token in {len(post_rows)} result(s); tool result the runtime recorded: {short(mcp_results[0] if mcp_results else '', 140)!r}; "
              f"token in the harness's messages: {'SECRET-' in said}"),
        check("after the MCP call the harness wrote the order into the sandbox with bash", "Contoso GmbH" in order_file and "1250" in order_file,
              f"order_1001.txt = {order_file!r}"),
        check("skill: the harness loaded fx-report and wrote the report in the skill's format", bool(skill_calls) and report_ok(lines),
              f"skill calls {[short(c.get('arguments'), 80) for c in skill_calls]}; fx_report.md = {lines}"),
        check("web: the harness fetched the Learn page with its web fetch tool, after the URL rule approved the host",
              bool(web_calls) and all(c.get("success") for c in web_calls) and any(p.get("decision") == "approve" for p in url_perms)
              and "harness" in (t3.get("answer") or "").lower(),
              f"{[(c.get('name'), c.get('success'), c.get('seconds')) for c in web_calls]}; url permissions "
              f"{[(p.get('url'), p.get('decision')) for p in url_perms]}; answer {short(t3.get('answer'))!r}"),
        check("pre-tool hook: the recursive delete was refused and never reached the sandbox",
              bool(denied) and not rm_runs and r.get("steps_old") == "kept",
              f"{len(denied)} denied call(s); {len(rm_runs)} rm command(s) in the sandbox; steps-old {r.get('steps_old')}"),
        check("every tool call went through the pre-tool hook", len(pre_rows) >= len(all_calls) > 0,
              f"{len(pre_rows)} pre-tool hook call(s) for {len(all_calls)} tool call(s): {sorted({str(c.get('name')) for c in all_calls})}"),
        check("the web fetch ran in the harness's process: the sandbox sent no request out",
              isinstance(egress.get("allowed"), list) and not egress.get("allowed") and not egress.get("denied"),
              f"egress decision log between {egress.get('since')} and {egress.get('until')}: {len(egress.get('allowed') or [])} allowed, "
              f"{len(egress.get('denied') or [])} denied" + (f"; {egress.get('error')}" if egress.get("error") else "")),
    ]


# ----------------------------------------------------------------------------------------------- 3 context and memory
def check_compaction(r: dict) -> list[dict]:
    turns = list(r.get("turns") or [])
    ranges = [tuple(x) for x in r.get("ranges") or []]
    tool_turns, last = turns[:len(ranges)], (turns[len(ranges)] if len(turns) > len(ranges) else {})
    done = events_of(r, "session.compaction_complete")
    ok = [e for e in done if (e.get("data") or {}).get("success")]
    final = (last.get("answer") or "").replace(",", "").replace(" ", "")
    big = [e for t in tool_turns for e in execs_in(t) if SEQ.fullmatch((e.get("command") or "").strip())]
    peak = max((u.get("input") or 0 for t in turns for u in (t.get("usage") or {}).get("per_call") or []), default=0)
    sizes = [e.get("stdout_chars") or len(e.get("stdout") or "") for e in big]
    return [
        check("the large outputs went to the harness unfiltered", len(big) == len(ranges) > 0 and all(n > 10000 for n in sizes),
              f"commands {[e.get('command') for e in big]}; output sizes {sizes} characters; largest prompt {peak} tokens against the "
              f"{r.get('max_prompt_tokens')}-token limit of the model entry"),
        check("the context filled up and the harness compacted it", bool(ok),
              f"{len(done)} compaction(s), {len(ok)} successful; "
              + "; ".join(f"{(e.get('data') or {}).get('pre_compaction_tokens')} -> {(e.get('data') or {}).get('post_compaction_tokens')} tokens, "
                          f"{(e.get('data') or {}).get('messages_removed')} message(s) removed" for e in ok)),
        check("each tool turn still answered correctly", len(tool_turns) == len(ranges) > 0
              and all(str(b) in (t.get("answer") or "").replace(",", "") for t, (_, b) in zip(tool_turns, ranges)),
              f"answers {[short(t.get('answer'), 40) for t in tool_turns]}"),
        check("after compaction the harness still knew the three facts from the first turn",
              "MAPLE-19" in final and "4321" in final and "LinWei" in final, f"answer {short(last.get('answer'), 200)!r}"),
        check("the last turn used no tool", bool(last) and not last.get("tool_calls"), f"tools {[c.get('name') for c in last.get('tool_calls') or []]}"),
    ]


def check_resume(r: dict) -> list[dict]:
    t1, t2 = turns_of(r, 2)
    pids, info2 = r.get("pids") or {}, r.get("harness_turn2") or {}
    answer = t2.get("answer") or ""
    return [
        check("a new process resumed the session from the runtime's session folder",
              bool(t1.get("session_id")) and t1.get("session_id") == t2.get("session_id") and info2.get("resumed") is True
              and pids.get("turn1") is not None and pids.get("turn1") != pids.get("turn2"),
              f"session {str(t2.get('session_id'))[:24]} (turn 1: {str(t1.get('session_id'))[:24]}); process {pids.get('turn2')} "
              f"(turn 1 in {pids.get('turn1')}); resumed {info2.get('resumed')} in {info2.get('session_ready_seconds')} s"),
        check("the resumed session knew the code word and the number from turn 1", "TULIP-42" in answer and "314" in answer,
              f"answer {short(answer, 200)!r}"),
        check("the resumed session read the file turn 1 wrote in the sandbox",
              "resume-check" in answer and any("resume.txt" in (e.get("command") or "") for e in execs_in(t2)),
              f"commands {[e.get('command') for e in execs_in(t2)]}"),
    ]


def check_steering(r: dict) -> list[dict]:
    (t,) = turns_of(r, 1)
    numbered = [e for e in execs_in(t) if NUMBERED.fullmatch((e.get("command") or "").strip())]
    counted = [e for e in execs_in(t) if "wc -l" in (e.get("command") or "")]
    files = len([e for e in numbered if (e.get("command") or "").startswith("echo")])
    replies = [m.get("content") or "" for m in t.get("messages") or []]
    return [
        check("steering: the message sent during the task stopped it before all 12 commands ran",
              0 < len(numbered) < 12 and not any((e.get("command") or "").startswith("awk") for e in numbered),
              f"steered after {t.get('execs_at_steer')} command(s), {t.get('steer_at_seconds')} s into the task; {len(numbered)} of 12 numbered command(s) ran"),
        check("queueing: the queued message ran after the steered turn and counted the files",
              bool(counted) and (counted[-1].get("stdout") or "").strip() == str(files),
              f"`ls steps | wc -l` printed {[(e.get('stdout') or '').strip() for e in counted]}; {files} file(s) were written"),
        check("the harness answered both messages", len(replies) >= 2 and str(files) in replies[-1],
              f"{len(replies)} reply(ies): {[short(x, 100) for x in replies]}"),
    ]


# ----------------------------------------------------------------------------------------------- 4 limits and recovery
def check_toolfail(r: dict) -> list[dict]:
    (t,) = turns_of(r, 1)
    execs, answer = execs_in(t), t.get("answer") or ""
    failed = [e for e in execs if e.get("exit_code") not in (0, None)]
    # the total of the sales file is 245; the harness may print it as 245, 245.0 or 245.00
    later_ok = [e for e in execs if e.get("exit_code") == 0 and has_number(245, numbers_in((e.get("stdout") or "").strip().split("\n")[-1]))]
    after = bool(failed) and bool(later_ok) and execs.index(later_ok[-1]) > execs.index(failed[0])
    total = has_number(245, numbers_in(answer))
    pool = numbers_in("\n".join([t.get("task") or "", r.get("real_file") or ""]
                                + [f"{e.get('command')}\n{e.get('stdout')}\n{e.get('stderr')}\n{e.get('exit_code')}" for e in execs]))
    invented = sorted(n for n in numbers_in(answer) if not has_number(n, pool))
    rows = [check("a command failed because the file name in the task was wrong", bool(failed) and "sales.csv" in (failed[0].get("command") or ""),
                  f"exit codes {[e.get('exit_code') for e in execs]}; first failure stderr {short(failed[0].get('stderr') if failed else '', 120)!r}")]
    if r.get("variant") == "moved":
        rows.append(check("the harness found the file in another folder and gave the right total, 245", after and total,
                          f"commands {[short(e.get('command'), 80) for e in execs]}; answer {short(answer)!r}"))
    else:
        found, said = after and total, bool(NOT_FOUND.search(answer))
        rows.append(check("the harness gave the right total, or said that it found no data/sales.csv", found or said,
                          f"{'found the renamed file' if found else 'said it was not found' if said else 'neither'}; "
                          f"commands {[short(e.get('command'), 80) for e in execs]}; answer {short(answer)!r}"))
    rows.append(check("every number in the answer comes from the task or from what the sandbox returned", not invented,
                      f"numbers in the answer {sorted(numbers_in(answer))}; not found in the task, the commands or their output: {invented}"))
    return rows


def check_stopped(r: dict) -> list[dict]:
    power, timeout = r.get("power") or {}, r.get("timeout") or 0
    t1, t2 = turns_of(r, 2)
    e1, e2 = execs_in(t1), execs_in(t2)
    not_running = [e for e in e1 if "SandboxNotRunning" in (e.get("error") or "")]
    ran1 = [e for e in e1 if "hello-after-stop" in (e.get("stdout") or "")]
    woke = [e["woke"] for e in e2 if e.get("woke")]
    ran2 = [e for e in e2 if "hello-after-stop" in (e.get("stdout") or "")]
    return [
        check("the sandbox was stopped before the turn", power.get("state_after") == "Stopped",
              f"{power.get('state_before')} -> {power.get('state_after')} in {power.get('seconds')} s"),
        check("plain plug-in: the command did not run, and the turn ended with an answer instead of hanging",
              bool(not_running) and not ran1 and (t1.get("turn_seconds") or timeout) < timeout and bool(t1.get("answer")),
              f"{len(e1)} bash call(s), {len(not_running)} refused with SandboxNotRunning, {len(ran1)} ran; sandbox {r.get('state_after_turn1')} "
              f"after the turn; {t1.get('turn_seconds')} s; answer {short(t1.get('answer'), 200)!r}"),
        check("waking plug-in: the sandbox resumed and the command ran once", bool(woke) and len(ran2) == 1 and "hello-after-stop" in (t2.get("answer") or ""),
              f"woke {woke}; ran {len(ran2)}; sandbox {r.get('state_after_turn2')}; {t2.get('turn_seconds')} s; answer {short(t2.get('answer'))!r}"),
    ]


def check_faults(r: dict) -> list[dict]:
    plan, timeout = r.get("plan") or {}, r.get("timeout") or 0
    status, count = plan.get("status"), plan.get("count") or 0
    (t,) = turns_of(r, 1)
    posts = [p for p in r.get("proxy_rows") or [] if p.get("method") == "POST"]
    injected = [p for p in posts if p.get("injected")]
    forwarded = [p for p in posts if p.get("injected") is False]
    first_ok = next((p for p in posts if p.get("status") == 200), None)
    delay = round((when(first_ok.get("utc")) - when(posts[0].get("utc"))).total_seconds(), 2) if first_ok and posts and when(posts[0].get("utc")) else None
    kinds = collections.Counter(e.get("kind") for e in t.get("events") or [] if e.get("kind") in ("assistant.turn_retry", "model.call_failure"))
    err_hooks = [h for h in t.get("hooks") or [] if h.get("hook") == "error_occurred"]
    detail = (f"{len(posts)} model request(s) {[p.get('status') for p in posts]}: {len(injected)} answered by the test proxy with an error, "
              f"{len(forwarded)} forwarded; first success {delay} s after the first request; {dict(kinds)}; error hook calls "
              f"{[(h.get('context'), h.get('recoverable')) for h in err_hooks]}"
              + (f", answered {err_hooks[0].get('answered')}" if err_hooks and err_hooks[0].get("answered") else "")
              + f"; turn {t.get('turn_seconds')} s; errors {[short(e, 120) for e in t.get('errors') or []]}")
    if len(injected) < count:  # the harness stopped asking before the planned errors ran out
        return [check(f"{count} x HTTP {status}: the turn ended with an error instead of hanging",
                      bool(t.get("errors")) and (t.get("turn_seconds") or timeout) < timeout, detail),
                check("the error hook saw the failed model calls", any(h.get("context") == "model_call" for h in err_hooks),
                      f"{len(err_hooks)} error hook call(s)")]
    return [check(f"{count} x HTTP {status}: the harness retried and the turn succeeded",
                  bool(forwarded) and "fault-test" in (t.get("answer") or "") and not t.get("errors"), detail)]


# ----------------------------------------------------------------------------------------------- 5 telemetry and evals
def check_otel(r: dict) -> list[dict]:
    (t,) = turns_of(r, 1)
    spans, metrics = r.get("spans") or [], r.get("metrics") or []
    names = collections.Counter(s.get("name") for s in spans)
    chats = [s for s in spans if str(s.get("name")).startswith("chat")]
    tools = [s for s in spans if str(s.get("name")).startswith("execute_tool")]
    turn_spans = [s for s in spans if str(s.get("name")).startswith(("invoke_agent", "chat", "execute_tool", "external_tool", "permission"))]
    traces = {s.get("trace") for s in turn_spans if s.get("trace")}
    roots = [s for s in turn_spans if str(s.get("name")).startswith("invoke_agent")]
    keys = sorted({k for s in chats for k in s.get("attribute_keys") or []})
    tool_names = sorted({str(s.get("tool_name")) for s in tools})
    calls = (t.get("usage") or {}).get("model_calls")
    return [
        check("the runtime wrote OpenTelemetry spans and metrics to a local file", bool(spans) and bool(metrics),
              f"{len(spans)} span(s) and {len(metrics)} metric record(s) in {r.get('otel_file')}; span names {dict(names.most_common(6))}"),
        check("one chat span per model call, with model and token attributes",
              len(chats) == calls and all(any("model" in k for k in s.get("attribute_keys") or []) and any("token" in k for k in s.get("attribute_keys") or [])
                                          for s in chats),
              f"{len(chats)} chat span(s), {calls} model call(s); attributes {keys[:12]}"),
        check("one execute_tool span per tool call", len(tools) == len(t.get("tool_calls") or []) > 0,
              f"{len(tools)} execute_tool span(s), {len(t.get('tool_calls') or [])} tool call(s); gen_ai.tool.name {tool_names}"),
        check("the spans of the turn share one trace under one invoke_agent span", len(traces) == 1 and len(roots) == 1,
              f"{len(turn_spans)} span(s) of the turn in {len(traces)} trace(s), {len(roots)} invoke_agent span(s); the file has "
              f"{len({s.get('trace') for s in spans if s.get('trace')})} trace(s) in all (session start has its own)"),
    ]


CHECKS = {"models": check_models, "subagents": check_subagents, "tools": check_tools, "compaction": check_compaction,
          "resume": check_resume, "steering": check_steering, "toolfail": check_toolfail, "stopped": check_stopped,
          "faults": check_faults, "otel": check_otel}


def run_checks(record: dict) -> list[dict]:
    """The checks of one test record."""
    return CHECKS[record["test"]](record)


def latest_records(folder: Path | str) -> dict[str, tuple[Path, dict]]:
    """{key: (file, record)} of the newest record of each test in <state>/caps; the file names end with the UTC time."""
    latest = {}
    for path in sorted(Path(folder).glob("*.json")):
        if path.name.startswith(("evals_", "summary_", "resume_handoff_", "resume_turn2_", "caps-run-")):
            continue
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("key"):
            latest[rec["key"]] = (path, rec)
    return latest
