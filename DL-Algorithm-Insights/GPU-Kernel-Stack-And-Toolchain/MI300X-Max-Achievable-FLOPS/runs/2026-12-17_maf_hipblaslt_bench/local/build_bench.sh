#!/bin/bash
set -x
export DEBIAN_FRONTEND=noninteractive
t0=$(date +%s)
apt-get update -qq && apt-get install -y -qq gfortran liblapack-dev libblas-dev libmsgpack-cxx-dev git python3-pip python3-venv ninja-build > /tmp/apt.log 2>&1 || { tail -20 /tmp/apt.log; exit 11; }
python3 -m pip install -q --break-system-packages 'cmake>=3.25.2,<4' || exit 12
git config --global --add safe.directory '*'
cmake --version | head -1
cd /src/rocm-libraries/projects/hipblaslt || exit 13
cmake -S . -B /src/build -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=/opt/rocm \
  -DCMAKE_CXX_COMPILER=/opt/rocm/llvm/bin/amdclang++ -DCMAKE_C_COMPILER=/opt/rocm/llvm/bin/amdclang \
  -DGPU_TARGETS=gfx942 \
  -DHIPBLASLT_ENABLE_DEVICE=OFF -DHIPBLASLT_ENABLE_HOST=ON -DHIPBLASLT_ENABLE_CLIENT=ON \
  -DHIPBLASLT_BUILD_TESTING=OFF -DHIPBLASLT_ENABLE_SAMPLES=OFF -DHIPBLASLT_ENABLE_ROCROLLER=OFF \
  -DHIPBLASLT_ENABLE_BLIS=OFF -DHIPBLASLT_BUNDLE_PYTHON_DEPS=OFF -DCMAKE_SKIP_BUILD_RPATH=ON > /src/cmake_config.log 2>&1 || { tail -40 /src/cmake_config.log; exit 14; }
cmake --build /src/build --target hipblaslt-bench -j 30 > /src/cmake_build.log 2>&1 || { tail -60 /src/cmake_build.log; exit 15; }
ls -la /src/build/clients/hipblaslt-bench* 2>/dev/null || find /src/build -name 'hipblaslt-bench' -type f
echo BUILD_SECONDS=$(( $(date +%s) - t0 ))