"""Stage times and list-price cost of the two runs, read from the run logs and the saved price lists.

    python tools/time_and_cost.py [--check]

Writes data/time_and_cost.json. Every time comes from a log line or a result record; every price from data/prices/.
The bill was not read: costs are list prices times the hours between the first and last time stamps of the runs.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data"
STAMP = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?\+00:00)")


def t(s: str) -> datetime:
    return datetime.fromisoformat(s)


def marks(path: Path, pattern: str) -> list[datetime]:
    return [t(m.group(1)) for line in path.read_text(encoding="utf-8").splitlines()
            if re.search(pattern, line) and (m := STAMP.search(line))]


def price(path: Path, key: str) -> float:
    for line in path.read_text(encoding="utf-8").splitlines():
        if key in line:
            return float(re.findall(r"\s(\d+\.\d+)\s", " " + line + " ")[0])
    raise SystemExit(f"STOP: no price for {key} in {path}")


def minutes(a: datetime, b: datetime) -> float:
    return round((b - a).total_seconds() / 60, 1)


def main() -> int:
    s, logs = D / "storage", D / "storage" / "logs"
    rows = [json.loads(l) for l in (s / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in rows:
        r["end"] = t(r["time"])
        r["start"] = r["end"] - timedelta(seconds=r["seconds"])
    t5 = [r for r in rows if r["test"].startswith("T5")]
    main_runs = [r for r in rows if r["test"][:2] in ("T1", "T2", "T3", "T4") and r["target"] != "blobfuse2_filecache"]
    deploy = marks(logs / "deploy_create.log", r'"ts"')[0]
    stages = {
        "deploy_to_vm_setup_start": minutes(deploy, marks(logs / "setup_base.log", "setup_base start")[0]),
        "vm_setup": minutes(*marks(logs / "setup_base.log", "setup_base (start|done)")),
        "kernel_6_17_and_amlfs_client": minutes(marks(logs / "kernel_switch.log", "kernel_switch start")[0],
                                                marks(logs / "post_reboot.log", "post_reboot ")[0]),
        "cpp_sdk_build": minutes(*marks(logs / "build_sdk.log", "build_sdk (start|done)")),
        "upload_to_blob_private_endpoint": minutes(*marks(logs / "upload.log", "upload (start|done)")),
        "sdk_downloads_T5_3_runs": minutes(min(r["start"] for r in t5), max(r["end"] for r in t5)),
        "T1_to_T4_3_runs": minutes(min(r["start"] for r in main_runs), max(r["end"] for r in main_runs)),
        "cpu_breakdown": minutes(*marks(logs / "diag.log", "diag (start|done)")),
    }
    storage_last = max(marks(logs / "diag.log", "diag done") + [r["end"] for r in rows])
    vm2_ready = t(json.loads((D / "rdma" / "deploy_vm2.log").read_text(encoding="utf-8"))["ts"])
    rlog = D / "rdma" / "rdma2" / "bench.log"
    rdma_start, rdma_end = marks(rlog, "=== start")[0], marks(rlog, "=== v3 done")[0]
    stages["rdma_tests"] = minutes(rdma_start, rdma_end)
    stages["vm2_ready_to_rdma_tests"] = minutes(vm2_ready, rdma_start)
    amlfs_mounted = marks(logs / "lustre.log", "lustre mount ")[0]
    stages["deploy_to_amlfs_mounted"] = minutes(deploy, amlfs_mounted)  # mounted as soon as AMLFS reported ready
    mde = re.search(r"ActiveEnterTimestamp=\w{3} (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC",
                    (s / "env" / "defender_mde_check.txt").read_text(encoding="utf-8"))
    stages["deploy_to_defender_active"] = minutes(deploy, t(mde.group(1).replace(" ", "T") + "+00:00"))

    vmp, aml_p, pl = D / "prices" / "vm_swedencentral_20261221.txt", D / "prices" / "vm_and_amlfs_swedencentral.txt", D / "prices" / "private_link_and_blob_ops_swedencentral.txt"
    rate = {"D96ds_v6_usd_h": price(vmp, "Standard_D96ds_v6"), "E48ds_v6_usd_h": price(vmp, "Standard_E48ds_v6"),
            "E192is_v6_usd_h": price(vmp, "Standard_E192is_v6"),
            "AMLFS_Premium_500_usd_GiB_h": price(aml_p, "AMLFS-Durable-Premium-500"),
            "private_link_usd_GB": 0.01}
    rate["AMLFS_12TiB_usd_h"] = round(rate["AMLFS_Premium_500_usd_GiB_h"] * 12 * 1024, 3)
    rate["vm_plus_amlfs_usd_h"] = round(rate["D96ds_v6_usd_h"] + rate["AMLFS_12TiB_usd_h"], 3)
    if "0.01 USD/GB" not in pl.read_text(encoding="utf-8"):
        raise SystemExit("STOP: private link data price changed in the saved list")

    summary = json.loads((s / "summary.json").read_text(encoding="utf-8"))
    window_h = (rdma_end - deploy).total_seconds() / 3600
    vm2_h = (rdma_end - vm2_ready).total_seconds() / 3600
    cost = {"window_hours": round(window_h, 2), "vm_plus_amlfs_usd": round(window_h * rate["vm_plus_amlfs_usd_h"], 2),
            "vm2_hours": round(vm2_h, 2), "vm2_usd": round(vm2_h * rate["E48ds_v6_usd_h"], 2),
            "private_endpoint_GB": summary["private_endpoint_GB"], "private_endpoint_usd": summary["private_endpoint_usd"]}
    cost["total_usd"] = round(cost["vm_plus_amlfs_usd"] + cost["vm2_usd"] + cost["private_endpoint_usd"], 2)
    cost["storage_part_hours"] = round((storage_last - deploy).total_seconds() / 3600, 2)
    cost["two_e192is_v6_usd_h"] = round(2 * rate["E192is_v6_usd_h"], 2)
    # between the last storage test and the second VM the resources waited; the Steps do not have that pause
    pause_h = (vm2_ready - storage_last).total_seconds() / 3600
    cost["pause_hours"] = round(pause_h, 2)
    cost["without_pause_hours"] = round(window_h - pause_h, 2)
    cost["without_pause_usd"] = round((window_h - pause_h) * rate["vm_plus_amlfs_usd_h"] + cost["vm2_usd"]
                                      + cost["private_endpoint_usd"], 2)

    # the test setup: sizes from infra/main.json and infra/vm2.json, size facts from the Learn size pages (2026-12-21)
    setup = {"vm1": {"size": "Standard_D96ds_v6", "vcpu": 96, "memory_GiB": 384, "outbound_limit_Gbps": 41,
                     "local_nvme_disks": 6, "local_nvme_disk_GiB": 880},
             "vm2": {"size": "Standard_E48ds_v6", "vcpu": 48, "memory_GB": 384, "outbound_limit_Gbps": 24},
             "amlfs": {"sku": "AMLFS-Durable-Premium-500", "capacity_TiB": 12, "MBps_per_TiB": 500,
                       "provisioned_GBps": round(12 * 500 / 1000, 1)},
             "data": {"big_files": 256, "big_file_GiB": 1, "small_files": 50000, "small_file_MiB": 1,
                      "checkpoint_files": 8, "checkpoint_file_GiB": 20, "checkpoint_GiB": 160, "reader_threads": 64}}
    # the C++ SDK download configurations as recorded with each T5 run
    setup["sdk_downloads"] = [{"object_MiB": c[0], "objects": c[1], "threads": c[2], "concurrency": c[3]} for c in sorted(
        {(r["blob_MiB"], r["count"], r["threads"], r["concurrency"]) for r in t5})]
    env = (s / "env" / "env_test.txt").read_text(encoding="utf-8")
    setup["fio_version"] = float(re.search(r"fio-(\d+\.\d+)", env).group(1))
    caps = (s / "env" / "mana_rdma_caps.txt").read_text(encoding="utf-8")
    setup["rdma_device"] = {"max_qp_wr": int(re.search(r"max_qp_wr:\s+(\d+)", caps).group(1)),
                            "active_mtu": int(re.search(r"active_mtu:\s+(\d+)", caps).group(1)),
                            "max_srq": int(re.search(r"max_srq:\s+(\d+)", caps).group(1))}
    out = {"setup": setup, "times_utc": {"deployment": deploy.isoformat(), "amlfs_mounted": amlfs_mounted.isoformat(),
                         "storage_tests_last": storage_last.isoformat(), "vm2_deployed": vm2_ready.isoformat(),
                         "rdma_tests_start": rdma_start.isoformat(), "rdma_tests_end": rdma_end.isoformat()},
           "stage_minutes": stages, "rates": rate, "cost_at_list_price": cost}
    text = json.dumps(out, indent=1) + "\n"
    path = D / "time_and_cost.json"
    if "--check" in sys.argv:
        same = path.exists() and path.read_text(encoding="utf-8") == text
        print("TIME_AND_COST_CHECK=" + ("PASS" if same else "FAIL"))
        return 0 if same else 1
    path.write_text(text, encoding="utf-8", newline="\n")
    print("TIME_AND_COST=PASS", json.dumps(cost))
    return 0


if __name__ == "__main__":
    sys.exit(main())
