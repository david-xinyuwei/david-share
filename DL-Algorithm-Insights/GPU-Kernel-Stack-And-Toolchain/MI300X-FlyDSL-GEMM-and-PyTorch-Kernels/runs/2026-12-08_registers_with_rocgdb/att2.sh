#!/usr/bin/env bash
# Round 2 ATT, inside the container: pyyaml in the profiling venv (round 1 stopped at "No module named 'yaml'"),
# the trace decoder (in the image, else the ROCm apt package, else the host's copy in /work/att_lib), then the same
# trace as round 1: hipBLASLt kernel, launches 5 and 6 of linear_768_loop.py, CU 0 of every shader engine.
set -u
mkdir -p /work/out3/att
echo "== decoder"
if ls /opt/rocm/lib/librocprof-trace-decoder.so > /dev/null 2>&1; then
  echo DECODER_IN_IMAGE
else
  apt-get install -y -qq rocprof-trace-decoder > /dev/null 2>&1
  if ls /opt/rocm/lib/librocprof-trace-decoder.so > /dev/null 2>&1; then echo DECODER_FROM_APT
  elif ls /work/att_lib/librocprof-trace-decoder.so > /dev/null 2>&1; then
    cp -a /work/att_lib/librocprof-trace-decoder.so* /opt/rocm/lib/ && echo DECODER_FROM_HOST
  else echo DECODER_MISSING; fi
fi
ls -la /opt/rocm/lib/ | grep -i trace-decoder
echo "== yaml"
/work/venv_prof/bin/pip install -q pyyaml || exit 4
/work/venv_prof/bin/python3 -c "import yaml; print('pyyaml', yaml.__version__)" || exit 4
echo "== att"
export PATH=/work/venv_prof/bin:/opt/rocm/bin:$PATH
cd /work/prog || exit 3
cp /work/src/linear_768_loop.py /work/src/att_hblt.yaml . || exit 3
rm -rf att-hblt
timeout -k 15 600 rocprofv3 -i att_hblt.yaml -- python3 linear_768_loop.py > /work/out3/att/att_run.log 2>&1
rc=$?
echo "att rc=$rc"
[ -d att-hblt ] && cp -a att-hblt/. /work/out3/att/
find /work/out3/att -maxdepth 4 -type d | head -n 20
echo "ui folders: $(find /work/out3/att -type d -name 'ui_output_*' | wc -l)  wave files: $(find /work/out3/att -name 'se*_wv*.json' | wc -l)"
tail -n 15 /work/out3/att/att_run.log
exit $rc
