"""One instance on each side, one line per everyday operation: what you call, whether the Python SDK has it, and what comes back.

python scripts/operations.py                  about 20 operations on a new session and on a new sandbox, both deleted at the end
python scripts/operations.py --sdk-methods    only list the public methods of the two installed SDKs; needs no Azure
"""
import argparse
import inspect
import json
import time
import urllib.request

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import VersionRefIndicator
from azure.containerapps.sandbox import (AutoSuspendPolicy, EgressPolicy, EgressRule, EgressRuleAction, EgressRuleMatch, LifecyclePolicy,
                                         PortIpAccessControl, PortIpAccessControlRule, SandboxClient, SandboxGroupClient)
from azure.identity import AzureCliCredential

from common import ROOT, hosted, js, settings

CURL = "curl -s -o /dev/null -m 15 -w '%{http_code}' https://"
STATUS_PAGE = "curl -s http://localhost:3000/"


def public(cls) -> list[str]:
    return [n for n, _ in inspect.getmembers(cls) if not n.startswith("_")]


def sdk_methods():
    from azure.ai.projects.operations import AgentsOperations
    print("azure-ai-projects, agents:", len(public(AgentsOperations)), "methods; for one session:",
          ", ".join(n for n in public(AgentsOperations) if "session" in n))
    print("azure-containerapps-sandbox:", len({*public(SandboxClient), *public(SandboxGroupClient)}), "methods; for one sandbox:", ", ".join(public(SandboxClient)))


rows = []


def do(side, what, route, call):
    t = time.perf_counter()
    try:
        value, good = call(), True
    except Exception as e:  # noqa: BLE001 - the refusal is the finding
        value, good = f"{type(e).__name__}: {str(e)[:160]}", False
    s = time.perf_counter() - t
    text = " ".join(str(value).split())[:110] if value is not None else ""
    rows.append({"side": side, "operation": what, "route": route, "ok": good, "seconds": round(s, 2), "answer": text})
    print(f"{side:<7}{what:<38}{route:<6}{'ok ' if good else 'NO '}{s:6.2f} s  {text}", flush=True)
    return value


def hosted_side():
    name, sid = cfg["agents"]["plain"], f"{cfg['prefix']}-ops-{int(time.time())}"
    c = f"{name}/endpoint/sessions/{sid}/computes/default"
    call = lambda method, path, body=None, **kw: js(hosted(method, path, body, **kw))
    ask = lambda: call("POST", f"{name}/endpoint/protocols/invocations?agent_session_id={sid}", {"note": "step"})
    run = lambda command: call("POST", f"{c}:exec", {"command": command, "timeout_seconds": 30})
    d = lambda *a: do("hosted", *a)
    d("create an instance", "SDK", lambda: agents.create_session(name, agent_session_id=sid, version_indicator=VersionRefIndicator(agent_version="1")).status)
    d("three steps in the application", "REST", lambda: [ask() for _ in range(3)][-1])
    d("read its state", "REST", lambda: {k: v for k, v in call("GET", c).items() if k in ("state", "provider")})
    d("run a command", "REST", lambda: run("echo ok; exit 3"))
    d("upload a file", "SDK", lambda: agents.upload_session_file(name, sid, b"hello", path="in.txt") and None)
    d("download it", "SDK", lambda: b"".join(agents.download_session_file(name, sid, path="in.txt")))
    d("open port 3000", "REST", lambda: call("PUT", f"{c}/ports/3000", {"name": "web", "protocol": "http"})["port"])
    d("change the idle time to 300 s", "REST", lambda: call("PATCH", f"{c}/lifecycle-policy", raw=b'{"idle_timeout_seconds": 300}', headers={"Content-Type": "application/merge-patch+json"})["effective"])
    d("read the outbound rules", "REST", lambda: call("GET", f"{c}/egress-policy"))
    d("read the application log", "SDK", lambda: str(next(iter(agents.get_session_log_stream(name, "1", sid)), ""))[:90])
    d("stop", "SDK", lambda: agents.stop_session(name, sid))
    d("start", "REST", lambda: call("POST", f"{c}:start")["state"])
    d("memory and file after stop and start", "REST", lambda: run(STATUS_PAGE)["stdout"])
    d("open ports after stop and start", "REST", lambda: [p["port"] for p in call("GET", f"{c}/ports")["data"]])
    d("delete", "SDK", lambda: agents.delete_session(name, sid))


