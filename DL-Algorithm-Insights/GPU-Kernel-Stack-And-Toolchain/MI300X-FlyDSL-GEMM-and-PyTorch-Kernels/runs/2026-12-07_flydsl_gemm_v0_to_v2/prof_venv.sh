#!/usr/bin/env bash
# Profiling venv: a copy of /work/venv whose torch loads the container's ROCm 7.2.4 runtime instead of the copies
# bundled in the torch wheel (two rocprofiler-register copies made rocprofv3 abort with "api registration failed
# with error code 16"). Only rocprofv3 runs (counters, ATT) use it; timing runs use /work/venv unchanged.
set -u
[ -d /work/venv_prof ] || cp -a /work/venv /work/venv_prof || exit 2
L=/work/venv_prof/lib/python3.12/site-packages/torch/lib
for f in libamdhip64.so libhsa-runtime64.so librocprofiler-register.so librocprofiler-sdk.so libroctx64.so libhsa-amd-aqlprofile64.so; do
  [ -e "$L/$f" ] || continue
  [ -L "$L/$f" ] || mv "$L/$f" "$L/$f.bundled"
  so=$(ls /opt/rocm/lib/$f.* 2> /dev/null | sort | tail -n 1)
  [ -n "$so" ] && ln -sf "$so" "$L/$f"
done
ls -la "$L" | grep -E "amdhip|hsa-|rocprof|roctx" | awk '{print $9, $10, $11}'
/work/venv_prof/bin/python3 -c "import torch; print('prof venv torch', torch.__version__, torch.cuda.get_device_name(0))" || exit 3
echo PROF_VENV_OK
