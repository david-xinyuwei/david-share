# Cut the main K loop out of a final ISA file (label .. backward s_cbranch to it), count instruction kinds,
# and compare the opcode sequence with AMD's slides/data/v2_loop_isa.s.
# usage: python loop_isa.py <17_final_isa.s> [<amd v2_loop_isa.s>] [--out loop.s]
import difflib
import re
import sys
from collections import Counter
from pathlib import Path


def instr(lines):
    return [s.strip() for s in lines if s.strip() and not s.strip().startswith((";", ".", "//")) and not s.strip().endswith(":")]


def main_loop(text):
    lines = text.splitlines()
    best = None
    for j, s in enumerate(lines):
        m = re.match(r"\s*s_cbranch_\w+\s+(\.LBB\w+)", s)
        if not m:
            continue
        for i in range(j - 1, -1, -1):
            if lines[i].strip() == m.group(1) + ":":
                if best is None or j - i > best[1] - best[0]:
                    best = (i, j)
                break
    return lines[best[0]:best[1] + 1] if best else []


def kinds(ins):
    c = Counter(x.split()[0] for x in ins)
    pick = lambda p: sum(v for k, v in c.items() if k.startswith(p))
    return {"total": len(ins), "v_mfma": pick("v_mfma"), "ds_read": pick("ds_read"), "ds_write": pick("ds_write"),
            "global_load": pick("global_load") + pick("buffer_load"), "s_barrier": pick("s_barrier"),
            "s_waitcnt": pick("s_waitcnt"), "v_accvgpr": pick("v_accvgpr")}


ours = main_loop(Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace"))
oi = instr(ours)
print("ours:", kinds(oi), "label", ours[0].strip() if ours else None)
if len(sys.argv) > 2 and not sys.argv[2].startswith("--"):
    amd = instr(Path(sys.argv[2]).read_text(encoding="utf-8", errors="replace").splitlines())
    print("amd :", kinds(amd))
    ops_o, ops_a = [x.split()[0] for x in oi], [x.split()[0] for x in amd]
    sm = difflib.SequenceMatcher(a=ops_a, b=ops_o, autojunk=False)
    print(f"opcode sequence similarity {sm.ratio():.4f}; identical instructions (with operands): {sum(a == b for a, b in zip(amd, oi))}/{len(amd)}")
    for tag, a0, a1, b0, b1 in sm.get_opcodes():
        if tag != "equal":
            print(f"   {tag} amd[{a0}:{a1}] {ops_a[a0:a1][:6]} -> ours[{b0}:{b1}] {ops_o[b0:b1][:6]}")
if "--out" in sys.argv:
    Path(sys.argv[sys.argv.index("--out") + 1]).write_text("\n".join(ours) + "\n", encoding="utf-8")
