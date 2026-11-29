"""Create hosted agent versions from source code and wait until each is active or failed.

Usage: python deploy_agents.py <specs.json> <out_dir> [<agent> ...]
Each spec: {"agent", "src", "entry", "snapshot", "cpu", "memory", "idle_timeout_s", "env", "description"}.
"src" is relative to the repository root; ${VAR} in "env" values is replaced from the environment.
Names after <out_dir> deploy only those agents.
Files matching the source folder's .agentignore are left out of the code package, as azd does.
Needs FOUNDRY_PROJECT_ENDPOINT and an az login (AZURE_CONFIG_DIR) with Foundry User on the project.
"""
import datetime as dt
import fnmatch
import hashlib
import json
import os
import sys
import time
import zipfile
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    CodeConfiguration,
    HostedAgentDefinition,
    ProtocolVersionRecord,
    SessionConfiguration,
)
from azure.identity import AzureCliCredential

PROJECT_ENDPOINT = os.environ["FOUNDRY_PROJECT_ENDPOINT"].rstrip("/")
REPO = Path(__file__).resolve().parents[1]


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


def ignore_rules(src: Path):
    f = src / ".agentignore"
    rules = [".agentignore", "__pycache__/", "*.pyc"]
    if f.exists():
        rules += [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.strip().startswith("#")]
    return rules


def ignored(rel: str, rules) -> bool:
    parts = rel.split("/")
    for r in rules:
        if r.endswith("/"):
            if r.rstrip("/") in parts[:-1]:
                return True
        elif fnmatch.fnmatch(parts[-1], r) or fnmatch.fnmatch(rel, r):
            return True
    return False


def build_zip(src: Path, dest: Path):
    rules = ignore_rules(src)
    files = []
    # Fixed entry timestamps so the same source always gives the same SHA-256.
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in src.rglob("*") if p.is_file()):
            rel = f.relative_to(src).as_posix()
            if ignored(rel, rules):
                continue
            info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())
            files.append(rel)
    return hashlib.sha256(dest.read_bytes()).hexdigest(), files


def main():
    specs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if sys.argv[3:]:
        specs = [s for s in specs if s["agent"] in sys.argv[3:]]
    for s in specs:
        s["env"] = {k: os.path.expandvars(v) for k, v in s.get("env", {}).items()}
        unset = [k for k, v in s["env"].items() if "${" in v]
        if unset:
            raise SystemExit(f"{s['agent']}: environment variable not set for {unset}")
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    log = (out / "deploy.log").open("a", encoding="utf-8")

    def say(msg):
        line = f"{now()} {msg}"
        print(line, flush=True)
        log.write(line + "\n")
        log.flush()

    project = AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=AzureCliCredential(process_timeout=90))
    started = {}
    for s in specs:
        src = REPO / s["src"]
        if not src.is_dir():
            raise SystemExit(f"{s['agent']}: source folder {src} not found")
        zpath = out / f"{s['agent']}.zip"
        sha, files = build_zip(src, zpath)
        definition = HostedAgentDefinition(
            cpu=s["cpu"],
            memory=s["memory"],
            code_configuration=CodeConfiguration(
                runtime="python_3_13",
                entry_point=["python", s.get("entry", "main.py")],
                dependency_resolution="remote_build",
            ),
            protocol_versions=[ProtocolVersionRecord(protocol="responses", version="2.0.0")],
            environment_variables=s.get("env", {}),
            session_configuration=SessionConfiguration(
                idle_timeout_seconds=dt.timedelta(seconds=s["idle_timeout_s"])
            ),
            enable_memory_snapshot=s["snapshot"],
        )
        say(f"CREATE agent={s['agent']} snapshot={s['snapshot']} files={len(files)} sha256={sha}")
        create_call_utc = now()
        t0 = time.time()
        with zpath.open("rb") as fh:
            created = project.agents.create_version_from_code(
                agent_name=s["agent"],
                definition=definition,
                code=fh,
                code_zip_sha256=sha,
                description=s.get("description", "Hosted agent test 2026-11-28"),
            )
        started[s["agent"]] = {"version": created.version, "t0": t0, "create_call_utc": create_call_utc,
                               "created_utc": now(), "sha256": sha,
                               "files": files, "spec": s, "create_status": created.get("status")}
        say(f"CREATED agent={s['agent']} version={created.version} status={created.get('status')} "
            f"after {time.time() - t0:.1f}s")

    pending = set(started)
    last = {}
    deadline = time.time() + 45 * 60
    while pending and time.time() < deadline:
        time.sleep(5)
        for name in sorted(pending):
            v = project.agents.get_version(agent_name=name, agent_version=started[name]["version"])
            status = v.get("status")
            if status != last.get(name):
                say(f"STATUS agent={name} version={started[name]['version']} status={status} "
                    f"t+{time.time() - started[name]['t0']:.0f}s")
                last[name] = status
            if status in ("active", "failed"):
                started[name]["final_status"] = status
                started[name]["final_utc"] = now()
                if status == "active":
                    started[name]["active_seen_utc"] = started[name]["final_utc"]
                started[name]["ready_s"] = round(time.time() - started[name]["t0"], 1)
                started[name]["version_details"] = v.as_dict()
                pending.discard(name)
    for name in pending:
        started[name]["final_status"] = "TIMEOUT"
        say(f"TIMEOUT agent={name}")
    (out / "deploy_result.json").write_text(json.dumps(started, indent=2, default=str), encoding="utf-8")
    # Compact record that analyze.py reads (rows/deploy.json).
    compact = {name: {"version": v["version"], "snapshot": v["spec"]["snapshot"], "cpu": v["spec"]["cpu"],
                      "memory": v["spec"]["memory"], "idle_timeout_s": v["spec"]["idle_timeout_s"],
                      "create_call_utc": v["create_call_utc"], "active_seen_utc": v.get("active_seen_utc"),
                      "ready_s": v.get("ready_s"), "final_status": v["final_status"],
                      "code_sha256": v["sha256"], "code_files": len(v["files"])}
               for name, v in started.items()}
    (out / "deploy.json").write_text(json.dumps(compact, indent=2), encoding="utf-8")
    say("DONE " + json.dumps({k: (v["final_status"], v.get("ready_s")) for k, v in started.items()}))
    sys.exit(0 if all(v["final_status"] == "active" for v in started.values()) else 1)


if __name__ == "__main__":
    main()
