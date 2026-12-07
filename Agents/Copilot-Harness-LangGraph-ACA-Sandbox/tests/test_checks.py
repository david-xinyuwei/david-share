"""The checks of infra/verify.ps1 (tools/checks.py) on the saved records of one real verification, and on changed copies.

tests/data/verify_full.json holds what tools/sbx.py verify --full recorded for one deployment. Each test below changes
one fact in a copy of those records and expects exactly the check that owns that fact to fail.
"""
import copy
import json
import sys
from pathlib import Path

for _d in ("agent", "harness", "tools"):
    _p = str(Path(__file__).resolve().parent.parent / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import checks

RECORDS = json.loads((Path(__file__).parent / "data" / "verify_full.json").read_text(encoding="utf-8"))["records"]
ALLOW: list[str] = []  # the default of up.ps1: the sandbox may reach no host
OTHER_URL = "https://example.com"
RATES_URL = "https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD"
MODEL_URL = "https://contoso-ai.openai.azure.com/openai/v1/models"

TURN_OK = "turn completed without an error"
RATE_TOOL = "the LangGraph agent ran its own rate tool"
IN_PROCESS = "the LangGraph agent called the Copilot harness in its own process"
ONLY_BASH = "the harness used only its bash tool, and every command it ran went to the sandbox"
READ_BACK = "the LangGraph agent read the file back from the sandbox"
PRINTED = "the harness printed the file with its shell in the sandbox"
FILE_VALUES = "every rate, amount and date in the file comes from the LangGraph agent's rate tool"
ANSWER = "answer states the rate date and the source"
NOTHING_LOCAL = "no command of the harness ran on your machine, and it left no file there"
REFUSED = "the harness's own rules refuse the command, and it never reaches the sandbox"
RAN = "with the harness approving every command, the command ran in the sandbox"
SANDBOX_403 = "the sandbox answered that request with HTTP 403"
DENIED_ROW = "the egress decision log lists the request as denied"
STOPPED_BETWEEN = "sandbox stopped and resumed between the two turns"
FILE_KEPT = "the file of turn 1 is still in the sandbox after the stop and the resume"
THREAD = "the LangGraph agent's thread went on in the new process"
SESSION = "a new process resumed the harness's session"
FROM_MEMORY = "in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up"
REPEATS = "the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1"
POLICY = "egress policy: default Deny, only the hosts you listed are allowed (none by default)"
OTHER_REFUSED = "a host that is not on the list is refused from inside the sandbox"
RATES_REFUSED = "the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox"
MODEL_REFUSED = "the model endpoint, which both agents call from your machine, is refused from inside the sandbox"


def failed(rows: list[dict]) -> list[str]:
    return [row["name"] for row in rows if row["status"] != "PASS"]


def egress(policy=None, codes=None, allow=ALLOW) -> list[dict]:
    return checks.check_egress(policy or RECORDS["egress_policy"], allow, codes or RECORDS["status_codes"], OTHER_URL, RATES_URL, MODEL_URL)


def conversation(**changed) -> list[dict]:
    parts = {**copy.deepcopy(RECORDS["conversation"]), **changed}
    return checks.check_conversation(parts["turn1"], parts["turn2"], parts["stop"], parts["resume"], parts["file_after_resume"])


def run() -> dict:
    return copy.deepcopy(RECORDS["run"])


def with_file(record: dict, change) -> dict:
    """The record with change(line) applied to the file the agent read back and to what the harness's commands printed."""
    for f in record["files_read"]:
        f["lines"] = [change(line) for line in f["lines"]]
    for t in record["harness_turns"]:
        for e in t["sandbox_execs"]:
            e["stdout"] = "\n".join(change(line) for line in e["stdout"].split("\n"))
    return record


def test_the_saved_records_pass_all_24_checks():
    rows = (egress() + checks.check_agent_turn(RECORDS["run"]) + checks.check_refused_by_harness(RECORDS["refused_by_harness"])
            + checks.check_blocked_request(RECORDS["blocked"]["record"], "example.com", RECORDS["blocked"]["new_denied_hosts"]) + conversation())
    assert failed(rows) == []
    # tools/sbx.py verify adds two checks of its own (the sandbox runs, none of its ports is open): 26 with --full
    assert len(rows) == 4 + 9 + 1 + 3 + 7
    assert checks.status_of(rows) == "PASS" and checks.status_of([]) == "FAIL"


def test_a_rate_the_rate_tool_never_returned_fails_the_file_check():
    record = run()
    real = next(line for line in record["files_read"][0]["lines"] if line.startswith("USD,")).split(",")[1]
    # the harness writes and prints a rate that the LangGraph agent's rate tool never returned
    with_file(record, lambda line: line.replace(real, "1.2345"))
    assert failed(checks.check_agent_turn(record)) == [FILE_VALUES]


def test_a_date_the_rate_tool_never_returned_fails_the_file_check():
    record = with_file(run(), lambda line: line.rsplit(",", 1)[0] + ",2020-01-01" if line.startswith(("USD,", "CNY,")) else line)
    assert failed(checks.check_agent_turn(record)) == [FILE_VALUES]


def test_a_turn_that_never_reached_the_harness_fails():
    record = run()
    record["tool_calls"] = [c for c in record["tool_calls"] if c["name"] == "convert_amount"]
    record["harness_turns"], record["files_read"] = [], []
    names = failed(checks.check_agent_turn(record))
    assert names == [IN_PROCESS, ONLY_BASH, READ_BACK, PRINTED, FILE_VALUES]  # no file: no value to trace back either


def test_rates_that_did_not_come_from_the_rate_tool_fail():
    record = run()
    record["tool_calls"] = [c for c in record["tool_calls"] if c["name"] != "convert_amount"]
    names = failed(checks.check_agent_turn(record))
    assert RATE_TOOL in names and FILE_VALUES in names and ANSWER in names  # no rate tool: no source for any value or date
    assert IN_PROCESS not in names and READ_BACK not in names


def test_a_file_without_a_row_a_file_that_was_not_printed_and_a_harness_error_fail():
    record = run()
    record["files_read"][0]["lines"] = [line for line in record["files_read"][0]["lines"] if not line.startswith("CNY,")]
    assert failed(checks.check_agent_turn(record)) == [READ_BACK]

    record = run()
    for t in record["harness_turns"]:
        for e in t["sandbox_execs"]:
            e["stdout"] = ""
    assert failed(checks.check_agent_turn(record)) == [PRINTED]

    record = run()
    record["harness_turns"][0]["errors"] = ["TimeoutError: the turn did not finish"]
    assert failed(checks.check_agent_turn(record)) == [TURN_OK, IN_PROCESS]

    record = run()
    record["errors"] = ["APIConnectionError: the model endpoint did not answer"]
    assert failed(checks.check_agent_turn(record)) == [TURN_OK]


def test_the_harness_must_run_in_the_process_of_the_langgraph_agent():
    record = run()
    record["harness_turns"][0]["pid"] = record["pid"] + 1  # a harness in another process
    assert failed(checks.check_agent_turn(record)) == [IN_PROCESS]
    record = run()
    record["harness"]["runtime"] = "sandbox"
    assert failed(checks.check_agent_turn(record)) == [IN_PROCESS]


def test_every_command_of_the_harness_must_go_to_the_sandbox():
    record = run()
    record["harness_turns"][0]["tool_calls"].append({"name": "view", "success": True, "arguments": {"path": "mdf_fx.csv"}})
    assert failed(checks.check_agent_turn(record)) == [ONLY_BASH]  # a built-in tool of the runtime ran on your machine
    record = run()
    record["harness_turns"][0]["permissions"].append({"kind": "customtool", "tool": "bash", "command": "ls", "decision": "approve"})
    assert failed(checks.check_agent_turn(record)) == [ONLY_BASH]  # an approved command that never reached the sandbox
    record = run()
    record["harness_turns"][0]["sandbox_execs"].append({"command": "ls", "exit_code": None, "stdout": "", "error": "ServiceRequestError: timeout"})
    record["harness_turns"][0]["permissions"].append({"kind": "customtool", "tool": "bash", "command": "ls", "decision": "approve"})
    assert failed(checks.check_agent_turn(record)) == [ONLY_BASH]


def test_a_command_or_a_file_on_your_machine_fails():
    record = run()
    record["runtime_shell_events"] = [{"outcome": "INACTIVE", "backend": "UNSUPPORTED"}]  # the runtime ran a shell of its own
    assert failed(checks.check_agent_turn(record)) == [NOTHING_LOCAL]
    record = run()
    record["local_entries"] = ["mdf_fx.csv"]
    assert failed(checks.check_agent_turn(record)) == [NOTHING_LOCAL]


def test_first_layer_the_harness_rules():
    refused = RECORDS["refused_by_harness"]
    assert refused["harness"]["permission_rules"] == "harness/policy.py"
    requests = [(p["tool"], p["decision"]) for p in refused["permissions"]]
    assert requests and set(requests) == {("bash", "reject")} and refused["sandbox_execs"] == []

    approved = copy.deepcopy(refused)
    for request in approved["permissions"]:
        request["decision"] = "approve"
    assert failed(checks.check_refused_by_harness(approved)) == [REFUSED]
    # the record of the run that approved every command: the command ran, so this is not a refusal
    assert failed(checks.check_refused_by_harness(RECORDS["blocked"]["record"])) == [REFUSED]


def test_second_layer_the_sandbox():
    record, hosts = RECORDS["blocked"]["record"], RECORDS["blocked"]["new_denied_hosts"]
    assert failed(checks.check_blocked_request(record, "example.com", [])) == [DENIED_ROW]
    assert failed(checks.check_blocked_request(record, "example.com", ["example.org"])) == [DENIED_ROW]

    reached = copy.deepcopy(record)
    for e in reached["sandbox_execs"]:
        e["stdout"] = e["stdout"].replace("403", "200")
    assert failed(checks.check_blocked_request(reached, "example.com", hosts)) == [SANDBOX_403]

    # curl prints the code without a line break: text that follows on the same line does not hide it
    glued = copy.deepcopy(record)
    for e in glued["sandbox_execs"]:
        e["stdout"] = "403 and more text"
    assert failed(checks.check_blocked_request(glued, "example.com", hosts)) == []

    # the harness refused the command: nothing ran, so the sandbox was never asked
    names = failed(checks.check_blocked_request(RECORDS["refused_by_harness"], "example.com", hosts))
    assert names == [RAN, SANDBOX_403]


def turn2_with(**harness) -> dict:
    """Turn 2 with fields of its harness turn changed."""
    turn2 = copy.deepcopy(RECORDS["conversation"]["turn2"])
    turn2["harness_turns"][0].update(harness)
    return turn2


def test_conversation_needs_a_new_process_that_resumed_the_session():
    parts = RECORDS["conversation"]
    same = copy.deepcopy(parts["turn2"])
    same["pid"] = parts["turn1"]["pid"]
    same["harness_turns"][0]["pid"] = parts["turn1"]["pid"]
    assert failed(conversation(turn2=same)) == [SESSION]  # turn 2 in the same process proves no resume
    fresh = copy.deepcopy(parts["turn2"])
    fresh["harness"]["resumed"] = False
    assert failed(conversation(turn2=fresh)) == [SESSION]
    assert failed(conversation(turn2=turn2_with(session_id="deal-desk-another"))) == [SESSION]


def test_conversation_needs_the_langgraph_thread_to_go_on():
    turn2 = copy.deepcopy(RECORDS["conversation"]["turn2"])
    turn2["thread_id"] = "another-thread"
    assert failed(conversation(turn2=turn2)) == [THREAD]
    turn2 = copy.deepcopy(RECORDS["conversation"]["turn2"])
    turn2["messages_before"] = 0  # a new thread starts empty
    assert failed(conversation(turn2=turn2)) == [THREAD]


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


def test_conversation_needs_the_file_after_the_resume():
    assert failed(conversation(file_after_resume=None)) == [FILE_KEPT]
    lines = list(RECORDS["conversation"]["file_after_resume"])
    assert failed(conversation(file_after_resume=lines[:-1])) == [FILE_KEPT]


def test_conversation_turn_2_must_answer_from_memory():
    parts = RECORDS["conversation"]
    used_a_tool = turn2_with(tool_calls=parts["turn1"]["harness_turns"][0]["tool_calls"])
    assert failed(conversation(turn2=used_a_tool)) == [FROM_MEMORY]
    ran_a_command = turn2_with(sandbox_execs=parts["turn1"]["harness_turns"][0]["sandbox_execs"])
    assert failed(conversation(turn2=ran_a_command)) == [FROM_MEMORY]
    # the LangGraph agent looked the rate up again instead of asking the harness what it wrote
    looked_up = copy.deepcopy(parts["turn2"])
    looked_up["tool_calls"] = parts["turn1"]["tool_calls"][:1] + looked_up["tool_calls"]
    assert failed(conversation(turn2=looked_up)) == [FROM_MEMORY]
    other_amount = turn2_with(answer="I wrote mdf_fx.csv: USD 1.00, rate date 2020-01-01.")
    assert failed(conversation(turn2=other_amount)) == [REPEATS]


def test_egress_policy_and_status_codes():
    extra = copy.deepcopy(RECORDS["egress_policy"])
    (extra.get("http") or extra).setdefault("rules", []).append({"name": "allow-host-1", "match": {"host": "example.org"}, "action": {"type": "Allow"}})
    assert failed(egress(policy=extra)) == [POLICY]

    open_policy = copy.deepcopy(RECORDS["egress_policy"])
    (open_policy.get("http") or open_policy)["defaultAction"] = "Allow"
    assert failed(egress(policy=open_policy)) == [POLICY]

    assert failed(egress(codes={**RECORDS["status_codes"], OTHER_URL: "200"})) == [OTHER_REFUSED]
    assert failed(egress(codes={**RECORDS["status_codes"], RATES_URL: "200"})) == [RATES_REFUSED]
    assert failed(egress(codes={**RECORDS["status_codes"], MODEL_URL: "401"})) == [MODEL_REFUSED]  # the sandbox reached the model endpoint

    # with a host on the list (-AllowHost), the sandbox must reach it: the rates API answers, the model endpoint asks for a token
    allowed = copy.deepcopy(RECORDS["egress_policy"])
    for i, host in enumerate(("api.frankfurter.dev", "contoso-ai.openai.azure.com"), 1):
        (allowed.get("http") or allowed).setdefault("rules", []).append({"name": f"allow-host-{i}", "match": {"host": host}, "action": {"type": "Allow"}})
    wide = ["api.frankfurter.dev", "contoso-ai.openai.azure.com"]
    reached = {**RECORDS["status_codes"], RATES_URL: "200", MODEL_URL: "401"}
    assert failed(egress(policy=allowed, codes=reached, allow=wide)) == []
    assert failed(egress(policy=allowed, allow=wide)) == [
        "the rates API, which the LangGraph agent calls from your machine, answers from inside the sandbox",
        "the model endpoint, which both agents call from your machine, refuses a call without a token from inside the sandbox"]


def test_small_helpers():
    assert checks.numbers_in("USD 1,307,280.00 at 1.0894") == {1307280.0, 1.0894}
    assert checks.has_number(1307280.0, {1307280.004}) and not checks.has_number(1.0894, {1.0895})
    assert checks.csv_rows(["currency, rate, amount, rate_date", "usd,1.1,2.00,2026-01-02", "broken row"]) == (True, {"USD": ["usd", "1.1", "2.00", "2026-01-02"]})
    assert checks.csv_rows(["rate,currency"])[0] is False and checks.csv_rows(None) == (False, {})
    assert checks.command_of({"arguments": {"command": "cat  mdf_fx.csv\n"}}) == "cat mdf_fx.csv"
    assert checks.command_of({"command": "ls -l"}) == "ls -l"  # a sandbox command row
    flat = {"defaultAction": "Deny", "rules": [{"match": {"host": "a.example"}, "action": {"type": "Allow"}},
                                                {"match": {"host": "b.example"}, "action": {"type": "Deny"}}]}
    assert checks.allowed_hosts(flat) == ["a.example"] and checks.allowed_hosts({"http": flat}) == ["a.example"]
    assert checks.text_of({"a": "é"}) == '{"a": "é"}' and checks.text_of("x") == "x"
    rate = next(c for c in RECORDS["run"]["tool_calls"] if c["name"] == "convert_amount")["result"]
    assert checks.rate_dates(RECORDS["run"]) == [rate["date"]]
    assert checks.converted(RECORDS["run"], "USD") == rate["converted"]["USD"]
    assert checks.converted({"tool_calls": []}, "USD") is None
    assert checks.host_of(MODEL_URL) == "contoso-ai.openai.azure.com"
