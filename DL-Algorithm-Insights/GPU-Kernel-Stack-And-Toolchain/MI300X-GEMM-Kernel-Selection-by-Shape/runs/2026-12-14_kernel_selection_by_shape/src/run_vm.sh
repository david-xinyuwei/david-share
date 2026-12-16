#!/usr/bin/env bash
# MI300X instance 0, one session: FP8 blockscale GEMM, N = 4096, K = 2048, M = 1 / 1024 / 4096 / 16384.
# 1 which kernel aiter picks with its own tables; 2 the aiter tuner over every candidate; 3 the tuned table hit at run time;
# 4 default CK vs the table in HIP graphs; 5 the SGLang layer above aiter; 6 code objects for the ISA (read later on FY27).
# Started by source/e2e.ps1:  setsid nohup bash /mnt/gemm-shape/src/run_vm.sh > /mnt/gemm-shape/nohup.log 2>&1 < /dev/null &
set -u
RUN=/mnt/gemm-shape
IMG=lmsysorg/sglang-rocm:v1.0.0-rocm724-mi30x-20261213
DIGEST=sha256:44fdf7c5890b946786ed00b5647d190a28131f58296e02ee983e103b5f2d7b89
C=gemmsel
T=/work/out/tune/tuned_all.csv
T2=/work/out/tune/tuned_ckasm.csv
cd "$RUN" || exit 2
mkdir -p logs out/tune out/codeobj env state
[ -f steps.tsv ] || printf 'step\trc\tseconds\tlog\n' > steps.tsv
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
rec() { printf '%s\t%s\t%s\tlogs/%s.log\n' "$1" "$2" "$3" "$1" >> steps.tsv; log "STEP $1 rc=$2 ${3}s"; }
hstep() {  # host step: hstep <name> <timeout s> <command...>
  local name=$1 to=$2; shift 2; local t0=$EPOCHREALTIME
  timeout -k 15 "$to" "$@" > "logs/$name.log" 2>&1; local rc=$?
  rec "$name" "$rc" "$(dt "$t0")"; return $rc
}
cstep() {  # container step on GPU 0: cstep <name> <timeout s> <shell command>; runs in $W (default /work/src)
  local name=$1 to=$2 cmd=$3; local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -e PYTHONPATH=/sgl-workspace/aiter -w "${W:-/work/src}" $C \
    timeout -k 15 "$to" bash -c "set -o pipefail; $cmd" > "logs/$name.log" 2>&1
  local rc=$?; rec "$name" "$rc" "$(dt "$t0")"; return $rc
}
rebuild_if_needed() {  # run once; if a tuned kernel is not compiled into aiter's run-time module, rebuild it from the table and run again
  echo "$1 > /tmp/try.log 2>&1; rc=\$?; cat /tmp/try.log; if grep -q 'not present in the compiled registry' /tmp/try.log; then echo '== REBUILD: AITER_REBUILD=1'; AITER_REBUILD=1 $1; else exit \$rc; fi"
}
finish() {
  log "PACK core=$1"
  sudo -n docker exec $C chown -R "$(id -u):$(id -g)" /work/out /work/env > /dev/null 2>&1
  sudo -n chown -R "$(id -u):$(id -g)" out env > /dev/null 2>&1
  find out env logs src steps.tsv progress.log -type f -print0 2>/dev/null | sort -z | xargs -0 sha256sum > SHA256SUMS.txt
  tar -czf results.tgz out env logs src steps.tsv progress.log SHA256SUMS.txt
  sha256sum results.tgz > results.tgz.sha256
  log "ALL_DONE core=$1"
  echo "$1" > state/ALL_DONE
  exit 0
}

log "START host=$(hostname) image=$IMG"
hstep wait_gpus 900 bash -c 'for i in $(seq 1 90); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); up=$(cut -d. -f1 /proc/uptime); echo "$(date -u +%T) gfx942=$n uptime=${up}s"; [ "$n" -ge 8 ] && [ "$up" -gt 240 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL
hstep host_env 180 bash -c 'hostname; uname -r; cat /opt/rocm/.info/version 2>/dev/null; df -h /mnt | tail -n 1; sudo -n docker info --format "{{.DockerRootDir}} {{.ServerVersion}}"; sudo -n dpkg --verify moby-runc moby-containerd; echo "dpkg_verify_rc=$?"'
hstep pull 2400 sudo -n docker pull "$IMG" || finish ENV_FAIL
sudo -n docker image inspect --format '{{json .RepoDigests}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
grep -q "$DIGEST" env/image_digest.txt || { log "DIGEST_MISMATCH $(cat env/image_digest.txt)"; finish ENV_FAIL; }
sudo -n docker rm -f $C > /dev/null 2>&1
hstep container 300 sudo -n docker run -d --name $C --device=/dev/kfd --device=/dev/dri --group-add video --ipc=host --shm-size 32g \
  --cap-add SYS_PTRACE --security-opt seccomp=unconfined -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
