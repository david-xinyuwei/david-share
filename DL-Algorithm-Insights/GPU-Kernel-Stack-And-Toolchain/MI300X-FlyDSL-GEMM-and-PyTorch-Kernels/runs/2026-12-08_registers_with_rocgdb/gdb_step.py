# rocgdb script: stop at a kernel's first instruction and single-step one wave until it ends, logging every
# instruction it executes (gdb_step_<TAG>.tsv). After each MFMA the four accumulators of lane 5 are read, before each
# store its data and address registers. FULL=1 also writes every step as gdb commands with gdb's own answers
# (gdb_step_<TAG>.txt; used for the 43-instruction FlyDSL kernel).
# Round 2: the waves are stopped through gdb_entry.py (host stop in the launch call, then a breakpoint at the kernel's
# address; ENTRY_PENDING=1 keeps round 1's `break <name>`, used by the CPU rehearsal); WGX picks the workgroup.
# usage: OUT=<dir> KERNEL=<name> TAG=<tag> [WAVE=<wave index in its workgroup>] [WGX=<workgroup x>] [FULL=1]
#        [MAXSTEPS=6000] [SRC=/work/src] rocgdb -q -nx -batch -x gdb_step.py --args <program and args>
import json
import os
import re
import struct

import gdb

OUT = os.environ["OUT"]
KERNEL = os.environ["KERNEL"]
TAG = os.environ["TAG"]
WAVE = int(os.environ.get("WAVE", "0"))
WGX = int(os.environ["WGX"]) if os.environ.get("WGX") else None
FULL = os.environ.get("FULL") == "1"
MAXSTEPS = int(os.environ.get("MAXSTEPS", "6000"))
LANE = 5
os.makedirs(OUT, exist_ok=True)
T = open(os.path.join(OUT, f"gdb_step_{TAG}.txt"), "w", encoding="utf-8")
S = open(os.path.join(OUT, f"gdb_step_{TAG}.tsv"), "w", encoding="utf-8")
S.write("step\toffset\tinstruction\tlane5_after_or_before\n")
DBG = open(os.path.join(OUT, f"dbgapi_step_{TAG}.log"), "w", encoding="utf-8")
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
    except gdb.error:
        return None


def lane(r):
    """Lane LANE of a vector register as a 32-bit pattern."""
    try:
        e = gdb.parse_and_eval("$" + r)[LANE]
        if e.type.strip_typedefs().code == gdb.TYPE_CODE_FLT:
            return struct.unpack("<I", struct.pack("<f", float(e)))[0]
        return int(e) & 0xFFFFFFFF
    except Exception:
        return None


def first_reg(op):
    m = re.match(r"([av])\[(\d+):\d+\]", op) or re.match(r"([av])(\d+)$", op)
    return f"{m.group(1)}{m.group(2)}" if m else None


def wave():
    s = ex("thread", show=False)
    if os.environ.get("CPU_TEST") == "1" and "Current thread" in s:  # local rehearsal on a CPU program
        return {"text": s.strip(), "id": "cpu", "wg": None, "wave": 0}
    return wave_of(ex)


R = {"kernel": KERNEL, "tag": TAG, "lane": LANE, "mfma": [], "stores": [], "steps": 0}
for c in ("set pagination off", "set confirm off", "set breakpoint pending on", "set print thread-events off",
          "set print inferior-events off", "handle SIGPIPE nostop noprint pass"):
    ex(c, show=FULL)
R["entry"] = enter_kernel(KERNEL, ex, note, OUT, TAG)
w = wave()
tries = 0
while w["id"] is not None and (w["wave"] != WAVE or (WGX is not None and w["wg"] and w["wg"][0] != WGX)) \
        and tries < 64:
    ex("continue", show=False)
    w = wave()
    tries += 1
