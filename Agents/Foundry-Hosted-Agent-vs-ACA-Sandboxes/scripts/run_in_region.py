"""Run perf.py in the client sandbox, in the same Azure region as both services, and bring the records back.

python scripts/run_in_region.py --tag first                        the full test: 20 rounds, 50 operations, bursts of 10 and 50
python scripts/run_in_region.py --tag quick --rounds 2 --ops 6 --files 2 --burst 10 --bursts 1
Every option other than --tag goes to perf.py. The client sandbox is started for the run and stopped at the end.
"""
import argparse
import json
import shlex
import time

from azure.containerapps.sandbox import SandboxGroupClient
from azure.identity import AzureCliCredential

from common import HERE, ROOT, aca, js, settings


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tag", required=True, help="name of this run; the records go to runs/<tag>/perf.jsonl")
    a, for_perf = p.parse_known_args()
    out = ROOT / "runs" / a.tag / "perf.jsonl"
    if out.exists():
        raise SystemExit(f"{out} exists: give every run its own --tag")
    out.parent.mkdir(parents=True, exist_ok=True)
    cfg = settings()
    group = SandboxGroupClient(cfg["plane"], AzureCliCredential(process_timeout=90), subscription_id=cfg["subscription"],
                               resource_group=cfg["resourceGroup"], sandbox_group=cfg["sandboxGroup"])
    client = group.get_sandbox_client(cfg["client"])
    client.ensure_running(timeout=120)
    try:
        # the ports of the test sandboxes accept only this client: read the addresses it uses now
        cfg["clientAddresses"] = js(aca("GET", f"sandboxes/{cfg['client']}"))["outboundIpAddresses"]
        client.exec("mkdir -p /work && rm -f /work/perf.jsonl /work/perf.log")
        client.write_file("/work/settings.json", json.dumps(cfg).encode())
        for f in ("common.py", "perf.py"):
            client.write_file(f"/work/{f}", (HERE / f).read_bytes())
        client.exec(f"cd /work && nohup sh -c 'python3 perf.py --out perf.jsonl {shlex.join(for_perf)}; echo EXIT $?' > perf.log 2>&1 &")
        seen = 0
        while True:
            time.sleep(10)
            lines = client.exec("cat /work/perf.log").stdout.splitlines()
            for line in lines[seen:]:
                print(line[:200], flush=True)
            seen = len(lines)
            if lines and lines[-1].startswith("EXIT"):
                break
        if lines[-1] != "EXIT 0":
            raise SystemExit("perf.py stopped early, see the last lines above")
        out.write_bytes(client.read_file("/work/perf.jsonl"))
        rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
        print(f"{len(rows)} records, {sum(not r['ok'] for r in rows)} failed -> {out.relative_to(ROOT).as_posix()}")
    finally:
        client.stop()
        print("client sandbox:", client.get().state.value)


if __name__ == "__main__":
    main()
