"""The checks of infra/verify.ps1 (app/checks.py) on the saved records of one real verification, and on changed copies.

tests/data/verify_full.json holds what tools/sbx.py verify --full recorded for one deployment. Each test below changes
one fact in a copy of those records and expects exactly the check that owns that fact to fail.
"""
import copy
import json
from pathlib import Path

import checks

RECORDS = json.loads((Path(__file__).parent / "data" / "verify_full.json").read_text(encoding="utf-8"))["records"]
ALLOW = ["contoso-ai.openai.azure.com", "api.frankfurter.dev"]
OTHER_URL = "https://example.com"
RATES_URL = "https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD"
MODEL_URL = "https://contoso-ai.openai.azure.com/openai/v1/models"

FILE_VALUES = "every rate, amount and date in the file comes from FX Desk's answer"
SAME_PROCESS = "turn 2 was served by the same process"
STOPPED_BETWEEN = "sandbox stopped and resumed between the two turns"
POLICY = "egress policy: default Deny, only the model endpoint and the listed hosts allowed"
REFUSED = "the harness's own rules refuse the request and the command does not run"
SANDBOX_403 = "the sandbox answered that request with HTTP 403"
DENIED_ROW = "the egress decision log lists the request as denied"


def failed(rows: list[dict]) -> list[str]:
    return [row["name"] for row in rows if row["status"] != "PASS"]


def egress(policy=None, codes=None) -> list[dict]:
    return checks.check_egress(policy or RECORDS["egress_policy"], ALLOW, codes or RECORDS["status_codes"], OTHER_URL, RATES_URL, MODEL_URL)


def conversation(**changed) -> list[dict]:
    parts = {**copy.deepcopy(RECORDS["conversation"]), **changed}
    return checks.check_conversation(parts["turn1"], parts["turn2"], parts["stop"], parts["resume"])


def test_the_saved_records_pass_all_21_checks():
    rows = (egress() + checks.check_run(RECORDS["run"]) + checks.check_refused_by_harness(RECORDS["refused_by_harness"])
            + checks.check_blocked_request(RECORDS["blocked"]["record"], "example.com", RECORDS["blocked"]["new_denied_hosts"]) + conversation())
    assert failed(rows) == []
    # tools/sbx.py verify adds two checks of its own (the sandbox runs, none of its ports is open): 23 with --full
    assert len(rows) == 4 + 8 + 1 + 3 + 5
    assert checks.status_of(rows) == "PASS" and checks.status_of([]) == "FAIL"


def test_a_rate_fx_desk_never_gave_fails_the_file_check():
    record = copy.deepcopy(RECORDS["run"])
    real = next(line for line in record["file"]["lines"] if line.startswith("USD,")).split(",")[1]
    # the harness writes and prints a rate that is not in FX Desk's answer
    record["file"]["lines"] = [line.replace(real, "1.2345") for line in record["file"]["lines"]]
    for call in record["tool_calls"]:
        if call.get("shell"):
            call["result"] = call["result"].replace(real, "1.2345")
    assert failed(checks.check_run(record)) == [FILE_VALUES]


def test_a_date_fx_desk_never_gave_fails_the_file_check():
    record = copy.deepcopy(RECORDS["run"])
    record["file"]["lines"] = [line.rsplit(",", 1)[0] + ",2020-01-01" if line.startswith(("USD,", "CNY,")) else line for line in record["file"]["lines"]]
    assert failed(checks.check_run(record)) == [FILE_VALUES]


def test_a_turn_that_never_reached_the_langgraph_agent_fails():
    record = copy.deepcopy(RECORDS["run"])
    record["tool_calls"] = [call for call in record["tool_calls"] if call["name"] != "ask_fx_desk"]
    record["fx_desk_calls"], record["langgraph_log"] = [], []
    names = failed(checks.check_run(record))
    assert "harness called FX Desk through the in-process tool" in names
    assert "the LangGraph graph ran its own rate tool" in names
    assert FILE_VALUES in names  # with no answer of FX Desk, no value in the file has a source


def test_a_missing_file_a_file_that_was_not_printed_and_a_turn_error_fail():
    record = copy.deepcopy(RECORDS["run"])
    del record["file"]
    assert "file written in the workspace with USD and CNY rows" in failed(checks.check_run(record))

    record = copy.deepcopy(RECORDS["run"])
    for call in record["tool_calls"]:
        if call.get("shell"):
            call["result"] = ""
    assert failed(checks.check_run(record)) == ["file printed with the shell"]

    record = copy.deepcopy(RECORDS["run"])
    record["errors"] = ["TimeoutError: the turn did not finish"]
    assert failed(checks.check_run(record)) == ["turn completed without an error"]


def test_first_layer_the_harness_rules():
    refused = RECORDS["refused_by_harness"]
    assert refused["permission_handler"] == "workspace-only" and any(p["decision"] == "reject" for p in refused["permissions"])

    approved = copy.deepcopy(refused)
    for request in approved["permissions"]:
        request["decision"] = "approve"
    assert failed(checks.check_refused_by_harness(approved)) == [REFUSED]
    # the record of the run that approved everything: the command ran, so this is not a refusal
    assert failed(checks.check_refused_by_harness(RECORDS["blocked"]["record"])) == [REFUSED]


