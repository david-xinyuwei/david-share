"""Which hipBLASLt code object holds the kernel that ran, its metadata and its machine code.
python3 codeobj.py <strace openat log> <kernels.json from linear_768_trace.py> <out dir>
Writes opened_files.txt, notes_<file>.txt, meta_<kernel>.txt, disasm_<kernel>.s and codeobj.json."""
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter

LLVM = '/opt/rocm/llvm/bin'
strace_log, kernels_json, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, errors='replace')
    return r.returncode, r.stdout, r.stderr


names = sorted({k['name'][:-3] if k['name'].endswith('.kd') else k['name']
                for k in json.load(open(kernels_json)) if k['name'].startswith('Cijk_')})
print('kernels from the trace:', len(names))
for n in names:
    print('  ', n)

opened = []
for line in open(strace_log, errors='replace'):
    m = re.search(r'openat\(AT_FDCWD, "([^"]+)", [^)]*\) = (\d+)', line)
    if m and 'hipblaslt' in m.group(1).lower():
        opened.append(m.group(1))
with open(os.path.join(out, 'opened_files.txt'), 'w') as f:
    f.write('\n'.join(opened) + '\n')
print('hipblaslt files opened:', len(opened))
for p in opened:
    print('  ', p)

summary = {'kernels': names, 'opened': opened, 'objects': []}
cands = [x for x in dict.fromkeys(opened) if x.endswith(('.co', '.hsaco'))]
libdirs = {os.path.dirname(x) for x in opened if x.endswith(('.dat', '.yaml', '.co', '.hsaco'))}
holding = [c for c in cands if any(n.encode() in open(c, 'rb').read() for n in names)]
if not holding:  # code objects not opened as files, or packed: search the library folders by kernel name
    for d in sorted(libdirs):
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f)
            if f.endswith(('.co', '.hsaco')) and any(n.encode() in open(p, 'rb').read() for n in names):
                cands.append(p)
    summary['searched_dirs'] = sorted(libdirs)
    print('no opened code object held our kernels; searched', sorted(libdirs))
for p in cands:
    data = open(p, 'rb').read()
    fmt = ('elf' if data[:4] == b'\x7fELF' else 'bundle' if data.startswith(b'__CLANG_OFFLOAD_BUNDLE__')
           else 'compressed-bundle' if data[:4] == b'CCOB' else 'unknown')
    elf = p
    if fmt != 'elf':
        rc, lst, err = run([f'{LLVM}/clang-offload-bundler', '--list', '--type=o', f'--input={p}'])
        target = next((t for t in lst.split() if 'gfx942' in t), None)
        elf = os.path.join(out, os.path.basename(p) + '.gfx942.co')
        rc2, _, err2 = run([f'{LLVM}/clang-offload-bundler', '--unbundle', '--type=o', f'--input={p}',
                            f'--targets={target}', f'--output={elf}'])
        print('unbundle', p, fmt, 'targets', lst.split(), 'rc', rc, rc2, err.strip()[:200], err2.strip()[:200])
        if rc2 != 0:
            continue
        data = open(elf, 'rb').read()
    hits = [n for n in names if n.encode() in data]
    rc, notes, err = run([f'{LLVM}/llvm-readelf', '--notes', '--wide', elf])
    kcount = notes.count('.name:')
    obj = {'file': p, 'format': fmt, 'bytes': os.path.getsize(p), 'elf': elf, 'kernels_in_file': kcount, 'hits': hits}
    print(f'{os.path.basename(p)}: {fmt}, {obj["bytes"]} bytes, {kcount} kernels in it, holds {len(hits)} of ours')
    if not hits:
        summary['objects'].append(obj)
        continue
    with open(os.path.join(out, 'notes_' + os.path.basename(p) + '.txt'), 'w') as f:
        f.write(notes)
    if elf == p:  # an unbundled copy is already in <out>
        shutil.copyfile(p, os.path.join(out, os.path.basename(p)))
    obj['meta'] = {}
    top = min((len(m.group(1)) for m in re.finditer(r'^( *)- \.', notes, re.M)), default=0)
    blocks = re.split(r'\n(?=' + ' ' * top + r'- \.)', notes)  # one block per kernel entry of amdhsa.kernels
    for n in hits:
        short = re.search(r'MT\d+x\d+x\d+', n).group(0)
        block = next((b for b in blocks if re.search(r'\.name:\s+' + re.escape(n) + r'\s*$', b, re.M)), '')
        with open(os.path.join(out, f'meta_{short}.txt'), 'w') as f:
            f.write(block)
        fields = {}
        for key in ('.group_segment_fixed_size', '.private_segment_fixed_size', '.kernarg_segment_size',
                    '.max_flat_workgroup_size', '.sgpr_count', '.vgpr_count', '.agpr_count', '.wavefront_size',
                    '.sgpr_spill_count', '.vgpr_spill_count'):
            m = re.search(re.escape(key) + r':\s+(\d+)', block)
            fields[key] = int(m.group(1)) if m else None
        rc, asm, err = run([f'{LLVM}/llvm-objdump', '-d', '--mcpu=gfx942', f'--disassemble-symbols={n}', elf])
        if f'<{n}>:' not in asm:  # symbol filter missed: disassemble everything and cut out this kernel
            rc, full, err = run([f'{LLVM}/llvm-objdump', '-d', '--mcpu=gfx942', elf])
            m = re.search(r'^[0-9a-f]+ <' + re.escape(n) + r'>:\n(?:.*\n)*?(?=^[0-9a-f]+ <|\Z)', full, re.M)
            asm = m.group(0) if m else ''
            print('  fallback cut of the full disassembly:', 'found' if asm else 'NOT FOUND', len(full), 'chars')
        with open(os.path.join(out, f'disasm_{short}.s'), 'w') as f:
            f.write(asm)
        ops = [ln.split()[0] for ln in asm.splitlines() if re.match(r'^\s+[a-z_][a-z0-9_.]*\b.*//\s*[0-9A-Fa-f]{6,}:', ln)]
        cls = Counter()
        for op in ops:
            for c, rx in (('v_mfma', r'^v_mfma'), ('ds_read', r'^ds_read'), ('ds_write', r'^ds_write'),
                          ('global_load', r'^global_load'), ('buffer_load', r'^buffer_load'),
                          ('global_store', r'^global_store'), ('buffer_store', r'^buffer_store'),
                          ('s_waitcnt', r'^s_waitcnt'), ('s_barrier', r'^s_barrier'), ('branch', r'^s_cbranch|^s_branch')):
                if re.match(rx, op):
                    cls[c] += 1
        mfma = Counter(op for op in ops if op.startswith('v_mfma'))
        obj['meta'][n] = {'fields': fields, 'instructions': len(ops), 'classes': dict(cls), 'mfma_ops': dict(mfma),
                          'objdump_rc': rc, 'objdump_err': err.strip()[:300]}
        print(f'  {short}: {fields}')
        print(f'  {short}: {len(ops)} instructions, {dict(cls)}, mfma {dict(mfma)}')
    summary['objects'].append(obj)
json.dump(summary, open(os.path.join(out, 'codeobj.json'), 'w'), indent=1)
found = sum(len(o.get('meta', {})) for o in summary['objects'])
print('CODEOBJ_DONE found', found, 'of', len(names))
sys.exit(0 if found == len(names) and names else 3)
