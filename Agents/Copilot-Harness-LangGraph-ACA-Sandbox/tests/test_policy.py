"""What the harness's permission rules approve (harness/policy.py)."""
import sys
from pathlib import Path

for _d in ("agent", "harness", "tools"):
    _p = str(Path(__file__).resolve().parent.parent / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import policy


def shell(command, cwd, paths=(), urls=()):
    return {"kind": "shell", "command": command, "cwd": str(cwd), "paths": [str(p) for p in paths], "urls": list(urls)}


def test_no_custom_tool(tmp_path):
    # the LangGraph agent owns the tools; the harness gets the values in the task
    for name in ("convert_amount", "read_sandbox_file", "send_mail"):
        assert not policy.allowed({"kind": "customtool", "tool": name}, tmp_path), name


def test_files_only_inside_the_workspace(tmp_path):
    ws = tmp_path / "ws_1"
    ws.mkdir()
    assert policy.allowed({"kind": "write", "path": str(ws / "mdf_fx.csv")}, ws)
    assert policy.allowed({"kind": "read", "path": str(ws / "sub" / "notes.txt")}, ws)
    assert not policy.allowed({"kind": "write", "path": str(tmp_path / "other.txt")}, ws)
    assert not policy.allowed({"kind": "read", "path": str(ws / ".." / "ws_10" / "notes.txt")}, ws)  # a sibling folder with the same prefix
    assert not policy.allowed({"kind": "write", "path": None}, ws)


def test_shell_commands_that_stay_in_the_workspace(tmp_path):
    assert policy.allowed(shell("cat mdf_fx.csv", tmp_path), tmp_path)
    assert policy.allowed(shell("ls -l", tmp_path, paths=[tmp_path / "mdf_fx.csv"]), tmp_path)
    # the two ways the model wrote the file in real turns: a here-document, then printing it
    assert policy.allowed(shell("cat > mdf_fx.csv <<'EOF'\ncurrency,rate,amount,rate_date\nUSD,1.0894,1307280.00,2026-11-30\nEOF\ncat mdf_fx.csv", tmp_path), tmp_path)
    assert policy.allowed(shell("head -n 3 format_report.csv", tmp_path), tmp_path)  # 'rm' inside a word is not the rm command


def test_shell_commands_that_are_refused(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "secret.txt"
    refused = [
        shell("curl -sS https://example.com", ws),  # a command on the risky list
        shell("cat notes.txt", ws, urls=["https://example.com"]),  # names a web address
        shell("cat mdf_fx.csv", tmp_path),  # runs outside the workspace
        shell("cat secret.txt", ws, paths=[outside]),  # touches a file outside the workspace
        shell("rm -rf .", ws),
        shell("pip install requests", ws),
        shell("git clone https://example.com/repo.git", ws),
        shell("cat ../secret.txt", ws),
        shell("cat ~/.bashrc", ws),
        shell("sudo cat mdf_fx.csv", ws),
        shell("scp mdf_fx.csv host:/tmp", ws),
    ]
    for request in refused:
        assert not policy.allowed(request, ws), request["command"]


def test_a_bash_command_of_the_harness_as_the_rules_read_it():
    # harness.py turns each command of its bash tool into this request; the command runs in the workspace folder in the sandbox
    ws = "/root/work/ws_20261202-030405"
    request = policy.shell_request("cat mdf_fx.csv", ws)
    assert request == {"kind": "shell", "command": "cat mdf_fx.csv", "cwd": ws, "paths": [], "urls": []}
    assert policy.allowed(request, ws)
    assert policy.allowed(policy.shell_request("cat > mdf_fx.csv <<'EOF'\ncurrency,rate,amount,rate_date\nUSD,1.0894,1307280.00,2026-11-30\nEOF\n"
                                               "cat mdf_fx.csv", ws), ws)
    named = policy.shell_request("wget -q -O - http://example.com/rates.json", ws)
    assert named["urls"] == ["http://example.com/rates.json"] and not policy.allowed(named, ws)
    assert not policy.allowed(policy.shell_request("python3 -c 'print(1)' https://example.com", ws), ws)  # a web address alone is enough
    for command in ("curl -sS -o /dev/null -w %{http_code} --max-time 20 https://example.com", "rm -rf steps-old", "cat ../ws_2/mdf_fx.csv", "", "   "):
        assert not policy.allowed(policy.shell_request(command, ws), ws), command


def test_every_other_kind_is_refused(tmp_path):
    for kind in ("url", "mcp", "memory", "hook", ""):
        assert not policy.allowed({"kind": kind, "detail": "https://example.com"}, tmp_path), kind
    assert not policy.allowed({}, tmp_path)
