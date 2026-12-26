"""Create a version of the studio's Microsoft Foundry hosted agent and wait until it is active (run by infra/up-hosted.ps1).

  python infra/deploy_agent.py --endpoint <project endpoint> --agent <name> --image <registry>/<repo>:<tag> --out <file.json>
                               [--cpu 4] [--memory 8Gi] [--idle-minutes 30] [--env KEY=VALUE ...]

A new version is created only when the newest version is not active or differs in image, size or environment. The result,
with the agent's own Microsoft Entra identity (instance_identity.principal_id), is written to --out. The signed-in Azure
CLI account needs Foundry User on the Foundry resource; a role assigned minutes earlier is retried for up to 10 minutes.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ContainerConfiguration, HostedAgentDefinition, ProtocolVersionRecord, SessionConfiguration
from azure.core.exceptions import HttpResponseError, ResourceNotFoundError
from azure.identity import AzureCliCredential


def say(msg: str) -> None:
    print(f"   {dt.datetime.now():%H:%M:%S} {msg}", flush=True)


def newest_version(project: AIProjectClient, agent: str) -> dict | None:
    try:
        for v in project.agents.list_versions(agent_name=agent, limit=1, order="desc"):
            return v.as_dict()
    except ResourceNotFoundError:
        return None
    return None


def same(v: dict | None, image: str, cpu: str, memory: str, env: dict[str, str]) -> bool:
    if not v or v.get("status") != "active":
        return False
    d = v.get("definition") or {}
    return ((d.get("container_configuration") or {}).get("image") == image and str(d.get("cpu")) == cpu
            and d.get("memory") == memory and (d.get("environment_variables") or {}) == env)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", required=True)
    ap.add_argument("--agent", required=True)
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cpu", default="4")
    ap.add_argument("--memory", default="8Gi")
    ap.add_argument("--idle-minutes", type=int, default=30)
    ap.add_argument("--env", nargs="*", default=[])
    a = ap.parse_args()
    env = dict(kv.split("=", 1) for kv in a.env)
    project = AIProjectClient(endpoint=a.endpoint.rstrip("/"), credential=AzureCliCredential(process_timeout=90))
    t0 = time.time()

    current = None
    while True:
        try:
            current = newest_version(project, a.agent)
            break
        except HttpResponseError as e:
            if e.status_code in (401, 403) and time.time() - t0 < 600:
                say(f"waiting for the Foundry User role to take effect ({e.status_code})")
                time.sleep(20)
                continue
            raise
    created = False
    if same(current, a.image, a.cpu, a.memory, env):
        version = current
        say(f"version {version['version']} already runs {a.image}: kept")
    else:
        definition = HostedAgentDefinition(
            cpu=a.cpu, memory=a.memory,
            container_configuration=ContainerConfiguration(image=a.image),
            protocol_versions=[ProtocolVersionRecord(protocol="invocations", version="2.0.0"),
                               ProtocolVersionRecord(protocol="responses", version="2.0.0")],
            environment_variables=env,
            session_configuration=SessionConfiguration(idle_timeout_seconds=dt.timedelta(minutes=a.idle_minutes)),
            enable_memory_snapshot=False,
        )
        while True:
            try:
                made = project.agents.create_version(
                    agent_name=a.agent, definition=definition,
                    description="Thermal 3D Modeling Studio: GPT-6.3 Astra writes three.js and CadQuery, OpenCascade builds the STEP")
                break
            except HttpResponseError as e:
                if e.status_code in (401, 403) and time.time() - t0 < 600:
                    say(f"waiting for the Foundry User role to take effect ({e.status_code})")
                    time.sleep(20)
                    continue
                raise
        created = True
        say(f"version {made.version} created; waiting until it is active (about a minute)")
        version, last = None, None
        deadline = time.time() + 30 * 60
        while time.time() < deadline:
            time.sleep(5)
            v = project.agents.get_version(agent_name=a.agent, agent_version=made.version).as_dict()
            if v.get("status") != last:
                last = v.get("status")
                say(f"status {last}")
            if last in ("active", "failed"):
                version = v
                break
        if version is None:
            raise SystemExit("the agent version did not become active within 30 minutes")
    identity = (version.get("instance_identity") or {}).get("principal_id")
    result = {"agent": a.agent, "version": version.get("version"), "status": version.get("status"), "created": created,
              "image": a.image, "cpu": a.cpu, "memory": a.memory, "seconds": round(time.time() - t0, 1),
              "instancePrincipalId": identity, "endpoint": f"{a.endpoint.rstrip('/')}/agents/{a.agent}"}
    Path(a.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    if version.get("status") != "active" or not identity:
        print(json.dumps(version, indent=2, default=str)[:4000])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
