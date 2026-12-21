#!/usr/bin/env python3
"""Data-loader stand-in: N threads open/read/close every file in a list (same code for AMLFS and BlobFuse2)."""
import argparse, json, os, random, threading, time
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True)
ap.add_argument("--list", required=True)
ap.add_argument("--threads", type=int, default=64)
ap.add_argument("--bs", type=int, default=4 << 20)
ap.add_argument("--shuffle-seed", type=int)
a = ap.parse_args()

files = [l.strip() for l in open(a.list) if l.strip()]
if a.shuffle_seed is not None:
    random.Random(a.shuffle_seed).shuffle(files)
tl = threading.local()


def read_one(rel):
    buf = getattr(tl, "buf", None)
    if buf is None:
        buf = tl.buf = memoryview(bytearray(a.bs))
    n = 0
    try:
        fd = os.open(os.path.join(a.root, rel), os.O_RDONLY)
    except OSError:
        return 0, 1
    try:
        while True:
            r = os.readv(fd, [buf])
            if r <= 0:
                break
            n += r
    except OSError:
        return n, 1
    finally:
        os.close(fd)
    return n, 0


t0 = time.perf_counter()
with ThreadPoolExecutor(a.threads) as ex:
    res = list(ex.map(read_one, files))
dt = time.perf_counter() - t0
b = sum(x for x, _ in res)
err = sum(e for _, e in res)
print(json.dumps({"files": len(files), "bytes": b, "errors": err, "seconds": round(dt, 3),
                  "GBps": round(b / dt / 1e9, 3), "files_per_s": round(len(files) / dt, 1),
                  "threads": a.threads, "bs": a.bs, "shuffle_seed": a.shuffle_seed}))
