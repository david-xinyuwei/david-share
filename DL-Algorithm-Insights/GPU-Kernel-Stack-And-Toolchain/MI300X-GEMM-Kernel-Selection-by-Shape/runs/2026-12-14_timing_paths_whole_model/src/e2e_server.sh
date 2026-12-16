#!/usr/bin/env bash
# One end-to-end pass inside the container: start SGLang's server for Qwen3-1.7B-FP8 on GPU 0, wait for /health,
# run e2e_client.py, stop the server. Usage: bash e2e_server.sh <tag> [extra launch_server flags...]
# The caller's environment decides the GEMM path (AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE, --fp8-gemm-backend).
set -u
TAG=$1
shift
OUT=/work/out/e2e/$TAG
mkdir -p "$OUT/prof"
export SGLANG_TORCH_PROFILER_DIR=$OUT/prof
ARGS=(--model-path /work/models/Qwen3-1.7B-FP8 --host 127.0.0.1 --port 30000 --log-level info)
# first attempt 14:50Z: "--cuda-graph-max-bs" matched only as the start of --cuda-graph-max-bs-decode/-prefill and argparse
# stopped on the ambiguous option; it is dropped (defaults) and a flag now has to appear whole, as "[--flag]" or "[--flag VALUE".
for kv in "--disable-radix-cache" "--mem-fraction-static 0.5"; do
  flag=${kv%% *}
  if grep -qE -- "\[${flag}[] ]" /work/env/sglang_help.txt; then read -r -a parts <<< "$kv"; ARGS+=("${parts[@]}"); else echo "skip flag $flag (not in --help)"; fi
done
echo "env: SGLANG_USE_AITER=${SGLANG_USE_AITER:-} AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=${AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE:-} AITER_LOG_TUNED_CONFIG=${AITER_LOG_TUNED_CONFIG:-}"
echo "launch: python3 -m sglang.launch_server ${ARGS[*]} $*"
setsid python3 -m sglang.launch_server "${ARGS[@]}" "$@" > "/work/logs/e2e_${TAG}_server.log" 2>&1 &
SP=$!
stop() {
  kill -TERM -- -"$SP" 2>/dev/null
  for i in $(seq 1 30); do kill -0 "$SP" 2>/dev/null || break; sleep 1; done
  kill -KILL -- -"$SP" 2>/dev/null
  pkill -9 -f sglang.launch_server 2>/dev/null
  sleep 5
}
trap stop EXIT
T0=$(date +%s)
ok=0
for i in $(seq 1 480); do
  if ! kill -0 "$SP" 2>/dev/null; then echo "SERVER_DIED after $(( $(date +%s) - T0 ))s"; tail -n 40 "/work/logs/e2e_${TAG}_server.log"; break; fi
  if python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:30000/health', timeout=5)" 2>/dev/null; then ok=1; break; fi
  sleep 5
done
echo "health ok=$ok after $(( $(date +%s) - T0 ))s"
rc=1
if [ "$ok" = 1 ]; then
  python3 /work/src/e2e_client.py "$TAG"
  rc=$?
fi
L=/work/logs/e2e_${TAG}_server.log
echo "aiter lookups: found $(grep -c 'is tuned on cu_num' "$L")  not found $(grep -c 'not found tuned config' "$L")"
sed 's/\x1b\[[0-9;]*m//g' "$L" | grep -oE 'shape is M:[0-9]+, N:[0-9]+, K:[0-9]+, (found|not found)[^!]*' | sed -E 's/ in \/[^ ]+//' | sort | uniq -c | head -n 40
exit $rc
