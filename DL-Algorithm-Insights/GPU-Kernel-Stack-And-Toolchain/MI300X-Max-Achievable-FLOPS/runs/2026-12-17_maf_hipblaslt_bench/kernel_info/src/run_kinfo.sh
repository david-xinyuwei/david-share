#!/usr/bin/env bash
# Extra step after run_vm.sh: the three Appendix B commands of maf_bench.sh again, each with --print_kernel_info added,
# to read which solution and kernel hipBLASLt's heuristic picked (the kernel name carries the macro tile, MT<M>x<N>x<K>).
#   setsid nohup bash /mnt/maf/src/run_kinfo.sh > /mnt/maf/nohup_k.log 2>&1 < /dev/null &
set -u
RUN=/mnt/maf
C=maf
cd "$RUN" || exit 2
mkdir -p logs_k state
log() { echo "$(date -u +%FT%TZ) K $*" >> progress.log; }
B=/work/bin/hipblaslt-bench
COMMON="--alpha 1 --beta 0 --transA N --transB N"
TAIL="--function matmul --rotating 512 --use_gpu_timer --print_kernel_info"
declare -A CMD
CMD[bf16]="$B -m 4096 -n 4864 -k 32896 $COMMON --initialization trig_float --iters 431 --cold_iters 87 --a_type bf16_r --b_type bf16_r --c_type bf16_r --d_type bf16_r --compute_type f32_r $TAIL"
CMD[fp16]="$B -m 4096 -n 4864 -k 32896 $COMMON --initialization trig_float --iters 466 --cold_iters 94 --a_type f16_r --b_type f16_r --c_type f16_r --d_type f16_r --compute_type f32_r $TAIL"
CMD[fp8]="$B -m 4096 -n 3648 -k 32896 $COMMON --initialization trig_float --iters 1324 --cold_iters 265 --a_type f8_fnuz_r --b_type f8_fnuz_r --c_type f8_fnuz_r --d_type f8_fnuz_r --compute_type f32_r $TAIL"
log START
for p in bf16 fp16 fp8; do
  t0=$EPOCHREALTIME
  echo "\$ HIPBLASLT_BENCH_FREQ=1 ${CMD[$p]}" > "logs_k/kinfo_$p.log"
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e HIPBLASLT_BENCH_FREQ=1 -e LD_LIBRARY_PATH=/work/bin/lib:/opt/rocm/llvm/lib -w /work $C \
    timeout -k 15 600 ${CMD[$p]} >> "logs_k/kinfo_$p.log" 2>&1
  rc=$?
  log "STEP kinfo_$p rc=$rc $(awk -v a="$t0" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}')s"
done
sudo -n chown -R "$(id -u):$(id -g)" logs_k > /dev/null 2>&1
sha256sum logs_k/* src/run_kinfo.sh > SHA256SUMS_k.txt
tar -czf results_k.tgz logs_k src/run_kinfo.sh SHA256SUMS_k.txt
sha256sum results_k.tgz > results_k.tgz.sha256
log ALL_DONE_K
echo DONE > state/K_DONE
