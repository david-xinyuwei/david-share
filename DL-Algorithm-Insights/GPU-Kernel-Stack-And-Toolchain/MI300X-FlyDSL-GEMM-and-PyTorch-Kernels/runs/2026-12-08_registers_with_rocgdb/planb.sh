#!/usr/bin/env bash
# Inside the container, when rocgdb cannot stop GPU waves on this VM: (1) the two v0 MFMAs alone on the example's
# data with one extra store after the first (mfma_probe.hip); (2) ATT instruction trace of the hipBLASLt kernel,
# CU 0 of every shader engine, launches 5 and 6 of linear_768_loop.py. Uses /work/venv_prof for rocprofv3.
set -u
mkdir -p /work/out/probe /work/out/att
echo "== mfma probe"
cd /work/out/probe || exit 2
cp /work/src/mfma_probe.hip . || exit 2
hipcc --offload-arch=gfx942 -O2 -save-temps -o mfma_probe mfma_probe.hip > build.log 2>&1
echo "hipcc rc=$?"
ls *.s 2> /dev/null
s=$(ls *gfx942*.s 2> /dev/null | head -n 1)
[ -n "$s" ] && awk '/^_Z8two_mfmaPKtS0_Pf:/{f=1} f && /v_mfma|global_store|s_endpgm/ {print NR": "$0} /s_endpgm/ {if (f) exit}' "$s" > probe_isa_lines.txt
cat probe_isa_lines.txt 2> /dev/null | head -n 20
./mfma_probe | tee probe_output.txt
echo "probe rc=${PIPESTATUS[0]}"
echo "== att decoder"
if ls /opt/rocm/lib/librocprof-trace-decoder.so > /dev/null 2>&1; then echo DECODER_IN_IMAGE
elif ls /work/att_lib/librocprof-trace-decoder.so > /dev/null 2>&1; then cp -a /work/att_lib/librocprof-trace-decoder.so* /opt/rocm/lib/ && echo DECODER_FROM_HOST
else echo DECODER_MISSING; fi
echo "== att"
export PATH=/work/venv_prof/bin:/opt/rocm/bin:$PATH
cd /work/prog || exit 3
cp /work/src/linear_768_loop.py /work/src/att_hblt.yaml . || exit 3
rm -rf att-hblt
timeout -k 15 900 rocprofv3 -i att_hblt.yaml -- python3 linear_768_loop.py > /work/out/att/att_run.log 2>&1
echo "att rc=$?"
[ -d att-hblt ] && cp -a att-hblt/. /work/out/att/
find /work/out/att -maxdepth 2 | head -n 40
ls /work/out/att/ui_output_* 2> /dev/null | grep -c '_wv' | sed 's/^/wave files: /'
echo "== gdb agents"
bash /work/src/gdb_agents.sh
echo PLANB_DONE
