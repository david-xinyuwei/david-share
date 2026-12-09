#!/usr/bin/env bash
# kernel_symbols.sh: where the two kernels of this run start in the unbundled code object, and how many kernels it holds.
# Writes analysis/kernel_symbols.txt. Run from the run folder: bash source/kernel_symbols.sh
set -eu
elf=vm/results/out/codeobj32/TensileLibrary_BB_BB_HA_Bias_SAV_UA_Type_BB_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx942.co.gfx942.co
out=analysis/kernel_symbols.txt
NM=$(command -v llvm-nm-18 || command -v llvm-nm)
k32=$(sed -n 2p vm/results/logs/codeobj32.log | tr -d ' ')
kreal=$(sed -n 2p vm/results/logs/codeobj_real.log | tr -d ' ')
syms=$(mktemp)
"$NM" -n --defined-only "$elf" > "$syms"
{
  echo "\$ llvm-nm-18 -n --defined-only $(basename "$elf")"
  for k in "$k32" "$kreal"; do
    awk -v n="$k" '$3 == n || $3 == n ".kd" {print}' "$syms"
    start=$(awk -v n="$k" '$3 == n {print $1; exit}' "$syms")
    awk -v s="$start" 'f && $3 ~ /^Cijk_/ && $3 !~ /\.kd$/ {print "next kernel: " $1 " " $3; exit} $1 == s {f = 1}' "$syms"
  done
  echo "kernel descriptors (.kd symbols): $(grep -c '\.kd$' "$syms")"
} > "$out"
rm -f "$syms"
cut -c1-160 "$out"
