#!/usr/bin/env bash
# Checks the PC way from the caller's side (tools/pc.py verify) and writes <state>/verify-<time>.json:
#   the model server lists the model and answers a request with a bash tool call;
#   the runtime reports its command sandbox, and seven commands sent straight to its shell, with the sandbox on and off,
#   show what a sandboxed command can still reach;
#   one turn of the LangGraph agent with the default question, the harness in the same process and its commands in the
#   runtime's sandbox, every model call to the server on this PC.
# --full   adds the two layers that stop a request to another host (harness/policy.py, then the sandbox), and turn 2 of
#          the conversation in a new process.
# --audit  has the kernel log every new outbound connection of this user while the checks run (sudo, iptables), then
#          adds a check of the destinations. Connections during the sandbox-off comparison of contain are listed apart.
# Required checks decide the exit code (0 when all pass); observed checks report what the model did with the values.
#
#   ./pc/verify.sh
#   ./pc/verify.sh --full --audit
set -uo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state="${COPILOT_HARNESS_PC_STATE:-$HOME/.copilot-harness-pc}"
full=(); audit=0
while [ $# -gt 0 ]; do
  case "$1" in
    --full) full=(--full); shift ;;
    --audit) audit=1; shift ;;
    --state) state="$2"; shift 2 ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "unknown option $1 (./pc/verify.sh --help)" >&2; exit 2 ;;
  esac
done
py="$state/venv/bin/python"
[ -x "$py" ] || { echo "$state/venv not found: run ./pc/install.sh first." >&2; exit 2; }
out="$state/verify-$(date -u +%Y%m%d-%H%M%S).json"

if [ $audit = 1 ]; then
  rule=(-m owner --uid-owner "$(id -u)" -m conntrack --ctstate NEW -j LOG --log-prefix "PCV-OUT ")
  remove_rules() { sudo iptables -D OUTPUT "${rule[@]}" 2>/dev/null; sudo ip6tables -D OUTPUT "${rule[@]}" 2>/dev/null; return 0; }
  sudo iptables -I OUTPUT 1 "${rule[@]}" && sudo ip6tables -I OUTPUT 1 "${rule[@]}" \
    || { remove_rules; echo "--audit needs sudo and iptables; run without --audit to skip the kernel's log." >&2; exit 2; }
  trap remove_rules EXIT
  since=$(date +%s)
fi

"$py" "$root/tools/pc.py" --state "$state" verify "${full[@]}" --out "$out"
code=$?

if [ $audit = 1 ]; then
  remove_rules
  trap - EXIT
  echo "logging rules left: $(sudo iptables -S OUTPUT | grep -c PCV-OUT) IPv4, $(sudo ip6tables -S OUTPUT | grep -c PCV-OUT) IPv6"
  log="${out%.json}-outbound.log"
  sudo journalctl -k --since "@$since" -o short-unix --no-pager | grep "PCV-OUT " > "$log" || true
  if [ -f "$out" ]; then
    "$py" "$root/tools/pc.py" --state "$state" audit "$log" --out "$out" || code=1
  else
    code=1
  fi
fi
echo "result: $out"
exit $code
