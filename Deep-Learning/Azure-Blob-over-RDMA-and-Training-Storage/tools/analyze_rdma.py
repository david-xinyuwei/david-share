"""Summarize the Guest RDMA VM-to-VM run: Gb/s, one-way latency and busy cores on the sender (vm-brdma, 96 vCPU)
and the receiver (vm-brdma2, 48 vCPU), the failed attempts, and the NFS over RDMA mount result.

    python tools/analyze_rdma.py [data/rdma/rdma2] [--out data/rdma/summary.json] [--check]

Reads <dir>/raw/*.client.out with the matching *.mpstat files (the runs that produced the results),
<dir>/raw/failed_*/ (attempts that failed, kept as evidence) and <dir>/bench.log.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NCPU = {"vm1": 96, "vm2": 48}
SENDER_CAP_GBPS = 41.0  # D96ds_v6 outbound limit, 41,000 Mbps (Learn, Ddsv6 size series)
LAT_COLS = ("bytes", "iterations", "t_min", "t_max", "t_typical", "t_avg", "t_stdev", "p99", "p999")


def busy_cores(path: Path, vm: str):
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        p = line.split()
        if len(p) == 12 and p[0] == "Average:" and p[1] == "all":
            return round(NCPU[vm] * (100 - float(p[11]) - float(p[5])) / 100, 2)
    return None


def perftest_bw(text: str):
    m = re.findall(r"^\s*(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", text, re.M)
    return float(m[-1][3]) if m else None


def perftest_lat(text: str):
    m = re.findall(r"^\s*" + r"\s+".join([r"(\d+)"] * 2 + [r"([\d.]+)"] * 7) + r"\s*$", text, re.M)
    if not m:
        return None
    r = dict(zip(LAT_COLS, m[-1]))
    return {"typical_us": float(r["t_typical"]), "avg_us": float(r["t_avg"]), "p99_us": float(r["p99"]), "p999_us": float(r["p999"]),
            "iterations": int(r["iterations"])}


def parse_run(raw: Path, name: str) -> dict:
    test, run = name.rsplit("_r", 1)
    text = (raw / f"{name}.client.out").read_text(encoding="utf-8", errors="ignore")
    rec = {"run": int(run), "busy_vm1": busy_cores(raw / f"{name}.vm1.mpstat", "vm1"),
           "busy_vm2": busy_cores(raw / f"{name}.vm2.mpstat", "vm2")}
    if test.startswith("tcp"):
        j = json.loads(text)
        rec["gbps"] = round(j["end"]["sum_received"]["bits_per_second"] / 1e9, 2)
    elif test.startswith("rdma"):
        rec["gbps"] = perftest_bw(text)
    elif test.startswith("lat_rdma"):
        rec.update(perftest_lat(text) or {})
    elif test.startswith("lat_tcp"):
        m = re.search(r"latency\s*=\s*([\d.]+)\s*(us|ms|ns)", text)
        rec["avg_us"] = round(float(m.group(1)) * {"us": 1, "ms": 1000, "ns": 0.001}[m.group(2)], 2)
    elif test.startswith("nfs"):
        j = json.loads(text[text.index("{"):])
        rec["gbps"] = round(j["jobs"][0]["read"]["bw_bytes"] * 8 / 1e9, 2)
        rec["GBps"] = round(j["jobs"][0]["read"]["bw_bytes"] / 1e9, 3)
    if any(v is None for k, v in rec.items() if k != "run"):
        raise SystemExit(f"STOP: {name} has a value that did not parse: {rec}")
    return rec


def med(vals):
    return round(statistics.median(vals), 3)


def first_error(path: Path) -> str:
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if re.search(r"unrecognized option|not available|doesn't work|Failed to modify QP|Unable to Connect|Couldn't", s):
            return s
    return ""


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    base = Path(args[0]) if args else ROOT / "data" / "rdma" / "rdma2"
    raw = base / "raw"
    out_path = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else base.parent / "summary.json"

    runs = defaultdict(list)
    for cl in sorted(raw.glob("*.client.out")):
        name = cl.name[: -len(".client.out")]
        runs[name.rsplit("_r", 1)[0]].append(parse_run(raw, name))
    if {len(v) for v in runs.values()} != {3}:
        raise SystemExit(f"STOP: every test needs 3 runs: { {k: len(v) for k, v in runs.items()} }")

    summary = {}
    for test, rs in sorted(runs.items()):
        keys = sorted({k for r in rs for k in r if k != "run"})
        summary[test] = {k: {"median": med([r[k] for r in rs]), "min": min(r[k] for r in rs), "max": max(r[k] for r in rs)} for k in keys}
        summary[test]["n"] = len(rs)

    def m(test, key):
        return summary[test][key]["median"]

    derived = {
        "sender_cap_gbps": SENDER_CAP_GBPS,
        "share_of_sender_cap_pct": {t: round(100 * m(t, "gbps") / SENDER_CAP_GBPS, 1) for t in ("tcp1", "tcp8", "rdmaw1", "rdmaw8", "rdmas1", "nfs_t")},
        "latency_rdma_lower_than_tcp_pct": {"8B": round(100 * (1 - m("lat_rdma8", "avg_us") / m("lat_tcp8", "avg_us")), 1),
                                            "4KiB": round(100 * (1 - m("lat_rdma4k", "avg_us") / m("lat_tcp4k", "avg_us")), 1)},
        "latency_rdma_saved_us": {"8B": round(m("lat_tcp8", "avg_us") - m("lat_rdma8", "avg_us"), 1),
                                  "4KiB": round(m("lat_tcp4k", "avg_us") - m("lat_rdma4k", "avg_us"), 1)},
        "tcp_receiver_busy_cores": {"1_stream": m("tcp1", "busy_vm2"), "8_streams": m("tcp8", "busy_vm2")},
    }

    failed = {}
    for d in sorted(p for p in raw.iterdir() if p.is_dir()):
        outs = sorted(d.glob("*.client.out"))
        failed[d.name] = {"attempts": len(outs), "errors": sorted({first_error(o) for o in outs}),
                          "results_parsed": sum(1 for o in outs if perftest_bw(o.read_text(encoding="utf-8", errors="ignore")))}
    log = (base / "bench.log").read_text(encoding="utf-8")
    nfs = {"mount_rdma_rc": [int(x) for x in re.findall(r"mount_rdma_rc=(\d+)", log)],
           "mount_tcp_rc": [int(x) for x in re.findall(r"mount_tcp_rc=(\d+)", log)],
           "kernel_log": re.findall(r"rpcrdma: .*", log),
           "nfs_rdma_runs": len(re.findall(r"^nfs_r_r\d rc=0", log, re.M))}

    out = {"run": {"date": re.search(r"=== start (\d{4}-\d\d-\d\d)", log).group(1), "sender": "vm-brdma Standard_D96ds_v6 (96 vCPU)",
                   "receiver": "vm-brdma2 Standard_E48ds_v6 (48 vCPU)", "seconds_per_bandwidth_run": 10},
           "summary": summary, "derived": derived, "failed_attempts": failed, "nfs_over_rdma": nfs,
           "runs": {k: v for k, v in sorted(runs.items())}}
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    if "--check" in sys.argv:
        same = out_path.exists() and out_path.read_text(encoding="utf-8") == text
        print("ANALYZE_RDMA_CHECK=" + ("PASS" if same else "FAIL"), out_path)
        return 0 if same else 1
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"ANALYZE_RDMA=PASS tests={len(summary)} failed_dirs={len(failed)} -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
