"""Versions and the libraries a bf16 matmul actually maps in: torch commit, BLAS backend, libhipblaslt path and version,
the hipBLASLt kernel library folder. Also copies the installed linear.py / functional.py into <out>/pysrc with SHA-256.
python3 versions.py <out dir>"""
import ctypes
import hashlib
import os
import shutil
import sys

import torch

out = sys.argv[1]
os.makedirs(os.path.join(out, 'pysrc'), exist_ok=True)
print('torch', torch.__version__, 'git_version', torch.version.git_version, 'hip', torch.version.hip)
print('preferred_blas_library', torch.backends.cuda.preferred_blas_library())
tdir = os.path.dirname(torch.__file__)
print('torch dir', tdir)
a = torch.ones(32, 32, dtype=torch.bfloat16, device='cuda')
print('warm matmul sum', (a @ a.T).float().sum().item())
libs = sorted({line.split()[-1] for line in open('/proc/self/maps')
               if any(s in line for s in ('hipblaslt', 'amdhip64', 'libtorch_hip', 'hipblas.so', 'rocblas'))})
for lib in libs:
    print('mapped', lib)
hb = os.path.join(tdir, 'lib', 'hipblaslt', 'library')
print('hipblaslt library dir', hb, 'exists', os.path.isdir(hb))
if os.path.isdir(hb):
    files = sorted(os.listdir(hb))
    size = sum(os.path.getsize(os.path.join(hb, f)) for f in files)
    print('files', len(files), 'with gfx942 in the name', sum('gfx942' in f for f in files), 'MB', round(size / 2**20, 1))
    for f in files:
        if f.startswith('TensileLibrary') and 'gfx942' in f:
            print('  ', f, os.path.getsize(os.path.join(hb, f)))
try:
    lib = ctypes.CDLL(next(x for x in libs if 'libhipblaslt' in x))
    h = ctypes.c_void_p()
    print('hipblasLtCreate', lib.hipblasLtCreate(ctypes.byref(h)))
    v = ctypes.c_int()
    print('hipblasLtGetVersion', lib.hipblasLtGetVersion(h, ctypes.byref(v)), 'version', v.value)
    buf = ctypes.create_string_buffer(256)
    print('hipblasLtGetGitRevision', lib.hipblasLtGetGitRevision(h, buf), 'git', buf.value.decode(errors='replace'))
except Exception as ex:  # noqa: BLE001 - record what this build offers
    print('hipblaslt version: error', repr(ex))
for rel in ('nn/modules/linear.py', 'nn/functional.py'):
    src = os.path.join(tdir, rel)
    dst = os.path.join(out, 'pysrc', os.path.basename(rel))
    shutil.copyfile(src, dst)
    print('copied', rel, hashlib.sha256(open(dst, 'rb').read()).hexdigest())
print('VERSIONS_DONE')
