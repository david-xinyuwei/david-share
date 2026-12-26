#!/usr/bin/env bash
# Data layer of the hosted edition's image (hosted/Dockerfile.data), run inside the image build at /app.
# A clean clone carries neither the vendored three.js files nor the saved examples' STEP solids (both are git-ignored): they are
# fetched and built here, from the scripts in cad_saved/, as infra/vm-install.sh does on the VM. What the context has is kept.
set -euo pipefail
cd /app
if [ ! -f static/vendor/three/three.module.js ]; then
  # infra/up-hosted.ps1 puts the repository's tools/vendor_three.py into the build context: it downloads three.js r160
  # with the Python standard library and checks every file against its pinned SHA-256.
  python tools/vendor_three.py --dest static/vendor/three
fi
# three.module.js is 1.27 MB raw and about 330 KB gzipped; app.py serves the .gz when the browser accepts it.
find static/vendor -name '*.js' -exec gzip -kf9 {} \;

solids() { [ -d "$1" ] || { echo 0; return 0; }; find "$1" -mindepth 2 -maxdepth 2 -name model.step | wc -l; }
failed_ids() { { grep -m1 'done. failed:' "$1" | grep -o "'[a-z0-9_-]*'" | tr -d "'" | paste -sd ' ' -; } || true; }
if [ "$(solids cad_cache)" -eq 0 ]; then
  t=$(date +%s)
  python pregen_cad.py > /tmp/pregen-zh.log 2>&1 || true
  if ! grep -q "done. failed: none" /tmp/pregen-zh.log; then
    bad=$(failed_ids /tmp/pregen-zh.log)
    [ -n "$bad" ] || { tail -n 20 /tmp/pregen-zh.log; echo "pregen_cad.py did not finish"; exit 1; }
    # OpenCascade on Linux crashes in the edge-break pass of some solids; those are built again without the edge break.
    echo "failed in the edge-break pass: $bad; building them again without the edge break"
    CAD_EDGE_FINISH=0 python pregen_cad.py $bad > /tmp/pregen-zh-noedge.log 2>&1 || true
    grep -q "done. failed: none" /tmp/pregen-zh-noedge.log || { tail -n 20 /tmp/pregen-zh-noedge.log; exit 1; }
  fi
  echo "saved solids, Chinese part names: $(solids cad_cache) in $(( $(date +%s) - t )) s"
fi
if [ "$(solids cad_cache_en)" -eq 0 ]; then
  t=$(date +%s)
  python pregen_cad.py --lang en > /tmp/pregen-en.log 2>&1 || true
  grep -q "done. failed: none" /tmp/pregen-en.log || { tail -n 20 /tmp/pregen-en.log; exit 1; }
  echo "saved solids, English part names: $(solids cad_cache_en) in $(( $(date +%s) - t )) s"
fi
echo "BUILD_DATA=PASS three_js_files=$(find static/vendor -name '*.js' | wc -l) solids_zh=$(solids cad_cache) solids_en=$(solids cad_cache_en)"
