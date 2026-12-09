# Round 2, first GPU check: can rocgdb stop a wave on this VM's GPU at all? Our own one-wave kernel (mfma_probe.hip
# built with -g), breakpoint by name before `run`. At the stop: the wave, the dispatch, the kernel's instructions; then
# a breakpoint at each of the two stores that write the MFMA results, and there lane 5 of the four accumulators.
# gdb's answers go to gdb_probe.txt, the amd-dbgapi log (level DBGAPI_LOG, default info) to dbgapi_probe.log.
# usage: OUT=<dir> rocgdb -q -nx -batch -x gdb_probe.py --args ./mfma_probe_g
import json
import os
import re

import gdb

OUT = os.environ["OUT"]
LANE = 5
os.makedirs(OUT, exist_ok=True)
T = open(os.path.join(OUT, "gdb_probe.txt"), "w", encoding="utf-8")
DBG = open(os.path.join(OUT, "dbgapi_probe.log"), "w", encoding="utf-8")


def ex(cmd, show=True):
    try:
        s = gdb.execute(cmd, to_string=True)
    except gdb.error as e:
        s = f"ERROR: {e}\n"
    keep = []
    for line in s.splitlines(True):
        if line.startswith("[amd-dbgapi-lib]"):
            DBG.write(line)
        else:
            keep.append(line)
    DBG.flush()
    s = "".join(keep)
    if show:
        T.write(f"(gdb) {cmd}\n{s}")
        T.flush()
    return s


R = {"stopped_in_wave": False, "stores": []}
for c in ("set pagination off", "set confirm off", "set breakpoint pending on", "set print thread-events off",
          "set print inferior-events off", "set debug amd-dbgapi-lib log-level " + os.environ.get("DBGAPI_LOG", "info")):
    ex(c)
ex("break two_mfma")
ex("run")
R["stopped_in_wave"] = "AMDGPU" in ex("thread")
if R["stopped_in_wave"]:
    for c in ("info agents", "info queues", "info dispatches", "info threads", "x/i $pc", "p $exec"):
        ex(c)
    dis = ex("disassemble")
    stores = re.findall(r"^\s*(?:=>)?\s*(0x[0-9a-f]+)\s*(?:<[^>]*>)?:\s*global_store_dwordx4\s+(v\d+),\s*v\[(\d+):(\d+)\]",
                        dis, re.M)
    R["mfma_lines"] = [line.strip() for line in dis.splitlines() if "v_mfma" in line]
    for addr, _, _, _ in stores:
        ex(f"break *{addr}")
    for addr, vaddr, lo, hi in stores:
        ex("continue")
        if "AMDGPU" not in ex("thread"):
            break
        ex("x/i $pc")
        vals = {}
        for r in range(int(lo), int(hi) + 1):
            out = ex(f"p/f $v{r}[{LANE}]")
            m = re.search(r"=\s*(-?[\d.eE+-]+)", out)
            vals[f"v{r}"] = float(m.group(1)) if m else out.strip()
        ex(f"p ${vaddr}[{LANE}]")
        R["stores"].append({"address": addr, "data": f"v[{lo}:{hi}]", "lane5": vals})
    ex("delete")
    ex("continue")
json.dump(R, open(os.path.join(OUT, "gdb_probe.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
T.write(f"GDB_PROBE={'DONE' if R['stopped_in_wave'] and len(R['stores']) == 2 else 'FAIL'} "
        f"stopped_in_wave={R['stopped_in_wave']} stores={len(R['stores'])}\n")
T.close()
