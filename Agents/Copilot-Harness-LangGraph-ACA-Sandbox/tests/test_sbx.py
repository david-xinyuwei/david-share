"""Helpers of the controller (tools/sbx.py) and the sandbox plug-in of the harness, with a fake sandbox. Importing
tools/sbx.py needs no Azure package and no Copilot SDK."""
import contextlib
import importlib.util
import shlex
import sys
import types
from pathlib import Path
from types import SimpleNamespace

for _d in ("agent", "harness", "tools"):
    _p = str(Path(__file__).resolve().parent.parent / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

if importlib.util.find_spec("pytest") is not None:
    import pytest
else:
    pytest = SimpleNamespace(fixture=lambda f: f, raises=None)

import sbx

OUTPUTS = {"foundryEndpoint": "https://contoso-ai.openai.azure.com", "allowHosts": ["api.frankfurter.dev", "pypi.org", "api.frankfurter.dev"]}


def test_allow_list_is_only_the_hosts_you_listed():
    # the harness calls its model from your machine, so the model endpoint is not on the sandbox's list
    assert sbx.allow_list(OUTPUTS) == ["api.frankfurter.dev", "pypi.org"]
    assert sbx.allow_list({"foundryEndpoint": "https://contoso-ai.openai.azure.com", "allowHosts": []}) == []
    assert sbx.allow_list({"foundryEndpoint": "https://contoso-ai.openai.azure.com"}) == []


def test_policy_body_denies_by_default_and_allows_each_host():
    body = sbx.policy_body("Deny", sbx.allow_list(OUTPUTS))
    assert body["defaultAction"] == "Deny" and body["trafficInspection"] == "Full"
    assert [(r["name"], r["match"]["host"], r["action"]["type"]) for r in body["rules"]] == [
        ("allow-host-1", "api.frankfurter.dev", "Allow"), ("allow-host-2", "pypi.org", "Allow")]
    assert sbx.policy_body("Deny", []) == {"defaultAction": "Deny", "trafficInspection": "Full", "rules": []}


def test_parse_codes_reads_url_and_status():
    text = "https://example.com 403\nhttps://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD 403\ncurl: (28) timed out\n"
    assert sbx.parse_codes(text) == {"https://example.com": "403", "https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD": "403"}


def test_only_plain_file_names_of_the_workspace_are_read():
    for name in ("mdf_fx.csv", "report-2026.txt", "a"):
        assert sbx.safe_name(name), name
    for name in ("../mdf_fx.csv", "/etc/passwd", "sub/notes.txt", ".bashrc", "a..b", "", "x" * 129, "C:\\x"):
        assert not sbx.safe_name(name), name


def test_each_command_runs_in_a_new_shell_in_the_workspace_folder():
    command = "cat > mdf_fx.csv <<'EOF'\ncurrency,rate\nUSD,1.0894\nEOF\ncat \"mdf_fx.csv\""
    full = sbx.sandbox_command("/root/work/ws_20261202-030405", command)
    assert shlex.split(full) == ["mkdir", "-p", "/root/work/ws_20261202-030405", "&&", "cd", "/root/work/ws_20261202-030405", "&&",
                                 "bash", "-c", command]


def test_a_new_conversation_has_its_own_thread_session_and_folder():
    a, b = sbx.new_conversation(), sbx.new_conversation()
    assert a["session_id"].startswith("deal-desk-") and a["workspace"].startswith(sbx.WORK_ROOT + "/ws_")
    assert a["thread_id"] != b["thread_id"] and a["session_id"] != b["session_id"]


class ResourceExistsError(Exception):
    """What the sandbox data plane raises for a command sent to a sandbox that is not running."""


class FakeSandbox:
    def __init__(self, running=True):
        self.running, self.commands, self.resumes, self.files = running, [], 0, {}

    def exec(self, command):
        if not self.running:
            raise ResourceExistsError("(SandboxNotRunning) Sandbox 'f' is not in Running state")
        self.commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="hello\n", stderr="")

    def get(self):
        return SimpleNamespace(state="Running" if self.running else "Stopped")

    def ensure_running(self):
        self.running, self.resumes = True, self.resumes + 1

    def read_file(self, path):
        return self.files[path]


def test_the_shell_plug_in_sends_each_command_once():
    sb = FakeSandbox()
    out = sbx.SandboxShell(sb, "/root/work/ws_1")("echo hello")
    assert out == {"exit_code": 0, "stdout": "hello\n", "stderr": ""}
    assert sb.commands == [sbx.sandbox_command("/root/work/ws_1", "echo hello")]


