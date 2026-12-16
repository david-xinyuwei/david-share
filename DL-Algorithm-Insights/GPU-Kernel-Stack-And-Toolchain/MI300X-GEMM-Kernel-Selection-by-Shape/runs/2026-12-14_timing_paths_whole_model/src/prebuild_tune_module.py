"""Build one aiter tune module ahead of the tuner, with aiter's own build entry and the module's own settings.

Why (2026-12-14 18:38, during the run): inside the tuner's pool worker aiter's live worker budget came out as 1
(`ninja -v -j 1`, ninja's environment AITER_MAX_JOBS=1), so the CKTile tune module (80 instances) would compile one
file at a time, longer than the tuner's 1800 s per-shape watchdog. Same sources, flags and generator command as the
tuner would use (optCompilerConfig.json via get_args_of_build); only the number of parallel compile jobs differs.
aiter's per-module file lock (build_module, lock_<module>) keeps the tuner from building it a second time.

Usage, inside the container:  AITER_MAX_JOBS=72 python3 prebuild_tune_module.py module_gemm_a8w8_blockscale_bpreshuffle_cktile_tune
"""
import sys
import time

from aiter.jit import core

name = sys.argv[1]
d = core.get_args_of_build(name)
t0 = time.time()
core.build_module(
    md_name=name,
    srcs=d["srcs"],
    flags_extra_cc=d["flags_extra_cc"],
    flags_extra_hip=d["flags_extra_hip"],
    blob_gen_cmd=d["blob_gen_cmd"],
    extra_include=d["extra_include"],
    extra_ldflags=d["extra_ldflags"],
    verbose=d["verbose"],
    is_python_module=d["is_python_module"],
    is_standalone=d["is_standalone"],
    torch_exclude=d["torch_exclude"],
    third_party=d["third_party"],
    flags_extra_hip_per_source=d["flags_extra_hip_per_source"],
)
print(f"PREBUILD_DONE {name} {time.time() - t0:.1f}s")
