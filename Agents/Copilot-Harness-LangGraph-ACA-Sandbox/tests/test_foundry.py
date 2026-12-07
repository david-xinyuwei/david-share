"""The Foundry-hosted variant (tools/foundry.py): how a response of the harness hosted by Foundry is read, the two calls
into it with a fake client, and the checks of infra/foundry/verify.ps1 on the saved records of one real verification and
on changed copies.

tests/data/foundry_verify.json holds what tools/foundry.py verify recorded for one deployment. Importing tools/foundry.py
needs no Azure package.
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

for _d in ("agent", "harness", "tools"):
    _p = str(Path(__file__).resolve().parent.parent / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

if importlib.util.find_spec("pytest") is not None:
    import pytest
else:
    pytest = SimpleNamespace(raises=None)

import foundry

DATA = json.loads((Path(__file__).parent / "data" / "foundry_verify.json").read_text(encoding="utf-8"))
RECORDS = DATA["records"]
DEFINITION = "the harness agent runs on the Microsoft Copilot harness with no tool of its own, built-in web and subagents off"
TURN_OK = "turn completed without an error"
RATE_TOOL = "the LangGraph agent ran its own rate tool on your machine"
CALLED = "the LangGraph agent called the Copilot harness hosted by Foundry"
READ_BACK = "the LangGraph agent read the file back through the harness's shell"
PRINTED = "the harness printed the file with its shell"
FILE_VALUES = "every rate, amount and date in the file comes from the LangGraph agent's rate tool"
ANSWER = "answer states the rate date and the source"
THREAD = "the LangGraph agent's thread went on, on your machine"
ONE_CONVERSATION = "one Foundry conversation served every harness response of both turns"
FROM_MEMORY = "in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up"
REPEATS = "the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1"


def failed(rows: list[dict]) -> list[str]:
    return [row["name"] for row in rows if row["status"] != "PASS"]


def turns() -> tuple[dict, dict]:
    return copy.deepcopy(RECORDS["turn1"]), copy.deepcopy(RECORDS["turn2"])


class FakeOpenAI:
    """Replays saved raw responses: responses.create streams one created event and one completed event."""

    def __init__(self, raws: list[dict]):
        self.raws, self.sent = list(raws), []
        self.responses = SimpleNamespace(create=self.create)
        self.conversations = SimpleNamespace(create=lambda: SimpleNamespace(id="conv_test"))

    def create(self, conversation: str, input: str, stream: bool):
        self.sent.append((conversation, input))
        raw = self.raws.pop(0)
        final = SimpleNamespace(model_dump=lambda mode: raw)
        return iter([SimpleNamespace(type="response.created"), SimpleNamespace(type="response.completed", response=final)])


def test_a_response_is_read_as_its_tool_calls_and_its_last_message():
    raw = RECORDS["turn1"]["harness_turns"][0]["response"]
    calls = foundry.tool_calls_of(raw)
    assert [c["name"] for c in calls] == ["shell", "apply_patch", "shell"]
    printed = calls[-1]
    assert printed["arguments"]["command"] == "cat /home/session/workspace/mdf_fx.csv" and printed["success"] and printed["exit_codes"] == [0]
    # the harness appends "<shellId: n completed with exit code n>" to each shell output; the file is what comes before
    assert printed["result"].splitlines() == RECORDS["turn1"]["files_read"][0]["lines"]
    assert "<shellId" not in printed["result"] and "<shellId" in json.dumps(raw)
    assert foundry.final_text(raw).startswith("Created `/home/session/workspace/mdf_fx.csv`")


def test_a_failed_shell_command_and_a_failed_response_are_errors():
    raw = {"status": "failed", "error": {"code": "server_error"}, "output": [
        {"type": "shell_call", "call_id": "c1", "status": "completed", "action": {"commands": ["cat missing.csv"]}},
        {"type": "shell_call_output", "call_id": "c1", "output": [{"stdout": "", "stderr": "No such file", "outcome": {"exit_code": 1}}]}]}
    doc = foundry.summary_of(raw, 1.0, 0.5, "conv_test")
    assert doc["errors"] and doc["tool_calls"][0]["success"] is False and doc["tool_calls"][0]["stderr"] == "No such file"


def test_the_two_calls_go_to_the_harness_in_one_conversation():
    t1 = RECORDS["turn1"]
    client = FakeOpenAI([t1["harness_turns"][0]["response"], t1["harness_reads"][0]["response"]])
    link = foundry.FoundryLink(client, "conv_test")
    answer = link.ask_harness(t1["harness_turns"][0]["task"])
    text = link.read_file("mdf_fx.csv")
    assert answer.startswith("Created") and text.splitlines() == t1["files_read"][0]["lines"]
    assert [c for c, _ in client.sent] == ["conv_test", "conv_test"] and "cat with the file's full path" in client.sent[1][1]
    assert len(link.turns) == 1 and len(link.reads) == 1 and link.files[0]["command"] == "cat /home/session/workspace/mdf_fx.csv"


def test_read_file_takes_a_plain_name_and_needs_the_shell_output():
    link = foundry.FoundryLink(FakeOpenAI([RECORDS["turn2"]["harness_turns"][0]["response"]]), "conv_test")
    with pytest.raises(ValueError, match="pass the name only"):
        link.read_file("outputs/mdf_fx.csv")
    # an answer from memory is not a read of the file: no shell call printed it
    with pytest.raises(RuntimeError, match="did not print mdf_fx.csv with its shell"):
        link.read_file("mdf_fx.csv")


def test_all_checks_pass_on_the_saved_records():
    t1, t2 = turns()
    rows = foundry.check_definition(RECORDS["agent"]["definition"], "gpt-5.5") + foundry.check_turn(t1) + foundry.check_conversation(t1, t2)
    assert len(rows) == 13 and not failed(rows)
    assert [row["name"] for row in rows] == [c["name"] for c in DATA["checks"]]


def test_the_definition_check_fails_on_web_on_another_tool_or_no_harness():
    base = RECORDS["agent"]["definition"]
    web_on = copy.deepcopy(base)
    web_on["tools"][0]["configs"] = [c for c in web_on["tools"][0]["configs"] if c["name"] != "web"]
    extra = copy.deepcopy(base)
    extra["tools"].append({"type": "function", "name": "get_rates"})
    plain = {k: v for k, v in base.items() if k != "harness"}
    for definition in (web_on, extra, plain):
        assert failed(foundry.check_definition(definition, "gpt-5.5")) == [DEFINITION]
    assert failed(foundry.check_definition(base, "gpt-4.1-mini")) == [DEFINITION]


def test_each_check_of_turn_1_fails_when_its_fact_changes():
    t1, _ = turns()
    t1["harness_turns"][0]["status"], t1["harness_turns"][0]["errors"] = "failed", ["status 'failed'"]
    assert failed(foundry.check_turn(t1)) == [TURN_OK, CALLED]

    t1, _ = turns()
    t1["tool_calls"] = [c for c in t1["tool_calls"] if c["name"] != "convert_amount"]
    assert set(failed(foundry.check_turn(t1))) == {RATE_TOOL, FILE_VALUES, ANSWER}

    t1, _ = turns()
    t1["files_read"] = []
    assert set(failed(foundry.check_turn(t1))) == {READ_BACK, PRINTED, FILE_VALUES}

    t1, _ = turns()
    for c in t1["harness_turns"][0]["tool_calls"]:
        if c.get("shell"):
            c["result"] = ""
    assert failed(foundry.check_turn(t1)) == [PRINTED]

    t1, _ = turns()
    t1["files_read"][0]["lines"] = [line.replace("1307280.00", "1307290.00") for line in t1["files_read"][0]["lines"]]
    assert failed(foundry.check_turn(t1)) == [FILE_VALUES]  # the printed check compares currency and rate only

    t1, _ = turns()
    t1["answer"] = t1["answer"].replace("European Central Bank", "the bank").replace("ECB", "the bank")
    assert failed(foundry.check_turn(t1)) == [ANSWER]


def test_each_check_of_turn_2_fails_when_its_fact_changes():
    t1, t2 = turns()
    t2["harness_turns"][0]["tool_calls"] = [{"name": "shell", "shell": True, "success": True, "result": "1307280.00"}]
    assert failed(foundry.check_conversation(t1, t2)) == [FROM_MEMORY]

    t1, t2 = turns()
    t2["harness_turns"][0]["conversation"] = "conv_other"
    assert failed(foundry.check_conversation(t1, t2)) == [ONE_CONVERSATION]

    t1, t2 = turns()
    t2["thread_id"] = "00000000-0000-4000-8000-000000000002"
    assert failed(foundry.check_conversation(t1, t2)) == [THREAD]

    t1, t2 = turns()
    t2["harness_turns"][0]["answer"] = "I wrote a file."
    assert failed(foundry.check_conversation(t1, t2)) == [REPEATS]

    t1, t2 = turns()
    t2["tool_calls"].append({"name": "convert_amount", "success": True, "result": {}})
    assert failed(foundry.check_conversation(t1, t2)) == [FROM_MEMORY]
