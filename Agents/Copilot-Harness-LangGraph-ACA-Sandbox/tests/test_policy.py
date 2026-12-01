"""What the harness's permission rules approve (app/policy.py)."""
import policy


def shell(command, cwd, paths=(), urls=()):
    return {"kind": "shell", "command": command, "cwd": str(cwd), "paths": [str(p) for p in paths], "urls": list(urls)}


def test_only_the_listed_custom_tool(tmp_path):
    assert policy.allowed({"kind": "customtool", "tool": "ask_fx_desk"}, tmp_path)
    assert not policy.allowed({"kind": "customtool", "tool": "send_mail"}, tmp_path)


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


def test_every_other_kind_is_refused(tmp_path):
    for kind in ("url", "mcp", "memory", "hook", ""):
        assert not policy.allowed({"kind": kind, "detail": "https://example.com"}, tmp_path), kind
    assert not policy.allowed({}, tmp_path)
