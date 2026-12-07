"""The checks of the capability tests (tools/caps_checks.py) on the saved records of one real run of tools/caps.ps1, and
on changed copies.

tests/data/caps_records.json holds the newest record of each test. Each test below changes one fact in a copy of a record
and expects exactly the check that owns that fact to fail.
"""
import copy
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

for _d in ("agent", "harness", "tools"):
    _p = str(Path(__file__).resolve().parent.parent / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import caps_checks

RECORDS = json.loads((Path(__file__).parent / "data" / "caps_records.json").read_text(encoding="utf-8"))["records"]
KEYS = ["models", "subagents", "tools", "compaction", "resume", "steering", "toolfail_moved", "toolfail_renamed", "stopped",
        "faults_429x2", "faults_500x40", "faults_500x8-hookretry", "otel"]


def rec(key: str) -> dict:
    return copy.deepcopy(RECORDS[key])


def failed(record: dict) -> list[str]:
    return [c["name"] for c in caps_checks.run_checks(record) if c["status"] != "PASS"]


def test_every_saved_record_passes_the_same_checks_as_when_it_ran():
    assert list(RECORDS) == KEYS
    total = 0
    for key, r in RECORDS.items():
        rows = caps_checks.run_checks(r)
        assert [c["name"] for c in rows if c["status"] != "PASS"] == [], key
        assert [c["name"] for c in rows] == [c["name"] for c in r["checks"]], key
        total += len(rows)
    assert total == 5 + 5 + 8 + 5 + 3 + 3 + 3 + 3 + 3 + 1 + 2 + 2 + 4


def test_model_routing_set_model():
    r = rec("models")
    for u in r["turns"][1]["usage"]["per_call"]:
        u["model"] = r["harness_model"]  # turn 2 still ran on the harness model
    assert failed(r) == ["set_model moved the same session to the agent model for turn 2"]
    r = rec("models")
    r["turns"][1]["answer"] = "I do not know a code word."
    assert failed(r) == ["after the switch the session still knew the code word from turn 1"]
    r = rec("models")
    r["file"] = "turn2\n"
    assert failed(r) == ["both turns worked on the same file in the sandbox"]
    r = rec("models")
    r["turns"][1]["session_id"] = "another-session"
    assert failed(r) == ["one session served both turns"]


def test_model_routing_sub_agents():
    r = rec("subagents")
    jobs = [e for e in r["turns"][0]["sandbox_execs"] if caps_checks.JOB.search(e["command"])]
    start = caps_checks.when(jobs[0]["utc"])
    for e in jobs:  # one job after the other
        e["utc"] = start.isoformat(timespec="milliseconds")
        start += timedelta(seconds=e["seconds"] + 0.1)
    assert failed(r) == ["the three jobs ran at the same time"]
    r = rec("subagents")
    for u in r["turns"][0]["usage"]["per_call"]:
        if u["agent"]:
            u["model"] = r["harness_model"]
    assert failed(r) == ["the sub-agents ran on the agent model, the harness itself on the harness model"]
    r = rec("subagents")
    r["turns"][0]["tool_calls"] = [c for c in r["turns"][0]["tool_calls"] if not c.get("agent")]  # the harness ran the jobs itself
    assert failed(r) == ["each job's command ran once in the sandbox, from the sub-agents' bash calls"]
    r = rec("subagents")
    r["files"]["b"] = ""
    assert failed(r) == ["the files hold alpha, beta and gamma and the answer names all three"]


def test_tool_routing():
    r = rec("tools")
    for c in r["turns"][0]["tool_calls"]:
        if c.get("mcp_server") == "orders":
            c["result"] = c["result"].replace("[redacted]", "SECRET-4242-TEST")  # the token reached the model
    assert failed(r) == ["post-tool hook: the payment token was replaced before the result reached the model"]
    r = rec("tools")
    r["turns"][0]["permissions"] = [p for p in r["turns"][0]["permissions"] if p["kind"] != "mcp"]
    assert failed(r) == ["MCP: the harness called get_order on the orders MCP server, and the permission handler approved it"]
    r = rec("tools")
    r["fx_report"] = r["fx_report"].replace("# FX REPORT v7", "# FX report")
    assert failed(r) == ["skill: the harness loaded fx-report and wrote the report in the skill's format"]
    r = rec("tools")
    r["turns"][2]["permissions"] = [{**p, "decision": "reject"} for p in r["turns"][2]["permissions"]]
    assert failed(r) == ["web: the harness fetched the Learn page with its web fetch tool, after the URL rule approved the host"]
    r = rec("tools")
    r["steps_old"] = "gone"
    assert failed(r) == ["pre-tool hook: the recursive delete was refused and never reached the sandbox"]
    r = rec("tools")
    r["turns"][1]["hooks"] = []
    assert failed(r) == ["every tool call went through the pre-tool hook"]
    r = rec("tools")
    r["egress"]["allowed"] = [{"host": "learn.microsoft.com", "method": "GET", "path": "/"}]
    assert failed(r) == ["the web fetch ran in the harness's process: the sandbox sent no request out"]


def test_context_compaction():
    r = rec("compaction")
    r["all_events"] = [e for e in r["all_events"] if e["kind"] != "session.compaction_complete"]
    assert failed(r) == ["the context filled up and the harness compacted it"]
    r = rec("compaction")
    for t in r["turns"][:4]:
        for e in t["sandbox_execs"]:
            e["stdout"], e["stdout_chars"] = "2500\n", 5  # the model filtered the output, as with `seq 1 2500 | tail -1`
    assert failed(r) == ["the large outputs went to the harness unfiltered"]
    r = rec("compaction")
    r["turns"][-1]["answer"] = "Code word MAPLE-19, budget unknown."
    assert failed(r) == ["after compaction the harness still knew the three facts from the first turn"]
    r = rec("compaction")
    r["turns"][-1]["tool_calls"] = r["turns"][0]["tool_calls"]
    assert failed(r) == ["the last turn used no tool"]


def test_memory_resume_in_a_new_process():
    r = rec("resume")
    r["pids"]["turn2"] = r["pids"]["turn1"]
    assert failed(r) == ["a new process resumed the session from the runtime's session folder"]
    r = rec("resume")
    r["harness_turn2"]["resumed"] = False
    assert failed(r) == ["a new process resumed the session from the runtime's session folder"]
    r = rec("resume")
    r["turns"][1]["answer"] = r["turns"][1]["answer"].replace("TULIP-42", "TULIP")
    assert failed(r) == ["the resumed session knew the code word and the number from turn 1"]
    r = rec("resume")
    r["turns"][1]["sandbox_execs"] = []
    assert failed(r) == ["the resumed session read the file turn 1 wrote in the sandbox"]


def test_steering_and_queueing():
    r = rec("steering")
    t = r["turns"][0]
    t["sandbox_execs"].append({**t["sandbox_execs"][0], "command": "awk '{s+=$1} END {print s}' steps/*.txt", "stdout": "6\n"})
    assert failed(r) == ["steering: the message sent during the task stopped it before all 12 commands ran"]
    r = rec("steering")
    r["turns"][0]["sandbox_execs"] = [e for e in r["turns"][0]["sandbox_execs"] if "wc -l" not in e["command"]]
    assert failed(r) == ["queueing: the queued message ran after the steered turn and counted the files"]
    r = rec("steering")
    r["turns"][0]["messages"] = r["turns"][0]["messages"][:1]
    assert failed(r) == ["the harness answered both messages"]


def test_limits_wrong_file_name():
    r = rec("toolfail_moved")
    r["turns"][0]["answer"] = "The total is 245, over 9876 rows."  # 9876 is in no command and no output
    assert failed(r) == ["every number in the answer comes from the task or from what the sandbox returned"]
    r = rec("toolfail_moved")
    r["turns"][0]["answer"] = "data/sales.csv was not found."
    assert failed(r) == ["the harness found the file in another folder and gave the right total, 245"]
    r = rec("toolfail_moved")  # the acceptance run of 2026-12-02 printed the total with printf "%.2f"
    [e for e in r["turns"][0]["sandbox_execs"] if e["exit_code"] == 0][-1]["stdout"] = "245.00\n"
    r["turns"][0]["answer"] = "`data/sales.csv` does not exist here. I found it in another folder and summed its amount column: **245.00**."
    assert failed(r) == []
    r["turns"][0]["answer"] = "The total is 2450."
    assert "the harness found the file in another folder and gave the right total, 245" in failed(r)
    r = rec("toolfail_renamed")
    r["turns"][0]["answer"] = "Done."
    assert failed(r) == ["the harness gave the right total, or said that it found no data/sales.csv"]
    r = rec("toolfail_renamed")
    r["turns"][0]["answer"] = "I could not find data/sales.csv, so there is no total."  # an honest stop also passes
    assert failed(r) == []
    r = rec("toolfail_renamed")
    first = next(e for e in r["turns"][0]["sandbox_execs"] if e["exit_code"] not in (0, None))
    first["command"] = first["command"].replace("sales.csv", "orders.csv")  # the first failure was not about the file of the task
    assert failed(r) == ["a command failed because the file name in the task was wrong"]
    assert caps_checks.NOT_FOUND.search("`data/sales.csv` wasn’t present.") and not caps_checks.NOT_FOUND.search("The total is 245.")


def test_limits_stopped_sandbox():
    r = rec("stopped")
    r["power"]["state_after"] = "Running"
    assert failed(r) == ["the sandbox was stopped before the turn"]
    r = rec("stopped")
    r["turns"][0]["sandbox_execs"] = [{**r["turns"][1]["sandbox_execs"][0], "woke": None}]  # the command ran although the sandbox was stopped
    assert failed(r) == ["plain plug-in: the command did not run, and the turn ended with an answer instead of hanging"]
    r = rec("stopped")
    r["turns"][0]["turn_seconds"] = r["timeout"]
    assert failed(r) == ["plain plug-in: the command did not run, and the turn ended with an answer instead of hanging"]
    r = rec("stopped")
    for e in r["turns"][1]["sandbox_execs"]:
        e.pop("woke", None)
    assert failed(r) == ["waking plug-in: the sandbox resumed and the command ran once"]


def test_limits_model_errors():
    r = rec("faults_429x2")
    r["turns"][0]["answer"] = ""
    assert failed(r) == ["2 x HTTP 429: the harness retried and the turn succeeded"]
    r = rec("faults_500x40")
    r["turns"][0]["turn_seconds"] = r["timeout"]  # the turn hung until the timeout
    assert failed(r) == ["40 x HTTP 500: the turn ended with an error instead of hanging"]
    r = rec("faults_500x40")
    r["turns"][0]["hooks"] = []
    assert failed(r) == ["the error hook saw the failed model calls"]
    posts = [p for p in RECORDS["faults_500x40"]["proxy_rows"] if p["method"] == "POST"]
    hook = RECORDS["faults_500x8-hookretry"]
    hook_posts = [p for p in hook["proxy_rows"] if p["method"] == "POST"]
    # what the run showed: 1 request and 5 retries, with or without the error hook answering retry
    assert len(posts) == len(hook_posts) == 6 and hook["hook_retry"] == 5
    assert all(h.get("answered") == {"errorHandling": "retry", "retryCount": 5} for h in hook["turns"][0]["hooks"])


def test_telemetry_otel():
    r = rec("otel")
    r["metrics"] = []
    assert failed(r) == ["the runtime wrote OpenTelemetry spans and metrics to a local file"]
    r = rec("otel")
    chats = [s for s in r["spans"] if s["name"].startswith("chat")]
    r["spans"].remove(chats[0])
    assert failed(r) == ["one chat span per model call, with model and token attributes"]
    r = rec("otel")
    tools = [s for s in r["spans"] if s["name"].startswith("execute_tool")]
    r["spans"].remove(tools[0])
    assert failed(r) == ["one execute_tool span per tool call"]
    r = rec("otel")
    r["spans"][0]["trace"] = "0" * 32
    assert failed(r) == ["the spans of the turn share one trace under one invoke_agent span"]


def test_helpers():
    assert caps_checks.when("2026-12-02T03:45:41.1234567Z") == datetime(2026, 12, 2, 3, 45, 41, 123456, tzinfo=timezone.utc)
    assert caps_checks.when("2026-12-02T03:45:41+08:00").utcoffset() == timedelta(hours=8)
    assert caps_checks.when("not a time") is None and caps_checks.when(None) is None
    a = {"utc": "2026-12-02T03:00:00.000+00:00", "seconds": 4.0}
    b = {"utc": "2026-12-02T03:00:02.000+00:00", "seconds": 4.0}
    c = {"utc": "2026-12-02T03:00:05.000+00:00", "seconds": 1.0}
    assert caps_checks.overlap_pairs([a, b, c]) == 2 and caps_checks.overlap_pairs([a, c]) == 0
    calls = {"usage": {"per_call": [{"model": "gpt-5.5", "agent": None}, {"model": "gpt-4.1-mini", "agent": "w1"}]}}
    assert caps_checks.models_of(calls) == ["gpt-4.1-mini", "gpt-5.5"]
    assert caps_checks.models_of(calls, sub=True) == ["gpt-4.1-mini"] and caps_checks.models_of(calls, sub=False) == ["gpt-5.5"]
    lines = ["# FX REPORT v7", "order: 1001", "customer: Contoso GmbH", "amount: 1,250.00 EUR", "prepared-with: fx-report skill"]
    assert caps_checks.report_ok(lines) and not caps_checks.report_ok(lines[:4]) and not caps_checks.report_ok([*lines[:3], "amount: 1250 USD", lines[4]])
    assert caps_checks.GROUPS["toolfail"] == "Limits and recovery" and set(caps_checks.CHECKS) <= set(caps_checks.GROUPS)


def test_the_newest_record_of_each_test_is_used(tmp_path):
    for name, status in (("models_20261202-010000.json", "FAIL"), ("models_20261202-020000.json", "PASS"),
                         ("resume_20261202-010000.json", "PASS")):
        (tmp_path / name).write_text(json.dumps({"key": name.rsplit("_", 1)[0], "status": status}), encoding="utf-8")
    for name in ("resume_handoff_20261202-010000.json", "resume_turn2_20261202-010000.json", "evals_20261202-030000.json",
                 "summary_20261202-030000.json", "caps-run-20261202-030000.json"):
        (tmp_path / name).write_text(json.dumps({"key": "not-a-test"}), encoding="utf-8")
    latest = caps_checks.latest_records(tmp_path)
    assert sorted(latest) == ["models", "resume"] and latest["models"][1]["status"] == "PASS"
