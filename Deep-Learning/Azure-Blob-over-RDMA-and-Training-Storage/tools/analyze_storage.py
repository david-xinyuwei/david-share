"""Summarize the storage run: medians per test and target, the split before/after Defender for Endpoint, the CPU
breakdown, the 100 TiB cost comparison and every derived figure the pages quote.

    python tools/analyze_storage.py [data/storage] [--out data/storage/summary.json] [--check]

Reads results.jsonl, side_measurements.jsonl, env/defender_mde_check.txt (optional: without a Defender for Endpoint
start time every run counts as "before Defender") and cpu/ or diag/ (optional) of one run directory.
Stops on a missing file, a duplicate run record or a record without a time. --check compares with the existing file.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GiB_GB = 1.073741824


def stat(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return {"median": round(statistics.median(vals), 3), "min": round(min(vals), 3), "max": round(max(vals), 3), "n": len(vals)}


def pct(a, b):
    return round(100 * a / b, 1) if a and b else None


def defender_start(env_file: Path):
    """Time Defender for Endpoint (mdatp) became active, or None when the file is missing or shows no start time."""
    if not env_file.exists():
        return None
    m = re.search(r"ActiveEnterTimestamp=\w{3} (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC", env_file.read_text(encoding="utf-8"))
    return datetime.fromisoformat(m.group(1) + "+00:00") if m else None


def cpu_breakdown(cpu: Path) -> dict:
    """Busy cores and time shares from mpstat (seconds with idle < 90%), throughput from each phase's output."""
    secs = dict(re.findall(r"^(\S+) rc=0 seconds=([\d.]+)$", (cpu / "summary.txt").read_text(encoding="utf-8"), re.M))
    out = {}
    for m in sorted(cpu.glob("*.mpstat")):
        rows = []
        for line in m.read_text(encoding="utf-8", errors="ignore").splitlines():
            p = line.split()
            if len(p) == 12 and p[1] == "all" and re.match(r"\d\d:\d\d:\d\d", p[0]):
                v = list(map(float, p[2:]))
                if v[-1] < 90:
                    rows.append(v)
        avg = [sum(c) / len(rows) for c in zip(*rows)]
        usr, _nice, sys_, iow, _irq, soft, _steal, _g, _gn, idle = avg
        res = (cpu / f"{m.stem}.out").read_text(encoding="utf-8").strip()
        if res.startswith("{"):
            j = json.loads(res.splitlines()[-1])
            gbps, gib = j["GBps"], j["bytes"] / 2**30
        else:  # azcopy prints nothing: bytes are 2 x 20 GiB, seconds from summary.txt
            gib = 40.0
            gbps = round(gib * GiB_GB / float(secs[m.stem]), 3)
        out[m.stem] = {"GiB": gib, "GBps": round(gbps, 2), "seconds_sampled": len(rows),
                       "busy_cores": round(96 * (100 - idle - iow) / 100, 1),
                       "sys_pct": round(sys_, 1), "softirq_pct": round(soft, 1), "usr_pct": round(usr, 1)}
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ev = Path(args[0]) if args else ROOT / "data" / "storage"
    out_path = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ev / "summary.json"
    rows = [json.loads(l) for l in (ev / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    side = [json.loads(l) for l in (ev / "side_measurements.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    keys = [(r["test"], r["target"], r["run"]) for r in rows]
    dup = {k for k in keys if keys.count(k) > 1}
    if dup:
        raise SystemExit(f"STOP: duplicate run records {sorted(dup)}")
    mde_on = defender_start(ev / "env" / "defender_mde_check.txt")
    cpu_dir = ev / "cpu" if (ev / "cpu").is_dir() else ev / "diag"  # diag/ is the folder name on the VM

    groups, bad = defaultdict(list), []
    for r in rows:
        end = datetime.fromisoformat(r["time"])
        start = end - timedelta(seconds=r["seconds"])
        r["defender"] = "off" if mde_on is None or end <= mde_on else ("on" if start >= mde_on else "mixed")
        if r.get("rc") == 0 and not r.get("errors"):
            groups[(r["test"], r["target"])].append(r)
            groups[(r["test"], r["target"] + "@defender_" + r["defender"])].append(r)
        else:
            bad.append(r)

    summary = {}
    for (test, target), rs in sorted(groups.items()):
        summary[f"{test}|{target}"] = {
            "seconds": stat([r["seconds"] for r in rs]),
            "GBps": stat([r["GBps"] for r in rs]),
            "files_per_s": stat([r.get("files_per_s") for r in rs]),
            "net_core_s_per_GiB": stat([r.get("net_core_s_per_GiB") for r in rs]),
            "proc_core_s_per_GiB": stat([(r.get("tool") or {}).get("proc_core_s_per_GiB") for r in rs]),
            "GiB": rs[0].get("GiB"),
            "runs": sorted(r["run"] for r in rs),
        }

    def med(test, target, key):
        s = summary.get(f"{test}|{target}", {}).get(key)
        return s["median"] if s else None

    # Blob read speed as a share of AMLFS in the same period (before / after Defender)
    ratio = {}
    for tgt in ("blobfuse2", "azcopy_to_nvme", "blobfuse2_filecache"):
        for t, key in (("T1_big_seq_read", "GBps"), ("T2_small_rand_read", "files_per_s")):
            for d in ("off", "on"):
                v, a = med(t, f"{tgt}@defender_{d}", key), med(t, f"amlfs@defender_{d}", key)
                if v and a:
                    ratio[f"{t}|{tgt}_vs_amlfs_pct|defender_{d}"] = pct(v, a)

    for d in ("off", "on"):  # received bit rate, to compare with the VM's network limit
        v = med("T1_big_seq_read", f"blobfuse2@defender_{d}", "GBps")
        if v:
            ratio[f"T1_big_seq_read|blobfuse2_Gbps|defender_{d}"] = round(v * 8, 1)
    s_aml, s_nvme = med("T3_ckpt_save", "amlfs", "seconds"), med("T3_ckpt_save", "nvme_local", "seconds")
    up = med("T3_ckpt_upload", "nvme_to_blob_azcopy", "seconds")
    decision = {
        "feed_big_passes_80pct_of_amlfs": {d: ratio.get(f"T1_big_seq_read|blobfuse2_vs_amlfs_pct|defender_{d}", 0) >= 80 for d in ("off", "on")},
        "feed_small_blobfuse2_passes_80pct_of_amlfs": {d: ratio.get(f"T2_small_rand_read|blobfuse2_vs_amlfs_pct|defender_{d}", 0) >= 80 for d in ("off", "on")},
        "ckpt_nvme_stall_le_amlfs": s_nvme <= s_aml,
        "ckpt_nvme_stall_saved_s": round(s_aml - s_nvme, 1),
        "ckpt_upload_le_1800s": up <= 1800,
    }

    # 100 TiB for one month (730 h), swedencentral list prices of 2026-12-20 (data/prices/)
    tib_gib = 100 * 1024
    aml = {"Premium-40": 0.000121, "Premium-125": 0.000258, "Premium-250": 0.000373, "Premium-500": 0.000608}
    mbps_per_tib = {"Premium-40": 40, "Premium-125": 125, "Premium-250": 250, "Premium-500": 500}
    cost = {f"AMLFS {k}": {"usd_month": round(v * tib_gib * 730), "aggregate_GBps": round(mbps_per_tib[k] * 100 / 1000, 1),
                           "MBps_per_TiB": mbps_per_tib[k]} for k, v in aml.items()}
    gb = 100 * 2**40 / 1e9
    cost["Blob Hot LRS (storage only)"] = {"usd_month": round(51200 * 0.0184 + (gb - 51200) * 0.017664)}
    cost["Private Link data processed per full read of 100 TiB"] = {"usd": round(gb * 0.01)}
    cost["Private Link data processed for 10 full reads of 100 TiB"] = {"usd": round(gb * 0.01) * 10}
    cost["Blob read operations per full read of 100 TiB at 16 MiB per GET"] = {"usd": round(100 * 2**40 / (16 << 20) / 1e4 * 0.004, 2)}

    # GB through the private endpoint (0.01 USD per GB). The T5 upload (80 GiB, 85.9 GB) and the CPU breakdown run
    # (BlobFuse2 64 GiB read + 2 x 40 GiB up and down) are not in results.jsonl; their GB are added as recorded at the run.
    blob_targets = ("blobfuse2", "azcopy", "blob_", "cpp_sdk", "nvme_to_blob")
    pe_gb = sum(r["GiB"] * GiB_GB for r in rows if r.get("target", "").startswith(blob_targets) and r.get("rc") == 0)
    pe_gb += sum(s["GiB"] * GiB_GB for s in side if s.get("rc") == 0 and s["side"].startswith("blob_"))
    pe_gb += 85.9 + 240.3

    out = {"run": {"region": "swedencentral", "date": min(r["time"] for r in rows)[:10],
                   "defender_active_utc": mde_on.isoformat() if mde_on else None,
                   "records": len(rows), "failed_or_error_runs": len(bad)},
           "summary": summary, "ratio": ratio, "decision": decision,
           "cpu_breakdown_defender_on": cpu_breakdown(cpu_dir) if (cpu_dir / "summary.txt").exists() else None,
           "cost_100TiB_month": cost, "failed_or_error_runs": bad, "side": side,
           "private_endpoint_GB": round(pe_gb), "private_endpoint_usd": round(pe_gb * 0.01, 2)}
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    if "--check" in sys.argv:
        same = out_path.exists() and out_path.read_text(encoding="utf-8") == text
        print("ANALYZE_STORAGE_CHECK=" + ("PASS" if same else "FAIL"), out_path)
        return 0 if same else 1
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"ANALYZE_STORAGE=PASS records={len(rows)} groups={len(summary)} failed={len(bad)} pe_GB={round(pe_gb)} -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
