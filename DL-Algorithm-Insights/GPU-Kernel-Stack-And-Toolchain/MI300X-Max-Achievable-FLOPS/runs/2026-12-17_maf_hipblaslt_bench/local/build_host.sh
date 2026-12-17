#!/usr/bin/env bash
# Build hipblaslt-bench for ROCm 7.2.4 on an x86_64 Linux machine with Docker (no GPU needed), as it was built for this run:
# a sparse clone of the rocm-7.2.4 tag, the host library and the bench client compiled inside the run's image by
# build_bench.sh, then the bench bundled with the four runtime libraries the image lacks.
# usage: bash build_host.sh <work dir>   ->  <work dir>/bundle/hipblaslt-bench, <work dir>/bundle/lib/, last line BUNDLE_OK
set -eu
W=$(realpath -m "${1:?usage: bash build_host.sh <work dir>}")
HERE=$(cd "$(dirname "$0")" && pwd)
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete@sha256:92f309c51b52cef8762867848f1529dee821624f23cd5df38455e819538f762f
mkdir -p "$W" && cd "$W"
if [ ! -d rocm-libraries ]; then
  git clone --filter=blob:none --no-checkout --depth 1 --branch rocm-7.2.4 https://github.com/ROCm/rocm-libraries.git
  git -C rocm-libraries sparse-checkout init --cone
  git -C rocm-libraries sparse-checkout set projects/hipblaslt shared cmake
  git -C rocm-libraries checkout rocm-7.2.4 || git -C rocm-libraries checkout
fi
git -C rocm-libraries log -1 --format='rocm-libraries %H %ci'
cp "$HERE/build_bench.sh" "$W/build_inner.sh"
docker run --rm -v "$W":/src -w /src "$IMG" bash /src/build_inner.sh > "$W/build.log" 2>&1 || { tail -n 20 "$W/build.log"; exit 1; }
grep '^BUILD_SECONDS=' "$W/build.log"
rm -rf "$W/bundle" && mkdir -p "$W/bundle/lib"
cp "$W/build/clients/hipblaslt-bench" "$W/bundle/"
docker run --rm -v "$W":/src "$IMG" bash -c '
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq liblapack3 libblas3 >/dev/null 2>&1
for l in liblapack.so.3 libblas.so.3 libgfortran.so.5 libquadmath.so.0; do
  p=$(ldconfig -p | awk -v l=$l "\$1==l {print \$NF; exit}"); cp -L "$p" /src/bundle/lib/$l; done
dpkg -l liblapack3 libblas3 libgfortran5 | awk "/^ii/ {print \$2, \$3}" > /src/bundle/lib/PACKAGES.txt'
docker run --rm -v "$W/bundle":/work/bin -e LD_LIBRARY_PATH=/work/bin/lib:/opt/rocm/llvm/lib "$IMG" bash -c '
ldd /work/bin/hipblaslt-bench | grep -E "libhipblaslt|liblapack|not found"
LD_BIND_NOW=1 /work/bin/hipblaslt-bench --help > /tmp/h.txt 2>&1; echo "help rc=$? lines=$(wc -l < /tmp/h.txt)"
grep -c -E "initialization|rotating|use_gpu_timer|print_kernel_info" /tmp/h.txt
cd /work/bin && sha256sum hipblaslt-bench lib/* && cat lib/PACKAGES.txt'
echo BUNDLE_OK