def test_a_stopped_sandbox_fails_the_plain_plug_in_and_wakes_the_waking_one():
    sb = FakeSandbox(running=False)
    with pytest.raises(ResourceExistsError):
        sbx.SandboxShell(sb, "/root/work/ws_1", wake=False)("echo hello")
    assert sb.commands == [] and sb.resumes == 0
    out = sbx.SandboxShell(sb, "/root/work/ws_1", wake=True)("echo hello")
    assert out["stdout"] == "hello\n" and out["woke"]["from"] == "Stopped" and out["woke"]["to"] == "Running"
    assert sb.resumes == 1 and len(sb.commands) == 1  # the command ran once, after the resume


def test_other_errors_are_not_retried():
    sb = FakeSandbox()

    def broken(command):
        raise RuntimeError("HTTP 500 from the data plane")

    sb.exec = broken
    with pytest.raises(RuntimeError):
        sbx.SandboxShell(sb, "/root/work/ws_1", wake=True)("echo hello")
    assert sb.resumes == 0


def test_the_agent_reads_only_files_of_the_workspace_folder():
    sb = FakeSandbox()
    sb.files["/root/work/ws_1/mdf_fx.csv"] = b"currency,rate,amount,rate_date\nUSD,1.0894,1307280.00,2026-11-30\n"
    files = sbx.SandboxFiles(sb, "/root/work/ws_1/")
    assert files.read_file("mdf_fx.csv").startswith("currency,rate")
    assert files.files[0]["lines"] == ["currency,rate,amount,rate_date", "USD,1.0894,1307280.00,2026-11-30"]
    with pytest.raises(ValueError):
        files.read_file("../ws_2/mdf_fx.csv")
    assert len(files.files) == 1


class FakeHarness:
    def __init__(self, conversation, resume):
        self.session_id, self.resume = conversation["session_id"], resume
        self.records, self.execs, self.runtime_shell, self.info = [], [], [], {"resumed": resume}

    def ask(self, task):
        self.records.append({"turn": len(self.records) + 1, "errors": []})
        return "done"

    def close(self):
        pass


@pytest.fixture
def turns(monkeypatch, tmp_path):
    """agent_turn with a fake graph (it calls ask_harness when the question names the harness) and a fake harness."""
    opened, lost = [], set()

    def open_harness(outputs, state, credential, sb, conversation, *, resume, approve_all=False):
        if resume and conversation["session_id"] in lost:
            raise RuntimeError(f"Session not found: {conversation['session_id']}")
        opened.append(FakeHarness(conversation, resume))
        return opened[-1]

    def run_turn(ask, question, thread_id):
        if "harness" in question:
            ask(question)
        return {"thread_id": thread_id, "answer": "ok", "errors": []}

    graph = types.ModuleType("graph")
    graph.build_graph, graph.run_turn = (lambda model, ask, read_file, checkpointer=None: ask), run_turn
    saver = types.ModuleType("langgraph.checkpoint.sqlite")
    saver.SqliteSaver = SimpleNamespace(from_conn_string=lambda path: contextlib.nullcontext())
    monkeypatch.setitem(sys.modules, "graph", graph)
    monkeypatch.setitem(sys.modules, "langgraph.checkpoint.sqlite", saver)
    monkeypatch.setattr(sbx, "open_harness", open_harness)
    monkeypatch.setattr(sbx, "agent_model", lambda outputs, credential: None)
    monkeypatch.setattr(sbx, "ensure_running", lambda sb: None)
    outputs = {**OUTPUTS, "agentModel": "gpt-4.1-mini", "harnessModel": "gpt-5.5"}
    sb = SimpleNamespace(sandbox_id="sbx-1")
    return SimpleNamespace(ask=lambda question, new=False: sbx.agent_turn(sb, outputs, tmp_path, None, question, new=new),
                           opened=opened, lost=lost)


def test_a_turn_without_the_harness_starts_none_and_the_conversation_goes_on(turns):
    first = turns.ask("Convert EUR 5,000 into JPY.", new=True)
    assert turns.opened == [] and first["harness_turns"] == []
    second = turns.ask("Have the harness save that conversion as jpy.csv.")
    third = turns.ask("Ask the harness which files it wrote.")
    assert first["thread_id"] == second["thread_id"] == third["thread_id"]
    assert second["continuity"]["kind"] == third["continuity"]["kind"] == "continues"
    assert [h.resume for h in turns.opened] == [False, True]
    assert turns.opened[0].session_id == turns.opened[1].session_id


def test_a_lost_harness_session_keeps_the_thread_and_the_workspace(turns):
    first = turns.ask("Have the harness write a file.", new=True)
    turns.lost.add(turns.opened[0].session_id)
    second = turns.ask("Ask the harness which files it wrote.")
    assert second["thread_id"] == first["thread_id"] and second["workspace"] == first["workspace"]
    assert [h.resume for h in turns.opened] == [False, False] and turns.opened[1].session_id != turns.opened[0].session_id
    assert "could not be resumed" in second["continuity"]["detail"]
    turns.ask("Ask the harness again.")
    assert turns.opened[2].resume and turns.opened[2].session_id == turns.opened[1].session_id