W=/work cstep cenv 600 "bash /work/src/cenv.sh" || finish ENV_FAIL

# 1 aiter's own tables (merged default): every M on 304 CUs
for m in 1 1024 4096 16384; do
  cstep ex_default_$m 900 "AITER_LOG_TUNED_CONFIG=1 python3 example_17408.py $m"
done
cstep sg_default_1 900 "AITER_LOG_TUNED_CONFIG=1 python3 sglang_layer.py 1 /work/out/sglang_default_1.json.gz"

# 2 the tuner (README steps 2-3), preshuffled B, every backend this GPU has, split-K on, one GPU
W=/sgl-workspace/aiter cstep tune 4200 "python3 csrc/ck_gemm_a8w8_blockscale/gemm_a8w8_blockscale_tune.py -i /work/src/untuned.csv -o $T -o2 /work/out/tune/profile_all.csv --preshuffle --libtype all -k --mp 1 --shape_grouped -v"
cstep derive 120 "python3 derive_ckasm.py /work/out/tune/profile_all.csv $T2 /work/out/tune/summary.json"

# 3 the table at run time (README step 4)
for m in 1 1024 4096 16384; do
  cstep ex_table_$m 2400 "export AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=$T AITER_LOG_TUNED_CONFIG=1; $(rebuild_if_needed "python3 example_17408.py $m")"
done

# 4 default CK vs the table: 30 calls per HIP graph, 7 alternating rounds
cstep ab_all 2400 "export AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=$T; $(rebuild_if_needed "python3 ab_graph.py all 1 1024 4096 16384")"

# 5 SGLang's linear layer on top, with the table
cstep sg_table_1 900 "export AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=$T AITER_LOG_TUNED_CONFIG=1; python3 sglang_layer.py 1 /work/out/sglang_table_1.json.gz"

# the tuner's own production-op benchmark, without and with the table
W=/sgl-workspace/aiter cstep runcfg_default 900 "python3 csrc/ck_gemm_a8w8_blockscale/gemm_a8w8_blockscale_tune.py -i /work/src/untuned.csv --preshuffle --run_config"
W=/sgl-workspace/aiter cstep runcfg_table 900 "python3 csrc/ck_gemm_a8w8_blockscale/gemm_a8w8_blockscale_tune.py --preshuffle --run_config $T"

# 6 code objects: ASM .co files, the run-time module built from the table, its generated sources
cstep collect 600 "cp -v /sgl-workspace/aiter/hsa/gfx942/fp8gemm_blockscale/*.co /work/out/codeobj/; \
  for f in /sgl-workspace/aiter/aiter/jit/module_gemm_a8w8_blockscale_bpreshuffle*.so /sgl-workspace/aiter/aiter/jit/module_*opus*.so; do [ -f \$f ] && cp -v \$f /work/out/codeobj/; done; \
  ls -la /sgl-workspace/aiter/aiter/jit/build/ 2>/dev/null; \
  d=/sgl-workspace/aiter/aiter/jit/build/module_gemm_a8w8_blockscale_bpreshuffle; \
  if [ -d \$d ]; then find \$d -maxdepth 5 \\( -name '*.cu' -o -name '*.h' -o -name '*.cuh' \\) | head -200; tar -czf /work/out/codeobj/bpreshuffle_build_srcs.tgz -C \$d --exclude='*.o' --exclude='*.so' .; fi; true"

# the CK/ASM-only table (what the training slide compared), when it differs from the overall winners; last, since it may rebuild the module
if ! cmp -s <(cut -d, -f1-5,10 out/tune/tuned_all.csv 2>/dev/null | sort) <(cut -d, -f1-5,10 out/tune/tuned_ckasm.csv 2>/dev/null | sort); then
  cstep ab_ckasm 2400 "export AITER_CONFIG_GEMM_A8W8_BLOCKSCALE_BPRESHUFFLE=$T2; $(rebuild_if_needed "python3 ab_graph.py ckasm 1 1024 4096 16384")"
else
  log "ab_ckasm skipped: the CK/ASM table equals the overall table"
fi

core=PASS
for s in cenv ex_default_1 tune derive ex_table_1 ab_all; do
  awk -F'\t' -v s="$s" '$1 == s {rc = $2} END {exit !(rc == "0")}' steps.tsv || core=FAIL
done
finish "$core"
