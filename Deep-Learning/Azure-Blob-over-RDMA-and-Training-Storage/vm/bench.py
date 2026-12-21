#!/usr/bin/env python3
"""Step-2 test matrix on vm-brdma: AMLFS vs Blob (BlobFuse2 / azcopy / C++ SDK). Appends one JSON line per run."""
import argparse, json, os, shlex, subprocess, time
from datetime import datetime

B = "/opt/brdma"
CLK = os.sysconf("SC_CLK_TCK")
GiB = 1 << 30
ap = argparse.ArgumentParser()
ap.add_argument("--account", required=True)
ap.add_argument("--tests", default="t1,t2,t3,t5")
ap.add_argument("--targets", default="amlfs,blobfuse2,azcopy,nvme")
ap.add_argument("--runs", type=int, default=3)
ap.add_argument("--out", default=f"{B}/results/results.jsonl")
a = ap.parse_args()
URL = f"https://{a.account}.blob.core.windows.net"
TESTS = set(a.tests.split(","))
TARGETS = set(a.targets.split(","))
os.makedirs(os.path.dirname(a.out), exist_ok=True)
LOG = open(f"{B}/logs/bench_cmds.log", "a")
ENV = dict(os.environ, AZCOPY_AUTO_LOGIN_TYPE="MSI", AZCOPY_LOG_LOCATION=f"{B}/logs/azcopy",
           AZCOPY_JOB_PLAN_LOCATION="/mnt/nvme/azcopy_plans")


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def status(step, **kw):
    with open(f"{B}/bench_status.json", "w") as f:
        json.dump(dict(time=now(), step=step, pid=os.getpid(), **kw), f)


def sh(cmd, check=True, timeout=7200):
    t0 = time.time()
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, env=ENV)
    LOG.write(f"[{now()}] rc={p.returncode} {time.time()-t0:.1f}s $ {cmd}\n{p.stdout[-3000:]}{p.stderr[-3000:]}\n")
    LOG.flush()
    if check and p.returncode != 0:
        raise RuntimeError(f"rc={p.returncode}: {cmd}\n{p.stderr[-1500:]}")
    return p


def busy_s():
    with open("/proc/stat") as f:
        v = list(map(int, f.readline().split()[1:9]))
    user, nice, system, idle, iowait, irq, softirq, steal = v
    return (user + nice + system + irq + softirq + steal) / CLK


def drop_caches():
    sh("sync; echo 3 > /proc/sys/vm/drop_caches")
    if os.path.ismount("/mnt/amlfs"):
        sh("lctl set_param -n ldlm.namespaces.*.lru_size=clear", check=False)


