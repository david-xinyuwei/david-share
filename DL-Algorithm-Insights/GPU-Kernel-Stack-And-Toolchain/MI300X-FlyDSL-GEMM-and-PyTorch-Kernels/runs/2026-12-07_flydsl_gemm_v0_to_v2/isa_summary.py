# Summarize final ISA files: instruction counts and kernel resource metadata.
# usage: python isa_summary.py <dumps.tgz | dumps dir>
import re
import sys
import tarfile
from collections import Counter
from pathlib import Path


def isa_files(src):
    p = Path(src)
    if p.is_dir():
        for f in sorted(p.rglob("17_final_isa.s")):
            yield str(f.relative_to(p)), f.read_text(encoding="utf-8", errors="replace")
    else:
        with tarfile.open(src) as t:
            for m in sorted(t.getmembers(), key=lambda m: m.name):
                if m.name.endswith("17_final_isa.s"):
                    yield m.name, t.extractfile(m).read().decode("utf-8", "replace")


META = (".vgpr_count", ".agpr_count", ".sgpr_count", ".group_segment_fixed_size",
        ".private_segment_fixed_size", ".max_flat_workgroup_size", ".name")
for name, text in isa_files(sys.argv[1]):
    ops = Counter()
    body = False
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"^[A-Za-z_]\w*:\s*$", line):  # the kernel's entry label; instructions run from here to s_endpgm
            body = True
            continue
        if not body or not s or s.startswith((";", ".", "//")) or s.endswith(":"):
            continue
        ops[s.split()[0]] += 1
        if s.startswith("s_endpgm"):
            break
    total = sum(ops.values())
    print(f"== {name}: {total} instructions")
    for k in ("v_mfma", "global_load", "buffer_load", "ds_read", "ds_write", "s_waitcnt", "s_barrier", "global_store", "buffer_store", "s_cbranch"):
        n = sum(v for op, v in ops.items() if op.startswith(k))
        if n:
            print(f"   {k:<14} {n}")
    for m in META:
        hit = re.search(rf"^\s*{re.escape(m)}:\s*(.+)$", text, re.M)
        if hit:
            print(f"   {m} = {hit.group(1).strip()}")
