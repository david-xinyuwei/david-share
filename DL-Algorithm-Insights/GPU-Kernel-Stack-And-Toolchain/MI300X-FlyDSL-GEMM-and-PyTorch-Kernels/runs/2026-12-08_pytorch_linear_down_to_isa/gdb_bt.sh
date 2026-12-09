#!/usr/bin/env bash
# gdb_bt.sh <function> <program and args...>: stop at the first call of <function>, print the call stack and the
# shared libraries the process has mapped, then end the program.
sym=$1; shift
GDB=$(command -v gdb || echo /opt/rocm/bin/rocgdb)
echo "gdb: $GDB"
"$GDB" -q -batch -nx \
  -ex 'set pagination off' -ex 'set print demangle on' -ex 'set print asm-demangle on' \
  -ex 'set breakpoint pending on' -ex 'handle SIGPIPE nostop noprint pass' \
  -ex "break $sym" -ex 'run' -ex 'bt 60' -ex 'info sharedlibrary' -ex 'kill' \
  --args "$@"