def test_second_layer_the_sandbox():
    record, hosts = RECORDS["blocked"]["record"], RECORDS["blocked"]["new_denied_hosts"]
    assert failed(checks.check_blocked_request(record, "example.com", [])) == [DENIED_ROW]
    assert failed(checks.check_blocked_request(record, "example.com", ["example.org"])) == [DENIED_ROW]

    reached = copy.deepcopy(record)
    for call in reached["tool_calls"]:
        call["result"] = call["result"].replace("403", "200")
    assert failed(checks.check_blocked_request(reached, "example.com", hosts)) == [SANDBOX_403]

    # curl prints the code without a line break: text that follows on the same line does not hide it
    glued = copy.deepcopy(record)
    for call in glued["tool_calls"]:
        call["result"] = "403<shellId: 0 completed with exit code 0>"
    assert failed(checks.check_blocked_request(glued, "example.com", hosts)) == []

    # the harness refused the command: nothing ran, so the sandbox was never asked
    names = failed(checks.check_blocked_request(RECORDS["refused_by_harness"], "example.com", hosts))
    assert "with the harness approving every request, the agent's shell command ran" in names and SANDBOX_403 in names


def test_conversation_another_process_or_a_restarted_one_fails():
    turn2 = copy.deepcopy(RECORDS["conversation"]["turn2"])
    turn2["pid"] += 1
    assert failed(conversation(turn2=turn2)) == [SAME_PROCESS]

    turn2 = copy.deepcopy(RECORDS["conversation"]["turn2"])
    turn2["turn"] = 1  # a process that started again counts its turns from 1
    assert failed(conversation(turn2=turn2)) == [SAME_PROCESS]

    turn2 = copy.deepcopy(RECORDS["conversation"]["turn2"])
    turn2["process_started_utc"] = "2020-01-01T00:00:00+00:00"
    assert failed(conversation(turn2=turn2)) == [SAME_PROCESS]


def test_conversation_needs_the_stop_between_the_turns():
    parts = RECORDS["conversation"]
    never_stopped = {**parts["stop"], "state_after": "Running"}
    assert failed(conversation(stop=never_stopped)) == [STOPPED_BETWEEN]
    # the stop began before turn 1 was answered
    early = {**parts["stop"], "started_utc": "2020-01-01T00:00:00.000+00:00"}
    assert failed(conversation(stop=early)) == [STOPPED_BETWEEN]
    # turn 2 was sent before the sandbox ran again
    turn2 = {**copy.deepcopy(parts["turn2"]), "controller_sent_utc": parts["stop"]["finished_utc"]}
    assert failed(conversation(turn2=turn2)) == [STOPPED_BETWEEN]


def test_conversation_turn_2_must_answer_from_memory():
    parts = RECORDS["conversation"]
    with_tool = {**copy.deepcopy(parts["turn2"]), "tool_calls": parts["turn1"]["tool_calls"]}
    assert failed(conversation(turn2=with_tool)) == ["turn 2 called no tool"]
    other_amount = {**copy.deepcopy(parts["turn2"]), "answer": "I gave USD 1.00, with the rate date 2020-01-01."}
    assert failed(conversation(turn2=other_amount)) == ["turn 2 repeats the USD amount and the rate date of turn 1"]


def test_egress_policy_and_status_codes():
    extra = copy.deepcopy(RECORDS["egress_policy"])
    rules = (extra.get("http") or extra)["rules"]
    rules.append({"name": "allow-host-2", "match": {"host": "example.org"}, "action": {"type": "Allow"}})
    assert failed(egress(policy=extra)) == [POLICY]

    open_policy = copy.deepcopy(RECORDS["egress_policy"])
    (open_policy.get("http") or open_policy)["defaultAction"] = "Allow"
    assert failed(egress(policy=open_policy)) == [POLICY]

    assert failed(egress(codes={**RECORDS["status_codes"], OTHER_URL: "200"})) == ["a host that is not on the list is refused from inside the sandbox"]
    assert failed(egress(codes={**RECORDS["status_codes"], RATES_URL: "403"})) == ["the rates API answers from inside the sandbox"]
    assert failed(egress(codes={**RECORDS["status_codes"], MODEL_URL: "200"})) == [
        "the model endpoint is reachable from inside and refuses a call without a token"]


def test_small_helpers():
    assert checks.numbers_in("USD 1,307,280.00 at 1.0894") == {1307280.0, 1.0894}
    assert checks.has_number(1307280.0, {1307280.004}) and not checks.has_number(1.0894, {1.0895})
    assert checks.csv_rows(["currency, rate, amount, rate_date", "usd,1.1,2.00,2026-01-02", "broken row"]) == (True, {"USD": ["usd", "1.1", "2.00", "2026-01-02"]})
    assert checks.csv_rows(["rate,currency"])[0] is False and checks.csv_rows(None) == (False, {})
    assert checks.command_of({"arguments": {"command": "cat  mdf_fx.csv\n"}}) == "cat mdf_fx.csv"
    flat = {"defaultAction": "Deny", "rules": [{"match": {"host": "a.example"}, "action": {"type": "Allow"}},
                                                {"match": {"host": "b.example"}, "action": {"type": "Deny"}}]}
    assert checks.allowed_hosts(flat) == ["a.example"] and checks.allowed_hosts({"http": flat}) == ["a.example"]
    assert checks.clock_gap({"wall_uptime_seconds": 31.9, "monotonic_uptime_seconds": 13.1}) == 18.8 and checks.clock_gap({}) is None
