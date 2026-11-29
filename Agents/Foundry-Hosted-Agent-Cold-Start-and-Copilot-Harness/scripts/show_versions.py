"""Print what the service holds for the latest version of each agent: status, memory snapshot, CPU, memory, idle
timeout and, for the harness agent, the harness, skills and tools. The Foundry portal does not show the memory
snapshot setting, so this is how you check it.

Usage: python scripts/show_versions.py [<agent> ...]
Default agents: the five hosted agents of config/hosted_agents.json and deal-desk-harness.
"""
import json
import os
import sys
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import AzureCliCredential

EP = os.environ["FOUNDRY_PROJECT_ENDPOINT"].rstrip("/")
REPO = Path(__file__).resolve().parents[1]


def main():
    names = sys.argv[1:] or [s["agent"] for s in json.loads((REPO / "config" / "hosted_agents.json").read_text(
        encoding="utf-8"))] + [os.environ.get("HARNESS_AGENT", "deal-desk-harness")]
    project = AIProjectClient(endpoint=EP, credential=AzureCliCredential(process_timeout=90), allow_preview=True)
    for name in names:
        v = ((project.agents.get(agent_name=name).as_dict().get("versions") or {}).get("latest") or {})
        d = v.get("definition") or {}
        row = {"agent": name, "version": v.get("version"), "status": v.get("status"), "kind": d.get("kind")}
        if d.get("kind") == "hosted":
            row.update(enable_memory_snapshot=d.get("enable_memory_snapshot", False), cpu=d.get("cpu"),
                       memory=d.get("memory"),
                       idle_timeout_seconds=(d.get("session_configuration") or {}).get("idle_timeout_seconds"),
                       runtime=(d.get("code_configuration") or {}).get("runtime"))
        else:
            row.update(model=d.get("model"), harness=(d.get("harness") or {}).get("type"),
                       skills=[s.get("name") for s in d.get("skills", [])],
                       tools=[t.get("type") + (":" + t["openapi"]["name"] if t.get("type") == "openapi" else "")
                              for t in d.get("tools", [])])
        print(json.dumps(row))


if __name__ == "__main__":
    main()