def _rest():
    R["wave"] = w
    ex("info threads")
    ex("thread")
    m = re.search(r"is at (0x[0-9a-f]+)", ex(f"info address {KERNEL}", show=FULL))
    base = int(m.group(1), 16) if m else int(gdb.parse_and_eval("$pc"))
    if R["entry"]["kernel_addresses"]:  # stopped by `break *<kernel address>`: the pc is the kernel's first instruction
        base = int(gdb.parse_and_eval("$pc"))
    R["kernel_address"] = hex(base)
    ex("delete", show=FULL)
    me = gdb.selected_thread()
    c35 = None
    n = 0
    while n < MAXSTEPS and me.is_valid():
        pc = int(gdb.parse_and_eval("$pc"))
        xi = ex("x/i $pc", show=FULL)
        first = xi.strip().splitlines()[0] if xi.strip() else ""
        ins = first.split(":\t", 1)[1].strip() if ":\t" in first else first.split(": ", 1)[-1].strip()
        n += 1
        note = ""
        if re.match(r"(global|buffer)_store", ins):
            ops = [o.strip() for o in ins.split(None, 1)[1].split(",")]
            addr_op, data_op = (ops[0], ops[1]) if ins.startswith("global") else (ops[1], ops[0])
            a, d = lane(first_reg(addr_op) or addr_op), lane(first_reg(data_op) or data_op)
            st = {"step": n, "offset": pc - base, "instruction": ins, "addr_reg": addr_op, "addr_lane5": a,
                  "data_reg": data_op, "data_lane5_hex": None if d is None else hex(d),
                  "data_lane5_f32": None if d is None else f32(d)}
            if ins.startswith("global"):
                st["s6"], st["s7"] = sreg("s6"), sreg("s7")
                mo = re.search(r"offset:(\d+)", ins)
                if None not in (st["s6"], st["s7"], a):
                    off = a + (int(mo.group(1)) if mo else 0)
                    st["address"] = hex((st["s6"] | (st["s7"] << 32)) + off)
                    if off == (3 * 32 + 5) * 4:  # C is fp32, row-major 32 x 32: C[3,5] is 404 bytes in
                        c35 = int(st["address"], 16)
            R["stores"].append(st)
            note = f"{addr_op}={a} {data_op}={st['data_lane5_hex']}"
            if FULL and n <= 80:
                ex(f"p ${first_reg(addr_op)}[{LANE}]")
                ex(f"p/f ${first_reg(data_op)}[{LANE}]")
        if ins.startswith("s_endpgm") and FULL and c35 is not None:
            ex(f"x/1fw {c35:#x}")
        ex("stepi", show=FULL)
        if ins.startswith("v_mfma") and me.is_valid():
            dst = re.match(r"\S+\s+([av])\[(\d+):(\d+)\]", ins)
            if dst:
                p, s0 = dst.group(1), int(dst.group(2))
                vals = [lane(f"{p}{s0 + k}") for k in range(4)]
                R["mfma"].append({"step": n, "offset": pc - base, "instruction": ins,
                                  "lane5": {f"{p}{s0 + k}": (None if v is None else f32(v)) for k, v in enumerate(vals)}})
                note = " ".join(f"{p}{s0 + k}={'?' if v is None else f'{f32(v):g}'}" for k, v in enumerate(vals))
                if FULL:
                    ex(f"p/f ${p}{s0 + 3}[{LANE}]")
        S.write(f"{n}\t{pc - base}\t{ins}\t{note}\n")
    R["steps"] = n
    R["ended"] = not me.is_valid()
    R["c35_address"] = None if c35 is None else hex(c35)
    classes = {}
    S.flush()
    for line in open(os.path.join(OUT, f"gdb_step_{TAG}.tsv"), encoding="utf-8").read().splitlines()[1:]:
        p = line.split("\t")
        if len(p) >= 3 and p[2]:
            k = p[2].split()[0]
            k = re.sub(r"_(b|u|i|f|e)\d+.*$|_dword.*$|_short.*$|_e32$|_e64$", "", k)
            classes[k] = classes.get(k, 0) + 1
    R["by_mnemonic"] = dict(sorted(classes.items(), key=lambda kv: -kv[1]))
    json.dump(R, open(os.path.join(OUT, f"gdb_step_{TAG}.json"), "w"), indent=1)
    T.write(f"GDB_STEP=DONE tag={TAG} steps={n} ended={R['ended']} mfma={len(R['mfma'])} stores={len(R['stores'])}\n")
    T.close()
    S.close()

if w["id"] is None:
    T.write("GDB_STEP=FAIL no GPU stop\n")
    json.dump(R, open(os.path.join(OUT, f"gdb_step_{TAG}.json"), "w"), indent=1)
    T.close()
else:
    _rest()
