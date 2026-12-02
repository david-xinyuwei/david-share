#!/usr/bin/env bash
# Removes what pc/install.sh set up: the service copilot-harness-llama, the AppArmor profile /etc/apparmor.d/bwrap when
# install.sh added it, and the state folder (model file, llama.cpp, Python environment, conversations, results).
# Kept: the packages bubblewrap, python3-venv, curl and libgomp1, which other programs may use, and the Copilot runtime in the SDK's
# cache folder (~/.cache/copilot-sdk). Writes nothing into the state folder it removes; prints what it did.
#
#   ./pc/uninstall.sh --preview     list what would be removed, remove nothing
#   ./pc/uninstall.sh               asks before it removes the state folder (--yes skips the question)
set -uo pipefail
state="${COPILOT_HARNESS_PC_STATE:-$HOME/.copilot-harness-pc}"
preview=0; yes=0
while [ $# -gt 0 ]; do
  case "$1" in
    --preview) preview=1; shift ;;
    --yes) yes=1; shift ;;
    --state) state="$2"; shift 2 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown option $1 (./pc/uninstall.sh --help)" >&2; exit 2 ;;
  esac
done
unit=/etc/systemd/system/copilot-harness-llama.service
profile_ours=0
grep -q '"apparmorProfileAdded"' "$state/system.json" 2>/dev/null && profile_ours=1

echo "service:  $unit $([ -f "$unit" ] && echo "($(systemctl is-active copilot-harness-llama 2>/dev/null))" || echo '(not present)')"
echo "AppArmor: /etc/apparmor.d/bwrap $([ $profile_ours = 1 ] && echo '(added by install.sh)' || echo '(not added by install.sh, kept)')"
echo "state:    $state $([ -d "$state" ] && echo "($(du -sh "$state" 2>/dev/null | cut -f1))" || echo '(not present)')"
[ $preview = 1 ] && { echo "preview only: nothing removed"; exit 0; }

if [ -d "$state" ] && [ $yes = 0 ]; then
  read -r -p "Remove $state and everything in it? Type yes: " answer
  [ "$answer" = yes ] || { echo "not confirmed; nothing removed"; exit 1; }
fi
if [ -f "$unit" ]; then
  sudo systemctl disable --now copilot-harness-llama >/dev/null 2>&1
  sudo rm -f "$unit"
  sudo systemctl daemon-reload
fi
if [ $profile_ours = 1 ] && [ -f /etc/apparmor.d/bwrap ]; then
  sudo apparmor_parser -R /etc/apparmor.d/bwrap 2>/dev/null
  sudo rm -f /etc/apparmor.d/bwrap
fi
rm -rf "$state"

left=()
[ -f "$unit" ] && left+=("$unit")
systemctl is-active --quiet copilot-harness-llama && left+=("running service copilot-harness-llama")
[ $profile_ours = 1 ] && [ -f /etc/apparmor.d/bwrap ] && left+=("/etc/apparmor.d/bwrap")
[ -e "$state" ] && left+=("$state")
if [ ${#left[@]} -gt 0 ]; then
  echo "still present: ${left[*]}" >&2
  exit 1
fi
echo "removed: the service, $([ $profile_ours = 1 ] && echo 'the AppArmor profile, ')the state folder; kept: bubblewrap, python3-venv, curl, libgomp1, ~/.cache/copilot-sdk"
