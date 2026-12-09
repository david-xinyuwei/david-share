# rocgdb script for linear_768.py: stop the hipBLASLt kernel (…_MT16x16x256_…_WG16_4_4) where C[3,5] is made and
# read, in every wave, the registers that hold it: the tail-loop counters s12/s13 and accumulator a0-a3 (64 lanes),
# the four partial sums added through LDS (v8, v12-v14), the bf16 value and byte offset of the store; count every
# MFMA executed per wave. Each command with gdb's own output goes to gdb_regs.txt, the numbers to gdb_regs.json.
# Round 2: the waves are stopped through gdb_entry.py (host stop in the launch call, then a breakpoint at the kernel's
# address); the host call stack of that launch goes to host_bt_regs.txt, the amd-dbgapi log to dbgapi_regs.log.
# usage: OUT=<dir> KERNEL=<kernel name> [SRC=/work/src] [DBGAPI_LOG=info]
#        rocgdb -q -nx -batch -x gdb_regs.py --args python3 linear_768.py
import json
import os
import re
import struct

import gdb

OUT = os.environ["OUT"]
KERNEL = os.environ["KERNEL"]
LANE = 5
# offsets from the kernel's first instruction (stop_offsets.py on the 2026-12-08 disassembly of the .co)
STOPS = {"tail_loop_begin": 6832, "tail_loop_end": 7040, "lsu_add": 7460, "lsu_sum": 7472,
         "store_e0": 10956, "store_e1": 11152}
MFMA = [4820, 4832, 4844, 4880, 5048, 5060, 5072, 5108, 5160, 5172, 5184, 5196, 7008]
os.makedirs(OUT, exist_ok=True)
T = open(os.path.join(OUT, "gdb_regs.txt"), "w", encoding="utf-8")
DBG = open(os.path.join(OUT, "dbgapi_regs.log"), "w", encoding="utf-8")
exec(open(os.path.join(os.environ.get("SRC", "/work/src"), "gdb_entry.py"), encoding="utf-8").read())


def ex(cmd, show=True):
    try:
        s = gdb.execute(cmd, to_string=True)
    except gdb.error as e:
        s = f"ERROR: {e}\n"
    s = dbgapi_split(s, DBG)
    if show:
        T.write(f"(gdb) {cmd}\n{s}")
        T.flush()
    return s


def note(text):
    T.write(text)
    T.flush()


def f32(bits):
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def sreg(r):
    try:
        return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFF
    except gdb.error as e:
        return f"ERR {e}"


def vreg(r):
    """All lanes of a vector register as 32-bit patterns."""
    try:
        v = gdb.parse_and_eval("$" + r)
        lo, hi = v.type.strip_typedefs().range()
        out = []
        for i in range(lo, hi + 1):
            e = v[i]
            if e.type.strip_typedefs().code == gdb.TYPE_CODE_FLT:
                out.append(struct.unpack("<I", struct.pack("<f", float(e)))[0])
            else:
                out.append(int(e) & 0xFFFFFFFF)
        return out
    except Exception as e:  # register missing or not a vector
        return f"ERR {e}"


def wave():
    return wave_of(ex)


R = {"kernel": KERNEL, "lane": LANE, "stops": STOPS, "mfma_offsets": MFMA, "hits": [], "mfma_hits": {}}
for c in ("set pagination off", "set confirm off", "set breakpoint pending on", "set print thread-events off",
          "set print inferior-events off", "handle SIGPIPE nostop noprint pass"):
    ex(c)
