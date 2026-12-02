#!/usr/bin/env bash
# Runs tools/pc.py with the Python environment and the state folder that pc/install.sh made.
#   ./tools/pc.sh ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
#   ./tools/pc.sh ask --new "..."      # a new conversation
#   ./tools/pc.sh status
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
state="${COPILOT_HARNESS_PC_STATE:-$HOME/.copilot-harness-pc}"
if [ ! -x "$state/venv/bin/python" ]; then
  echo "$state/venv not found: run ./pc/install.sh first." >&2
  exit 2
fi
exec "$state/venv/bin/python" "$here/pc.py" --state "$state" "$@"
