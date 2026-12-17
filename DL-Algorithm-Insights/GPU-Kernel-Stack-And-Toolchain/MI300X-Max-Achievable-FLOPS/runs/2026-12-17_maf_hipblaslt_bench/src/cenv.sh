#!/usr/bin/env bash
# Inside the rocm/dev container: the GPU, the ROCm and hipBLASLt versions, the hipblaslt-bench binary we built and its hash.
set -u
cd /work
mkdir -p env out
echo "== os"; head -n 2 /etc/os-release
echo "== rocm"; cat /opt/rocm/.info/version | tee env/rocm_version.txt
echo "== agents"; rocminfo | grep -E "Marketing Name|Name: *gfx942|Compute Unit:|Max Clock Freq" | head -n 40 | tee env/rocminfo_gpu0.txt
n=$(rocminfo | grep -c "Name: *gfx942"); echo "gfx942 agents visible: $n"; [ "$n" -ge 1 ] || exit 3
echo "== hipblaslt package"; dpkg -l hipblaslt hipblaslt-dev rocm-smi-lib | awk '/^ii/ {print $2, $3}' | tee env/hipblaslt_pkg.txt
ls -la /opt/rocm/lib/libhipblaslt.so* | tee -a env/hipblaslt_pkg.txt
echo "== bench binary"; ls -la /work/bin/; (cd /work && sha256sum bin/hipblaslt-bench src/*.sh) | tee env/programs_sha256.txt
(cd /work && sha256sum bin/lib/*) | tee -a env/programs_sha256.txt
echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"
ldd /work/bin/hipblaslt-bench | grep -E "hipblaslt|rocm_smi|amdhip|lapack|blas|omp|not found" | tee env/bench_ldd.txt
grep -q "libhipblaslt.so.1 => /opt/rocm" env/bench_ldd.txt || { echo "bench does not load the image's libhipblaslt.so.1"; exit 4; }
LD_BIND_NOW=1 /work/bin/hipblaslt-bench --help > env/bench_help.txt 2>&1; echo "help rc=$? lines=$(wc -l < env/bench_help.txt)"
grep -E "initialization|rotating|cold_iters|print_kernel_info|use_gpu_timer" env/bench_help.txt | head -n 20
echo CENV_OK