R["entry"] = enter_kernel(KERNEL, ex, note, OUT, "regs")
def _rest():
    for c in ("info agents", "info queues", "info dispatches", "info threads", "thread", "x/3i $pc", "info symbol $pc"):
        ex(c)
    m = re.search(r"is at (0x[0-9a-f]+)", ex(f"info address {KERNEL}"))
    base = int(m.group(1), 16) if m else int(gdb.parse_and_eval("$pc"))
    if R["entry"]["kernel_addresses"]:  # stopped by `break *<kernel address>`: the pc is the kernel's first instruction
        base = int(gdb.parse_and_eval("$pc"))
    R["kernel_address"] = hex(base)
    R["entry_pc_minus_base"] = int(gdb.parse_and_eval("$pc")) - base
    ex("delete")
    where = {}
    for name, off in STOPS.items():
        ex(f"break *{base + off:#x}")
        where[base + off] = name
    for off in MFMA:
        if base + off not in where:
            ex(f"break *{base + off:#x}", show=False)
            where[base + off] = f"mfma+{off}"

    shown_mem = False
    for i in range(400):
        s = ex("continue", show=False)
        if gdb.selected_thread() is None or gdb.selected_inferior().pid == 0:
            T.write(f"(gdb) continue\n{s}")
            break
        pc = int(gdb.parse_and_eval("$pc"))
        name = where.get(pc)
        if name is None:
            T.write(f"(gdb) continue\n{s}")
            continue
        w = wave()
        if name.startswith("mfma+"):
            key = f"{w['id']}|{pc - base}"
            R["mfma_hits"][key] = R["mfma_hits"].get(key, 0) + 1
            continue
        rec = {"stop": name, "wave": w, "s": {r: sreg(r) for r in ("s2", "s3", "s12", "s13")}}
        if name.startswith("tail"):
            rec["a"] = {f"a{k}": vreg(f"a{k}") for k in range(4)}
        elif name.startswith("lsu"):
            rec["v"] = {r: vreg(r) for r in ("v8", "v12", "v13", "v14")}
        else:
            rec["v"] = {r: vreg(r) for r in ("v8", "v13", "v15")}
            rec["s"].update({r: sreg(r) for r in ("s68", "s69", "s70", "s71")})
        R["hits"].append(rec)
        if rec["s"]["s2"] != 0 or rec["s"]["s3"] != 0:
            continue
        # the workgroup whose tile holds C[3,5]: show the commands and gdb's own answers
        T.write(f"(gdb) continue\n{s}")
        ex("thread")
        ex("x/i $pc")
        ex("p $s2")
        ex("p $s3")
        if name.startswith("tail"):
            ex("p $s12")
            ex("p $s13")
            ex(f"p/f $a3[{LANE}]")
        elif name == "lsu_add":
            for r in ("v8", "v12", "v13", "v14"):
                ex(f"p/f ${r}[{LANE}]")
        elif name == "lsu_sum":
            ex(f"p/f $v8[{LANE}]")
        else:
            reg = "v13" if name == "store_e0" else "v15"
            ex(f"p/x $v8[{LANE}]")
            ex(f"p ${reg}[{LANE}]")
            ex("p/x $s68")
            ex("p/x $s69")
            offs = rec["v"][reg]
            if not shown_mem and isinstance(offs, list) and offs[LANE] == (3 * 32 + 5) * 2:
                addr = rec["s"]["s68"] | ((rec["s"]["s69"] & 0xFFFF) << 32)
                ex("stepi")
                ex(f"x/1hx {addr + offs[LANE]:#x}")
                R["c35_address"] = hex(addr + offs[LANE])
                shown_mem = True

    R["mfma_total"] = sum(R["mfma_hits"].values())
    json.dump(R, open(os.path.join(OUT, "gdb_regs.json"), "w"), indent=1)
    T.write(f"GDB_REGS=DONE hits={len(R['hits'])} mfma_total={R['mfma_total']}\n")
    T.close()

if "AMDGPU" not in ex("thread", show=False):
    R["error"] = "did not stop in a GPU wave"
    json.dump(R, open(os.path.join(OUT, "gdb_regs.json"), "w"), indent=1)
    T.write("GDB_REGS=FAIL no GPU stop\n")
    T.close()
else:
    _rest()