def aca_side():
    d = lambda *a: do("aca", *a)
    made = {}
    sh = lambda command, name="box": made[name].exec(command).stdout.strip()

    def create(name, **source):
        """The create call returns when the sandbox runs; the application inside answers a moment later."""
        made[name] = group.create_sandbox(disk=None, **source)
        while not sh(STATUS_PAGE, name).startswith("{"):
            time.sleep(0.2)
        return made[name].get().state.value

    def open_port():
        """No sign-in, but only this PC's address gets in; then open the page from here."""
        me = urllib.request.urlopen("https://api.ipify.org", timeout=20).read().decode()
        url = box.add_port(3000, anonymous=True, ip_access_control=PortIpAccessControl(default_action="Deny", rules=[
            PortIpAccessControlRule(name="me", action="Allow", priority=100, source_cidrs=[f"{me}/32"])])).url
        time.sleep(3)
        with urllib.request.urlopen(url, timeout=30) as r:
            return f"HTTP {r.status} from this PC"

    def denied():
        end = time.time() + 60
        while time.time() < end:
            hosts = [x.get("host") for x in box.get_egress_decisions().as_dict()["http"]["denied"]]
            if any(host == "www.bing.com" for host in hosts):
                return sorted(set(hosts))
            time.sleep(3)
        raise RuntimeError("www.bing.com is not on record after 60 s")

    d("create an instance", "SDK", lambda: create("box", disk_id=cfg["disk"], cpu="1000m", memory="2048Mi", labels={"name": f"{cfg['prefix']}-ops"}))
    box = made["box"]
    d("three steps in the application", "SDK", lambda: [sh(f"{STATUS_PAGE}step") for _ in range(3)][-1])
    d("read its state", "SDK", lambda: box.get().state.value)
    d("run a command", "SDK", lambda: box.exec("echo ok; exit 3"))
    d("upload a file", "SDK", lambda: box.write_file("/root/in.txt", b"hello") and None)
    d("download it", "SDK", lambda: box.read_file("/root/in.txt"))
    d("open port 3000", "SDK", open_port)
    d("change the idle time to 300 s", "SDK", lambda: box.set_lifecycle_policy(LifecyclePolicy(auto_suspend=AutoSuspendPolicy(enabled=True, interval=300, mode="Memory"))) and None)
    d("allow one host, deny the rest", "SDK", lambda: (box.set_egress_policy(EgressPolicy(default_action="Deny", rules=[
        EgressRule(name="learn", match=EgressRuleMatch(host="learn.microsoft.com"), action=EgressRuleAction(type="Allow"))])), time.sleep(3),
        {h: sh(f"{CURL}{h}/") for h in ("learn.microsoft.com", "www.bing.com")})[2])
    d("read what was denied", "SDK", denied)
    d("CPU and memory of this instance", "SDK", lambda: {k: v for k, v in box.get_stats().as_dict().items() if k in ("memory", "loadAverage")} or box.get_stats())

    def log():
        with box.open_log_stream(tail_lines=3, follow=False) as s:
            return b"".join(s).decode("utf-8", "replace")
    d("read the application log", "SDK", log)
    d("stop", "SDK", box.stop)
    d("start", "SDK", lambda: (box.resume(), box.get().state.value)[1])
    d("memory and file after stop and start", "SDK", lambda: sh(STATUS_PAGE))
    d("open ports after stop and start", "SDK", lambda: [p.port for p in box.get().ports or []])
    d("snapshot of the running instance", "SDK", lambda: made.update(snap=box.create_snapshot(name=f"{cfg['prefix']}-ops").id))
    d("new instance from the snapshot", "SDK", lambda: create("copy", snapshot_id=made["snap"]))
    d("memory and file in the copy", "SDK", lambda: sh(STATUS_PAGE, "copy"))
    d("delete", "SDK", lambda: (made["copy"].delete(), box.delete(), group.delete_snapshot(made["snap"])) and None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sdk-methods", action="store_true")
    parser.add_argument("--tag", help="also write the lines to runs/<tag>/operations.json")
    args = parser.parse_args()
    if args.sdk_methods:
        sdk_methods()
        raise SystemExit
    cfg = settings()
    cred = AzureCliCredential(process_timeout=90)
    agents = AIProjectClient(endpoint=cfg["project"], credential=cred, allow_preview=True).agents
    group = SandboxGroupClient(cfg["plane"], cred, subscription_id=cfg["subscription"], resource_group=cfg["resourceGroup"], sandbox_group=cfg["sandboxGroup"])
    hosted_side()
    aca_side()
    if args.tag:
        file = ROOT / "runs" / args.tag / "operations.json"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    refused = [r for r in rows if not r["ok"]]
    print(f"{len(rows)} operations, {len(refused)} refused")
    raise SystemExit(1 if refused else 0)
