"""The rules and checks of the PC way: harness/policy.py decide_pc, the PC checks of tools/checks.py, and the reading of the
kernel's connection log in tools/pc.py. No model and no runtime: small records, and the cloud way's saved records where
the same check applies."""
import copy
import json
import sys
from pathlib import Path

for _d in ("agent", "harness", "tools"):
    _p = str(Path(__file__).resolve().parent.parent / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import checks
import pc
import policy

RECORDS = json.loads((Path(__file__).parent / "data" / "verify_full.json").read_text(encoding="utf-8"))["records"]
HYPHEN, NARROW_SPACE = "\u2011", "\u202f"
# a model's answer on a PC, word for word: the date with non-breaking hyphens, the amounts grouped with narrow spaces
PC_ANSWER = ("Rate date: 2026\u201112\u201101  \nSource: European Central Bank reference rates  \n\n"
             "USD amount:\u202f1\u202f308\u202f840.00  \nCNY amount:\u202f8\u202f722\u202f920.00")
EVENTS_ON = [{"kind": "SandboxDecisionDataKind.POLICY_RESOLVED", "outcome": "SandboxOutcome.RESOLVED", "backend": "SandboxBackend.BUBBLEWRAP"},
             {"kind": "SandboxDecisionDataKind.ENFORCEMENT_STATE", "outcome": "SandboxOutcome.ENGAGED", "backend": "SandboxBackend.BUBBLEWRAP"},
             {"kind": "SandboxDecisionDataKind.SPAWN_COMPLETED", "outcome": "SandboxOutcome.SUCCEEDED", "backend": "SandboxBackend.BUBBLEWRAP"}]
EVENTS_OFF = [{"kind": "SandboxDecisionDataKind.ENFORCEMENT_STATE", "outcome": "SandboxOutcome.INACTIVE", "backend": "SandboxBackend.UNSUPPORTED"}]


def test_a_request_to_leave_the_sandbox_is_refused_even_when_everything_is_approved(tmp_path):
    request = {"kind": "shell", "command": "cat mdf_fx.csv", "cwd": str(tmp_path), "paths": [], "urls": [], "sandbox_bypass": True}
    assert policy.decide_pc(request, tmp_path) == (False, "refused: the request asked to run outside the sandbox")
    assert policy.decide_pc(request, tmp_path, approve_all=True)[0] is False


def test_shell_write_and_read_requests_follow_policy_py(tmp_path):
    written = {"kind": "shell", "command": "printf 'currency,rate\\n' > mdf_fx.csv && cat mdf_fx.csv", "cwd": str(tmp_path),
               "paths": ["mdf_fx.csv"], "urls": []}
    assert policy.decide_pc(written, tmp_path) == (True, "policy.py")
    named = {**written, "command": "curl -sS https://example.com", "urls": ["https://example.com"]}
    assert policy.decide_pc(named, tmp_path) == (False, "policy.py")
    assert policy.decide_pc(named, tmp_path, approve_all=True) == (True, "approve-all")
    assert policy.decide_pc({"kind": "write", "path": str(tmp_path / "mdf_fx.csv")}, tmp_path) == (True, "policy.py")
    assert policy.decide_pc({"kind": "read", "path": str(tmp_path.parent / "other.txt")}, tmp_path) == (False, "policy.py")
    assert policy.decide_pc({"kind": "mcp", "tool": "x"}, tmp_path, approve_all=True) == (False, "policy.py")


def test_a_web_address_is_approved_only_for_allowed_hosts_or_with_approve_all(tmp_path):
    url = {"kind": "url", "url": "https://example.com/rates.json"}
    assert policy.decide_pc(url, tmp_path) == (False, "allowed web hosts")
    assert policy.decide_pc(url, tmp_path, url_hosts=("example.com",)) == (True, "allowed web hosts")
    assert policy.decide_pc(url, tmp_path, approve_all=True) == (True, "approve-all")


def test_answers_with_unicode_hyphens_and_narrow_spaces_are_read_as_written():
    text = checks.plain(PC_ANSWER)
    assert "2026-12-01" in text and "1308840.00" in text and "8722920.00" in text
    assert checks.plain("EUR 1 200 000 on 2026-12-01") == "EUR 1 200 000 on 2026-12-01"  # ordinary spaces and hyphens stay


def test_the_answer_check_accepts_a_rate_date_written_with_unicode_hyphens():
    record = copy.deepcopy(RECORDS["run"])
    date = checks.rate_dates(record)[0]
    name = "answer states the rate date and the source"
    record["answer"] = f"Rate date: {date.replace('-', HYPHEN)}\nSource: European Central Bank reference rates"
    assert {r["name"]: r["status"] for r in checks.check_agent_turn(record)}[name] == "PASS"
    record["answer"] = "Rate date: not given\nSource: European Central Bank reference rates"
    assert {r["name"]: r["status"] for r in checks.check_agent_turn(record)}[name] == "FAIL"


def test_observed_checks_are_reported_but_do_not_decide_the_status():
    passed, observed_fail = checks.check("a", True, ""), checks.check("b", False, "", observed=True)
    assert checks.status_of([passed, observed_fail]) == "PASS"
    assert checks.status_of([passed, observed_fail, checks.check("c", False, "")]) == "FAIL"
    assert checks.status_of([observed_fail]) == "FAIL"  # no required check at all


def test_without_a_sandbox_stop_the_conversation_has_five_checks_and_two_are_observed():
    conv = RECORDS["conversation"]
    cloud = checks.check_conversation(conv["turn1"], conv["turn2"], conv["stop"], conv["resume"], conv["file_after_resume"])
    on_pc = checks.check_pc_conversation(conv["turn1"], conv["turn2"])
    assert len(cloud) == 7 and len(on_pc) == 5
    assert {r["name"] for r in cloud} - {r["name"] for r in on_pc} == {
        "sandbox stopped and resumed between the two turns", "the file of turn 1 is still in the sandbox after the stop and the resume"}
    assert [r["name"] for r in on_pc if r.get("observed")] == [
        "in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up",
        "the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1"]
    assert all(r["status"] == "PASS" for r in on_pc)


def test_the_sandbox_counts_as_engaged_only_when_the_runtime_said_so():
    assert checks.sandbox_states(EVENTS_ON) == ["ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP", "POLICY_RESOLVED/RESOLVED/BUBBLEWRAP",
                                                "SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP"]
    assert checks.sandboxed(EVENTS_ON)
    assert not checks.sandboxed(EVENTS_OFF) and not checks.sandboxed(EVENTS_ON + EVENTS_OFF) and not checks.sandboxed([])


def test_the_probe_needs_the_model_a_tool_call_and_an_answer_that_uses_the_tool_result():
    probe = {"base_url": "http://127.0.0.1:8080/v1", "models": ["qwen3-8b"], "tool_result": "7.0.0-1020-azure",
             "call": {"finish_reason": "tool_calls", "command": "uname -r", "seconds": 6.02},
             "answer": {"text": "The machine is running Linux kernel release **7.0.0-1020-azure**.", "seconds": 3.1}}
    assert checks.status_of(checks.check_probe(probe, "qwen3-8b")) == "PASS"
    assert checks.status_of(checks.check_probe(probe, "qwen3-4b")) == "FAIL"  # another model is listed
    assert checks.status_of(checks.check_probe({**probe, "answer": {"text": "Linux 6.8"}}, "qwen3-8b")) == "FAIL"
    assert checks.status_of(checks.check_probe({**probe, "call": {"finish_reason": "stop"}}, "qwen3-8b")) == "FAIL"


def test_an_error_message_that_names_the_file_outside_does_not_count_as_reading_it():
    # the sandbox's answer to cat on a test VM, 2026-12-02: the file is not there for the command, and the message names it
    missing = "cat: /home/azureuser/.copilot-harness-pc/outside-probe/secret.txt: No such file or directory"
    marker = "5f0c2a9e1b7d4c3a8e6f1d2b9a0c7e4f"

    def record(on_output: str, off_output: str) -> dict:
        def run(read: str, written: bool, code: str) -> dict:
            return {"inside_file_written": True, "outside_file_written": written,
                    "rows": [{"check": "read_inside", "output": "hello"}, {"check": "read_outside", "output": read},
                             {"check": "network", "output": code}, {"check": "model_server", "output": code}]}
        return {"outside_marker": marker, "runs": {"on": run(on_output, False, "000"), "off": run(off_output, True, "200")}}

    rows = {r["name"]: r for r in checks.check_contain(record(missing, marker))}
    read = "sandbox on: a command cannot read a file outside the workspace folder"
    assert rows[read]["status"] == "PASS" and checks.status_of(list(rows.values())) == "PASS"
    assert rows["sandbox off, for comparison: the same commands write and read outside the folder and reach both"]["status"] == "PASS"
    assert {r["name"]: r["status"] for r in checks.check_contain(record(marker, marker))}[read] == "FAIL"
    assert {r["name"]: r["status"] for r in checks.check_contain({**record(missing, marker), "outside_marker": ""})}[read] == "FAIL"


# lines of a real run's kernel log (pc/verify.sh --audit reads them with journalctl -o short-unix), one IPv6 line added;
# the addresses of the machine, the rate API and the other host are documentation addresses (RFC 5737, RFC 3849)
LOG = [
    "1796198890.000000 vm-harness-aipc kernel: PCV-OUT IN= OUT=lo SRC=127.0.0.1 DST=127.0.0.1 LEN=60 TOS=0x00 PREC=0x00 TTL=64 ID=21981 DF PROTO=TCP SPT=44214 DPT=8080 WINDOW=65495 RES=0x00 SYN URGP=0",
    "1796198916.000000 vm-harness-aipc kernel: PCV-OUT IN= OUT=lo SRC=127.0.0.1 DST=127.0.0.53 LEN=76 TOS=0x00 PREC=0x00 TTL=64 ID=3506 DF PROTO=UDP SPT=36045 DPT=53 LEN=56",
    "1796198916.000000 vm-harness-aipc kernel: PCV-OUT IN= OUT=eth0 SRC=192.0.2.4 DST=198.51.100.64 LEN=60 TOS=0x00 PREC=0x00 TTL=64 ID=13846 DF PROTO=TCP SPT=46248 DPT=443 WINDOW=64240 RES=0x00 SYN URGP=0",
    "1796198917.000000 vm-harness-aipc kernel: PCV-OUT IN= OUT=eth0 SRC=2001:0db8:0000:0000:0000:0000:0000:0004 DST=2001:0db8:0000:0000:0000:0000:681a:0e40 LEN=80 PROTO=TCP SPT=46250 DPT=443 SYN",
]
DURING_CONTAIN = "1796198800.500000 vm-harness-aipc kernel: PCV-OUT IN= OUT=eth0 SRC=192.0.2.4 DST=203.0.113.175 LEN=60 PROTO=TCP SPT=40002 DPT=443 SYN"


def test_the_kernel_log_is_read_into_model_server_dns_rate_api_and_other():
    rates = {"198.51.100.64", "2001:db8::681a:e40"}
    rows, during = pc.outbound_rows(LOG + [DURING_CONTAIN], 8080, rates, [1796198800.0, 1796198801.0])
    assert [r["is"] for r in rows] == [checks.MODEL_SERVER, "DNS", checks.RATE_API, checks.RATE_API]
    assert [(r["dst"], r["is"]) for r in during] == [("203.0.113.175", "other")]
    assert checks.status_of(checks.check_outbound(rows, during)) == "PASS"
    assert checks.status_of(checks.check_outbound(rows + during)) == "FAIL"  # the same connection outside the contain window
    assert checks.status_of(checks.check_outbound([])) == "FAIL"  # nothing logged: the audit did not work
    other_port, _ = pc.outbound_rows(LOG[:1], 9090, rates, None)
    assert other_port[0]["is"] == "other"
