#!/usr/bin/env python3
"""Extra T2 target: BlobFuse2 in file_cache mode (cache on local NVMe, cold each run). Reuses bench.py helpers."""
import os, sys
sys.argv = ["bench.py", "--account", sys.argv[1], "--tests", "t2", "--targets", "blobfuse2_filecache"]
sys.path.insert(0, "/opt/brdma")
import bench  # noqa: E402

for run in (1, 2, 3):
    bench.sh("rm -rf /mnt/nvme/bf2fc && mkdir -p /mnt/nvme/bf2fc")
    bench.bf2_mount("data_fc", "/mnt/bf2fc")
    try:
        bench.measure("T2_small_rand_read", "blobfuse2_filecache", run, bench.reader_cmd("/mnt/bf2fc", "small.list", run),
                      50000 * (1 << 20) / bench.GiB, 50000, True)
    finally:
        bench.bf2_unmount("/mnt/bf2fc")
bench.status("done-t2fc")
print("T2FC_DONE", bench.now(), flush=True)
