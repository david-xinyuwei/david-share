# Round 2 (2026-12-08), exec'd by gdb_regs.py and gdb_step.py: get the waves of KERNEL stopped at its first
# instruction. Round 1 set `break <kernel name>` before `run`; that pending breakpoint got a location in the hipBLASLt
# code object (gdb warned "Temporarily disabling breakpoints for unloaded shared library memory://..." at exit) and
# no wave stopped. Here: stop on the host in the HIP launch call, keep its call stack, list the GPU code objects
# loaded by then, look the kernel up in them, break at its address and continue. ENTRY_PENDING=1 keeps round 1's way.
# The amd-dbgapi library's own log (DBGAPI_LOG, default warning) goes to <OUT>/dbgapi_<TAG>.log, not the transcript.
import os
import re

import gdb

LAUNCH = ("hipExtModuleLaunchKernel", "hipModuleLaunchKernel", "hipLaunchKernel")


def dbgapi_split(s, dbg):
    """Move the [amd-dbgapi-lib] lines of a gdb answer into the dbgapi log; return the rest."""
    keep = []
    for line in s.splitlines(True):
        if line.startswith("[amd-dbgapi-lib]"):
            dbg.write(line)
        else:
            keep.append(line)
    dbg.flush()
    return "".join(keep)


def wave_of(ex):
    """The current GPU wave: id agent:queue:dispatch:wave, workgroup position, index in its workgroup. After a
    breakpoint hit `thread` names lane 0 (AMDGPU Lane a:q:d:w/0 (x,y,z)[...]), not the wave (round 3: the v0 step
    stopped and was read as no stop); the position comes from $_wave_id "(x,y,z)/n" (ROCgdb doc), else from the
    current line of `info threads`."""
    s = ex("thread", show=False)
    m = re.search(r"AMDGPU (?:Wave|Lane) (\d+:\d+:\d+:\d+)", s)
    if not m:
        return {"text": s.strip(), "id": None, "wg": None, "wave": None}
    p = re.search(r"\((\d+),(\d+),(\d+)\)/(\d+)", ex("output $_wave_id", show=False))
    if not p:
        cur = [x for x in ex("info threads", show=False).splitlines() if x.lstrip().startswith("*")]
        p = re.search(r"AMDGPU Wave [\d:]+ \((\d+),(\d+),(\d+)\)/(\d+)", cur[0]) if cur else None
    return {"text": s.strip(), "id": m.group(1), "wg": [int(p.group(i)) for i in (1, 2, 3)] if p else None,
            "wave": int(p.group(4)) if p else None}


def enter_kernel(kernel, ex, note, out_dir, tag):
    method = os.environ.get("ENTRY", "pending" if os.environ.get("ENTRY_PENDING") == "1" else "host_stop")
    info = {"method": method, "launch_stops": [], "kernel_addresses": [], "host_bt_file": None}
    ex("set debug amd-dbgapi-lib log-level " + os.environ.get("DBGAPI_LOG", "warning"))
    if method == "pending":
        ex(f"break {kernel}")
        ex("run")
        return info
    if method == "anchor_first":
        # Round 3b. Round 3 set `break *<address>` from the anchor wave after the first lin(A) had already run the
        # kernel, and still no wave stopped (amd-dbgapi made 6 writes). Here the anchor runs before any lin(A):
        # from its wave a pending `break <kernel name>` is created, so the breakpoint carries the GPU architecture
        # and is put into the code object when hipBLASLt loads it, before the kernel's first instruction ever runs.
        ex("break " + os.environ.get("ANCHOR", "two_mfma"))
        ex("run")
        th = ex("thread")
        if "AMDGPU" not in th and os.environ.get("CPU_TEST") != "1":
            info["error"] = "the anchor kernel did not stop in a GPU wave"
            return info
        ex("info dispatches")
        ex("delete")
        ex(f"break {kernel}")
        ex("info breakpoints")
        ex("continue")
        ex("info breakpoints")
        return info
    if method == "anchor":
        # Round 3. Round 2 showed why the hipBLASLt kernel never stopped: `break *<address>` issued from a CPU thread
        # makes a CPU breakpoint (gdb takes the architecture of the current thread; the hipBLASLt code object has no
        # debug information to say otherwise), and amd-dbgapi then wrote nothing (0 writes). Our own kernel built
        # with -g (two_mfma) did stop. So: stop a wave of that anchor kernel first, launched by the program after
        # hipBLASLt's code object is loaded; from that GPU wave, break at the kernel's address and continue.
        ex("break " + os.environ.get("ANCHOR", "two_mfma"))
        ex("run")
        th = ex("thread")
        if "AMDGPU" not in th and os.environ.get("CPU_TEST") != "1":
            info["error"] = "the anchor kernel did not stop in a GPU wave"
            return info
        ex("info dispatches")
        fs = ex(f"info functions ^{kernel}$")
        addrs = re.findall(r"^(0x[0-9a-f]+)\s+" + re.escape(kernel) + r"\s*$", fs, re.M)
        if not addrs:
            info["error"] = "kernel not found in the code objects loaded when the anchor stopped"
            return info
        info["kernel_addresses"] = addrs
        ex("delete")
        for a in addrs:
            ex(f"break *{a}")
        ex("info breakpoints")
        ex("continue")
        return info
    for f in LAUNCH:
        ex(f"break {f}")
    ex("run")
    for _ in range(40):
        if gdb.selected_inferior().pid == 0:
            info["error"] = "the process ended before the kernel was found"
            return info
        if "AMDGPU" in ex("thread", show=False):
            return info
        bt = ex("bt 40")
        m = re.search(r"#0\s+(?:0x[0-9a-f]+ in )?(\S+)", bt)
        info["launch_stops"].append(m.group(1) if m else "?")
        libs = ex("info sharedlibrary", show=False)
        gpu = [line.strip() for line in libs.splitlines() if "memory://" in line or "file://" in line]
        note("(gdb) info sharedlibrary   [only the GPU code objects, " + str(len(gpu)) + " of them]\n"
             + "".join(g + "\n" for g in gpu))
        fs = ex(f"info functions ^{kernel}$")
        addrs = re.findall(r"^(0x[0-9a-f]+)\s+" + re.escape(kernel) + r"\s*$", fs, re.M)
        if addrs:
            p = os.path.join(out_dir, f"host_bt_{tag}.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write(bt)
            info["host_bt_file"] = p
            info["kernel_addresses"] = addrs
            ex("delete")
            for a in addrs:
                ex(f"break *{a}")
            ex("continue")
            return info
        ex("continue")
    info["error"] = "kernel not found at 40 launch stops"
    return info
