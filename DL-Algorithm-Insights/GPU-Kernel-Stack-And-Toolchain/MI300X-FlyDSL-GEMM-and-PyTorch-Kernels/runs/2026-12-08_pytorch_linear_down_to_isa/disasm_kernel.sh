#!/usr/bin/env bash
# disasm_kernel.sh <code object ELF> <kernel name> <out .s>: disassemble one kernel from its symbol to the next kernel
# symbol. The kernel's own branch labels are symbols too, so --disassemble-symbols stops at the first label.
set -eu
elf=$1; name=$2; out=$3
OBJ=$(command -v llvm-objdump-18 || command -v llvm-objdump)
NM=$(command -v llvm-nm-18 || command -v llvm-nm)
"$OBJ" --version | head -n 2
"$NM" -n --defined-only "$elf" > "$out.syms"
start=$(awk -v n="$name" '$3 == n {print $1; exit}' "$out.syms")
stop=$(awk -v s="$start" 'found && $3 ~ /^Cijk_/ && $3 !~ /\.kd$/ {print $1; exit} $1 == s {found = 1}' "$out.syms")
labels=$(awk -v s="$start" -v e="$stop" '$1 > s && $1 < e' "$out.syms" | wc -l)
echo "start=0x$start stop=0x$stop labels_between=$labels"
"$OBJ" -d --mcpu=gfx942 --start-address="0x$start" --stop-address="0x$stop" "$elf" > "$out"
rm -f "$out.syms"
wc -l "$out"