def record(rec):
    rec["time"] = now()
    with open(a.out, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    short = {k: rec.get(k) for k in ("test", "target", "run", "rc", "seconds", "GBps", "files_per_s", "net_core_s_per_GiB", "errors")}
    print(json.dumps(short), flush=True)


def measure(test, target, run, cmd, gib, files=None, parse_json=False, extra=None):
    """Drop caches, take a 3 s idle baseline, run cmd, return the record (system-wide CPU, net of baseline)."""
    status(f"{test}/{target}/run{run}")
    drop_caches()
    b0 = busy_s(); time.sleep(3); base = (busy_s() - b0) / 3
    b0 = busy_s(); t0 = time.time()
    p = sh(cmd, check=False)
    dt = time.time() - t0
    busy = busy_s() - b0
    os.makedirs(f"{B}/results/raw", exist_ok=True)
    with open(f"{B}/results/raw/{test}_{target}_r{run}.out", "w") as f:
        f.write(f"$ {cmd}\n# rc={p.returncode} wall_s={dt:.3f}\n{p.stdout}\n# stderr\n{p.stderr}")
    rec = dict(test=test, target=target, run=run, rc=p.returncode, cmd=cmd, seconds=round(dt, 3), GiB=gib,
               GBps=round(gib * GiB / dt / 1e9, 3), sys_core_s=round(busy, 2), baseline_cores=round(base, 3),
               net_core_s_per_GiB=round((busy - base * dt) / gib, 4) if gib else None)
    if files:
        rec["files_per_s"] = round(files / dt, 1)
    if parse_json:
        try:
            j = json.loads(p.stdout.strip().splitlines()[-1])
            rec["tool"] = j
            if "seconds" in j and j.get("bytes"):
                rec["GBps"] = round(j["bytes"] / j["seconds"] / 1e9, 3)
                rec["errors"] = j.get("errors")
                if files:
                    rec["files_per_s"] = round(files / j["seconds"], 1)
        except Exception as e:  # keep the raw tail for diagnosis
            rec["parse_error"] = str(e)
    if p.returncode != 0:
        rec["stderr_tail"] = p.stderr[-1500:]
    if extra:
        rec.update(extra)
    record(rec)
    return rec


def bf2_mount(container, mnt):
    os.makedirs(mnt, exist_ok=True)
    sh(f"blobfuse2 mount {mnt} --config-file={B}/bf2_{container}.yaml")
    for _ in range(60):
        if os.path.ismount(mnt):
            return
        time.sleep(0.5)
    raise RuntimeError(f"blobfuse2 mount {mnt} not ready")


def bf2_unmount(mnt):
    sh(f"blobfuse2 unmount {mnt}", check=False)
    if os.path.ismount(mnt):
        sh(f"fusermount3 -u {mnt}", check=False)


def reader_cmd(root, lst, seed=None):
    s = f" --shuffle-seed {seed}" if seed is not None else ""
    return f"python3 {B}/reader.py --root {root} --list {B}/{lst} --threads 64{s}"


def fio_cmd(d, rw):
    return (f"fio --name=ckpt --directory={d} --rw={rw} --bs=16M --size=20G --numjobs=8 --ioengine=psync "
            f"--end_fsync={1 if rw == 'write' else 0} --fallocate=none --group_reporting --output-format=json")


def t1(run):
    if "amlfs" in TARGETS:
        measure("T1_big_seq_read", "amlfs", run, reader_cmd("/mnt/amlfs", "big.list"), 256, 256, True)
    if "blobfuse2" in TARGETS:
        bf2_mount("data", "/mnt/bf2data")
        try:
            measure("T1_big_seq_read", "blobfuse2", run, reader_cmd("/mnt/bf2data", "big.list"), 256, 256, True)
        finally:
            bf2_unmount("/mnt/bf2data")
    if "azcopy" in TARGETS:
        sh("rm -rf /mnt/nvme/dl_big")
        measure("T1_big_seq_read", "azcopy_to_nvme", run,
                f"azcopy copy '{URL}/data/big' /mnt/nvme/dl_big --recursive --log-level=ERROR --output-level=quiet", 256, 256)
        sh("rm -rf /mnt/nvme/dl_big")


def t2(run):
    if "amlfs" in TARGETS:
        measure("T2_small_rand_read", "amlfs", run, reader_cmd("/mnt/amlfs", "small.list", run), 50000 * (1 << 20) / GiB, 50000, True)
    if "blobfuse2" in TARGETS:
        bf2_mount("data", "/mnt/bf2data")
        try:
            measure("T2_small_rand_read", "blobfuse2", run, reader_cmd("/mnt/bf2data", "small.list", run), 50000 * (1 << 20) / GiB, 50000, True)
        finally:
            bf2_unmount("/mnt/bf2data")
    if "azcopy" in TARGETS:
        sh("rm -rf /mnt/nvme/dl_small")
        measure("T2_small_rand_read", "azcopy_to_nvme", run,
                f"azcopy copy '{URL}/data/small' /mnt/nvme/dl_small --recursive --log-level=ERROR --output-level=quiet",
                50000 * (1 << 20) / GiB, 50000)
        sh("rm -rf /mnt/nvme/dl_small")


def t3(run):
    if "amlfs" in TARGETS:
        d = f"/mnt/amlfs/ckpt/r{run}"
        sh(f"rm -rf {d}; mkdir -p {d}")
        measure("T3_ckpt_save", "amlfs", run, fio_cmd(d, "write"), 160)
        measure("T4_ckpt_restore", "amlfs", run, fio_cmd(d, "read"), 160)
        sh(f"rm -rf {d}")
    if "blobfuse2" in TARGETS:
        bf2_mount("ckpt", "/mnt/bf2ckpt")
        d = f"/mnt/bf2ckpt/direct_r{run}"
        try:
            sh(f"mkdir -p {d}")
            measure("T3_ckpt_save", "blob_direct_blobfuse2", run, fio_cmd(d, "write"), 160)
        finally:
            bf2_unmount("/mnt/bf2ckpt")
        bf2_mount("ckpt", "/mnt/bf2ckpt")
        try:
            measure("T4_ckpt_restore", "blob_direct_blobfuse2", run, fio_cmd(d, "read"), 160)
            sh(f"rm -rf {d}", check=False)
        finally:
            bf2_unmount("/mnt/bf2ckpt")
    if "nvme" in TARGETS:
        d = f"/mnt/nvme/ckpt/r{run}"
        sh(f"rm -rf {d}; mkdir -p {d}")
        measure("T3_ckpt_save", "nvme_local", run, fio_cmd(d, "write"), 160)
        measure("T3_ckpt_upload", "nvme_to_blob_azcopy", run,
                f"azcopy copy '{d}' '{URL}/ckpt/nvme_r{run}' --recursive --log-level=ERROR --output-level=quiet", 160)
        measure("T4_ckpt_restore", "nvme_local", run, fio_cmd(d, "read"), 160)
        r = f"/mnt/nvme/restore_r{run}"
        sh(f"rm -rf {r}")
        measure("T4_ckpt_restore", "blob_to_nvme_azcopy", run,
                f"azcopy copy '{URL}/ckpt/nvme_r{run}' '{r}' --recursive --log-level=ERROR --output-level=quiet", 160)
        sh(f"rm -rf {d} {r}")
        sh(f"azcopy remove '{URL}/ckpt/nvme_r{run}' --recursive --log-level=ERROR --output-level=quiet", check=False)


SDK_CFG = [  # size, count, threads, per-blob concurrency (chunk 8 MiB)
    (1 << 20, 8192, 64, 1), (5 << 20, 1638, 64, 1), (256 << 20, 64, 8, 8),
    (512 << 20, 32, 8, 8), (1 << 30, 16, 8, 8), (4 << 30, 4, 4, 16)]
BB = f"{B}/blobbench/build/blobbench"


def t5_prepare():
    for size, count, _, _ in SDK_CFG:
        status(f"T5 upload size={size}")
        sh(f"{BB} --url {URL} --container sdk --mode upload --prefix s{size}_ --size {size} --count {count} "
           f"--threads 32 --concurrency 8 --chunk {8 << 20}")


def t5(run):
    for size, count, thr, conc in SDK_CFG:
        gib = size * count / GiB
        measure("T5_sdk_download", f"cpp_sdk_{size >> 20}MiB", run,
                f"{BB} --url {URL} --container sdk --mode download --prefix s{size}_ --size {size} --count {count} "
                f"--threads {thr} --concurrency {conc} --chunk {8 << 20}", gib, count, True,
                extra={"blob_MiB": size >> 20, "count": count, "threads": thr, "concurrency": conc})


def main():
    status("start", tests=sorted(TESTS), targets=sorted(TARGETS))
    if "t5" in TESTS and not os.path.exists(f"{B}/results/t5_prepared"):
        t5_prepare()
        open(f"{B}/results/t5_prepared", "w").write(now())
    for run in range(1, a.runs + 1):
        for name, fn in (("t1", t1), ("t2", t2), ("t3", t3), ("t5", t5)):
            if name in TESTS:
                try:
                    fn(run)
                except Exception as e:
                    record(dict(test=name, target="(step)", run=run, rc=-1, error=str(e)[-1500:]))
    status("done")
    print("BENCH_DONE", now(), flush=True)


if __name__ == "__main__":
    main()
