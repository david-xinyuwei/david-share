"""Write <rows_dir>/environment.json: where and with what the run was made.

Usage: python scripts/record_environment.py <rows_dir> <region> "<client location>"
Example: python scripts/record_environment.py out/rows swedencentral "Windows PC in China, public internet"
"""
import datetime as dt
import importlib.metadata as md
import json
import platform
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def main():
    rows, region, client = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    rows.mkdir(parents=True, exist_ok=True)
    spec = json.loads((REPO / "config" / "hosted_agents.json").read_text(encoding="utf-8"))[0]
    env = {"run": {
        "date_utc": dt.datetime.now(dt.timezone.utc).date().isoformat(),
        "region": region,
        "client": client,
        "client_os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "sdk": md.version("azure-ai-projects"),
        "azure_identity": md.version("azure-identity"),
        "hosted_cpu": spec["cpu"], "hosted_memory": spec["memory"], "idle_timeout_s": spec["idle_timeout_s"],
        "hosted_runtime": "python_3_13, remote_build, responses protocol 2.0.0",
        "agentserver_packages": "azure-ai-agentserver-core 2.3.0, azure-ai-agentserver-responses 2.4.0",
    }}
    (rows / "environment.json").write_text(json.dumps(env, indent=2), encoding="utf-8")
    print(json.dumps(env, indent=2))


if __name__ == "__main__":
    main()
