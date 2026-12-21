#!/usr/bin/env bash
# Build Azure C++ SDK (vcpkg) and blobbench. Run as root in background; writes DONE/FAILED marker.
set -uo pipefail
B=/opt/brdma
exec > >(tee -a $B/logs/build_sdk.log) 2>&1
echo "=== build_sdk start $(date -Is)"
rm -f $B/build_sdk.DONE $B/build_sdk.FAILED
fail() { echo "FAILED: $1"; echo "$1" > $B/build_sdk.FAILED; exit 1; }
[ -d /opt/vcpkg ] || git clone -q --depth 1 https://github.com/microsoft/vcpkg /opt/vcpkg || fail clone
(cd /opt/vcpkg && git log -1 --format='vcpkg %H %ci')
/opt/vcpkg/bootstrap-vcpkg.sh -disableMetrics >/dev/null || fail bootstrap
export VCPKG_MAX_CONCURRENCY=96
/opt/vcpkg/vcpkg install azure-storage-blobs-cpp azure-identity-cpp --triplet x64-linux || fail vcpkg_install
/opt/vcpkg/vcpkg list | grep -E '^azure-' | tee $B/env/sdk_versions.txt
cmake -S $B/blobbench -B $B/blobbench/build -G Ninja -DCMAKE_TOOLCHAIN_FILE=/opt/vcpkg/scripts/buildsystems/vcpkg.cmake \
  -DCMAKE_BUILD_TYPE=Release >/dev/null || fail cmake
cmake --build $B/blobbench/build || fail build
ls -l $B/blobbench/build/blobbench
date -Is > $B/build_sdk.DONE
echo "=== build_sdk done $(date -Is)"
