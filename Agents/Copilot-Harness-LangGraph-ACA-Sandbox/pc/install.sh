#!/usr/bin/env bash
# Sets up the PC way on this machine, then checks the model server and the command sandbox:
#   1/7 this machine: Ubuntu or Debian on x86_64, memory, disk, Python, sudo
#   2/7 packages: bubblewrap (the runtime's command sandbox on Linux), python3-venv, curl, libgomp1 (loaded by llama-server)
#   3/7 the command sandbox: bubblewrap must start a command without network. Where the system restricts unprivileged
#       user namespaces (Ubuntu 23.10 and later), the AppArmor profile /etc/apparmor.d/bwrap is added for bwrap only
#   4/7 llama.cpp, the release build named in pc/models.json, checked against its SHA-256
#   5/7 the model file from Hugging Face, checked against its SHA-256
#   6/7 llama-server as the systemd service copilot-harness-llama, listening on 127.0.0.1 only
#   7/7 the Python environment of the LangGraph agent and the harness, the Copilot runtime, and a first check
# Running it again keeps what is in place; another --model switches the service to that model.
# Receipt: <state>/install-<time>.json.
#
#   ./pc/install.sh                        Qwen3-8B, port 8080, state folder ~/.copilot-harness-pc
#   ./pc/install.sh --model <key>          a model you added to pc/models.json
# Options: --model, --port, --state, --threads (default: all cores), --context (tokens per server slot, default 32768),
#          --python (default python3)
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
model=qwen3-8b; port=8080; state="$HOME/.copilot-harness-pc"; threads="$(nproc)"; context=32768; python=python3
while [ $# -gt 0 ]; do
  case "$1" in
    --model) model="$2"; shift 2 ;;
    --port) port="$2"; shift 2 ;;
    --state) state="$2"; shift 2 ;;
    --threads) threads="$2"; shift 2 ;;
    --context) context="$2"; shift 2 ;;
    --python) python="$2"; shift 2 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown option $1 (./pc/install.sh --help)" >&2; exit 2 ;;
  esac
done

# one value of pc/models.json: catalog <key> for the model, catalog llama.<key> for llama.cpp
catalog() {
  python3 - "$root/pc/models.json" "$model" "$1" <<'EOF'
import json, sys
doc, model, key = json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2], sys.argv[3]
if key.startswith("llama."):
    print(doc["llama.cpp"][key[6:]])
else:
    entry = doc["models"].get(model)
    if entry is None:
        sys.exit(f"unknown model {model}; pc/models.json has {', '.join(doc['models'])}")
    value = entry[key]
    print(" ".join(value) if isinstance(value, list) else value)
EOF
}

mkdir -p "$state"
state="$(cd "$state" && pwd)"
stamp="$(date -u +%Y%m%d-%H%M%S)"
started="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
steps="$state/.install-steps-$stamp.tsv"
: > "$steps"
status=FAIL
current="" t0=0

write_receipt() {
  python3 - "$steps" "$state/install-$stamp.json" "$status" "$started" "$model" "$port" "$state" <<'EOF'
import json, platform, sys
from datetime import datetime, timezone
steps_file, out, status, started, model, port, state = sys.argv[1:8]
steps = []
for line in open(steps_file, encoding="utf-8"):
    name, result, seconds, detail = line.rstrip("\n").split("\t", 3)
    steps.append({"name": name, "status": result, "seconds": float(seconds), "detail": detail})
doc = {"script": "pc/install.sh", "status": status, "startedAt": started,
       "finishedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": model, "port": int(port), "state": state,
       "machine": {"os": platform.freedesktop_os_release().get("PRETTY_NAME", "") if hasattr(platform, "freedesktop_os_release") else "",
                   "kernel": platform.release(), "arch": platform.machine()},
       "steps": steps}
json.dump(doc, open(out, "w", encoding="utf-8"), indent=2)
print(f"receipt: {out} ({status}, {len(steps)} steps)")
EOF
  rm -f "$steps"
}
trap write_receipt EXIT

begin() { current="$1"; t0=$(date +%s%N); echo "[$1] $2"; }
record() {
  local ms=$(( ($(date +%s%N) - t0) / 1000000 ))
  printf '%s\t%s\t%d.%03d\t%s\n' "$current" "$1" $((ms / 1000)) $((ms % 1000)) "$2" >> "$steps"
}
ok() { record PASS "$1"; echo "   $1"; }
fail() { record FAIL "$1"; echo "FAIL $current: $1" >&2; exit 1; }

# ------------------------------------------------------------------------------------------------ 1/7
begin "1/7" "this machine"
model_name="$(catalog name)" || fail "unknown model $model; pc/models.json lists the models"
. /etc/os-release 2>/dev/null || true
[ "$(uname -m)" = x86_64 ] || fail "pc/models.json names the x86_64 build of llama.cpp; this machine is $(uname -m)"
case "${ID:-}" in ubuntu|debian) ;; *) fail "an apt-based Linux is needed (tested on Ubuntu 24.04); this is ${PRETTY_NAME:-unknown}" ;; esac
model_bytes="$(catalog bytes)"
kv_bytes=$(( 2 * context * $(catalog kvBytesPerToken) ))
cache_mib=2048
# llama-server keeps the model file mapped and a repacked copy of most weights, the KV cache of the two slots and a prompt
# cache (--cache-ram, set to $cache_mib MiB below); 1 GiB more for its compute buffers, Python and the Copilot runtime.
need_bytes=$(( 2 * model_bytes + kv_bytes + (cache_mib + 1024) * 1024 * 1024 ))
mem_bytes=$(awk '/MemTotal/ {printf "%d", $2 * 1024}' /proc/meminfo)
gib() { awk -v b="$1" 'BEGIN {printf "%.1f", b / 1073741824}'; }
mem_gib="$(gib "$mem_bytes")"
[ "$mem_bytes" -ge "$need_bytes" ] || fail "$model_name with 2 slots of $context tokens needs about $(gib "$need_bytes") GiB of memory (model twice $(gib "$model_bytes"), KV cache $(gib "$kv_bytes"), prompt cache 2, about 1 for the rest); this machine has $mem_gib GiB. A smaller --context needs less"
free_bytes=$(df -B1 --output=avail "$state" | tail -n 1)
have_model=0; [ -f "$state/models/$(catalog file)" ] && have_model=1
[ $have_model = 1 ] || [ "$free_bytes" -gt $(( model_bytes + 2 * 1024 * 1024 * 1024 )) ] \
  || fail "the model needs $(( model_bytes / 1000000000 )) GB and the rest about 2 GB in $state; $(( free_bytes / 1000000000 )) GB are free"
"$python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null \
  || fail "Python 3.11 or later is needed for microsoft-copilot-sdk; $("$python" --version 2>&1) found (--python <path>)"
# sudo true, not sudo -v: sudo -v asks for a password whenever one sudoers entry of the user lacks NOPASSWD, as on Azure VMs
sudo true || fail "sudo is needed for the packages, the AppArmor profile and the service"
ok "${PRETTY_NAME:-Linux} $(uname -m), $mem_gib GiB memory, $(( free_bytes / 1000000000 )) GB free in $state, $("$python" --version 2>&1), $(nproc) cores"

# ------------------------------------------------------------------------------------------------ 2/7
begin "2/7" "packages"
missing=()
for p in bubblewrap python3-venv curl ca-certificates libgomp1; do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
if [ ${#missing[@]} -gt 0 ]; then
  sudo DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 update -qq >/dev/null \
    && sudo DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 install -y -qq "${missing[@]}" >/dev/null \
    || fail "apt-get install ${missing[*]} failed"
  ok "installed ${missing[*]}; $(bwrap --version)"
else
  ok "already installed: bubblewrap, python3-venv, curl, libgomp1; $(bwrap --version)"
fi

# ------------------------------------------------------------------------------------------------ 3/7
begin "3/7" "the runtime's command sandbox (bubblewrap)"
sandbox_probe() { bwrap --ro-bind / / --dev /dev --proc /proc --unshare-net true 2>&1; }
if out="$(sandbox_probe)"; then
  ok "bubblewrap starts a command without network"
else
  restrict="$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)"
  [ "$restrict" = 1 ] || fail "bubblewrap cannot start a command without network: ${out##*$'\n'}"
  added=0
  if [ ! -f /etc/apparmor.d/bwrap ]; then
    sudo tee /etc/apparmor.d/bwrap >/dev/null <<'EOF'
# Added by pc/install.sh of Copilot-Harness-LangGraph-ACA-Sandbox: lets bwrap create the user namespace of its sandbox
# where kernel.apparmor_restrict_unprivileged_userns=1. pc/uninstall.sh removes it.
abi <abi/4.0>,
include <tunables/global>

profile bwrap /usr/bin/bwrap flags=(unconfined) {
  userns,

  include if exists <local/bwrap>
}
EOF
    added=1
  fi
  sudo apparmor_parser -r /etc/apparmor.d/bwrap || fail "apparmor_parser could not load /etc/apparmor.d/bwrap"
  out="$(sandbox_probe)" || fail "bubblewrap still cannot start a command without network: ${out##*$'\n'}"
  [ $added = 1 ] && echo '{"apparmorProfileAdded": "/etc/apparmor.d/bwrap"}' > "$state/system.json"
  ok "kernel.apparmor_restrict_unprivileged_userns=1: $([ $added = 1 ] && echo added || echo loaded) the AppArmor profile /etc/apparmor.d/bwrap; bubblewrap now starts a command without network"
fi

# ------------------------------------------------------------------------------------------------ 4/7
begin "4/7" "llama.cpp"
llama_dir="$state/llama/$(catalog llama.folder)"
if [ -x "$llama_dir/llama-server" ]; then
  what="already in $llama_dir"
else
  tmp="$(mktemp -d)"
  curl -fsSL --retry 3 -o "$tmp/llama.tar.gz" "$(catalog llama.url)" || fail "download of $(catalog llama.url) failed"
  echo "$(catalog llama.sha256)  $tmp/llama.tar.gz" | sha256sum -c --quiet - || fail "the llama.cpp archive does not match its SHA-256"
  mkdir -p "$state/llama"
  tar -xzf "$tmp/llama.tar.gz" -C "$state/llama"
  rm -rf "$tmp"
  [ -x "$llama_dir/llama-server" ] || fail "llama-server not found in $llama_dir"
  what="in $llama_dir, SHA-256 of the archive matches"
fi
# a missing shared library shows here, not later in the service
out="$("$llama_dir/llama-server" --version 2>&1)" || fail "llama-server does not start: ${out##*$'\n'}"
ok "llama.cpp $(catalog llama.build) $what; llama-server starts"

# ------------------------------------------------------------------------------------------------ 5/7
begin "5/7" "model file"
model_file="$state/models/$(catalog file)"
model_sha="$(catalog sha256)"
if [ -f "$model_file" ] && [ "$(cat "$model_file.sha256" 2>/dev/null)" = "$model_sha $(stat -c %s "$model_file")" ]; then
  ok "$model_name already in $model_file, checked earlier"
else
  mkdir -p "$state/models"
  echo "   downloading $(( model_bytes / 1000000 )) MB from Hugging Face"
  progress=-sS; [ -t 1 ] && progress=--progress-bar
  curl -fL $progress --retry 5 --retry-delay 5 -C - -o "$model_file.part" "$(catalog url)" || fail "download of $(catalog url) failed; run the script again to continue it"
  echo "$model_sha  $model_file.part" | sha256sum -c --quiet - || fail "$model_file.part does not match its SHA-256; delete it and run the script again"
  mv "$model_file.part" "$model_file"
  echo "$model_sha $(stat -c %s "$model_file")" > "$model_file.sha256"
  ok "$model_name in $model_file, $(stat -c %s "$model_file") bytes, SHA-256 matches"
fi

# ------------------------------------------------------------------------------------------------ 6/7
begin "6/7" "llama-server service"
unit=/etc/systemd/system/copilot-harness-llama.service
args="-m $model_file --alias $model -c $(( 2 * context )) -np 2 -t $threads -n 4096 --cache-ram $cache_mib --host 127.0.0.1 --port $port --metrics $(catalog server)"
content="[Unit]
Description=llama-server for the Copilot harness on this PC (pc/install.sh)
After=network.target

[Service]
User=$(id -un)
ExecStart=$llama_dir/llama-server $args
Restart=on-failure

[Install]
WantedBy=multi-user.target"
if [ "$(cat "$unit" 2>/dev/null)" != "$content" ]; then
  if ss -Hltn "sport = :$port" | grep -q . && ! systemctl is-active --quiet copilot-harness-llama; then
    fail "port $port is in use by another program: ./pc/install.sh --port <free port>"
  fi
  printf '%s\n' "$content" | sudo tee "$unit" >/dev/null
  sudo systemctl daemon-reload
  sudo systemctl enable copilot-harness-llama >/dev/null 2>&1
  sudo systemctl restart copilot-harness-llama
  what="started"
else
  sudo systemctl start copilot-harness-llama
  what="kept"
fi
for _ in $(seq 1 150); do
  curl -sf "http://127.0.0.1:$port/health" >/dev/null 2>&1 && break
  systemctl is-failed --quiet copilot-harness-llama && break
  sleep 2
done
curl -sf "http://127.0.0.1:$port/v1/models" | grep -q "\"$model\"" \
  || fail "llama-server does not answer with $model on 127.0.0.1:$port: $(sudo journalctl -u copilot-harness-llama _COMM=llama-server -n 1 -o cat --no-pager 2>/dev/null) (sudo journalctl -u copilot-harness-llama -n 50)"
rss_mib=$(( $(ps -o rss= -p "$(systemctl show -p MainPID --value copilot-harness-llama)" 2>/dev/null || echo 0) / 1024 ))
ok "$what copilot-harness-llama: $model_name on 127.0.0.1:$port, 2 slots of $context tokens, $threads threads, $rss_mib MiB in memory"

# ------------------------------------------------------------------------------------------------ 7/7
begin "7/7" "Python environment, Copilot runtime, first check"
venv="$state/venv"
[ -x "$venv/bin/python" ] || "$python" -m venv "$venv" || fail "$python -m venv $venv failed"
"$venv/bin/python" -m pip install -q --disable-pip-version-check -r "$root/tools/requirements-pc.txt" \
  || fail "pip install -r tools/requirements-pc.txt failed; when pip reports 'No matching distribution', set PIP_INDEX_URL=https://pypi.org/simple"
"$venv/bin/python" "$root/harness/harness.py" download-runtime --in-process >/dev/null \
  || fail "the Copilot runtime could not be downloaded: github.com must be reachable from this machine once"
python3 - "$state/config.json" "$model" "$port" "$context" "$model_file" "$model_sha" "$(catalog llama.build)" "$args" <<'EOF'
import json, sys
from datetime import datetime, timezone
out, model, port, context, model_file, sha, build, args = sys.argv[1:9]
json.dump({"baseUrl": f"http://127.0.0.1:{port}/v1/", "model": model, "port": int(port), "contextPerSlot": int(context),
           "maxOutput": 4096, "modelFile": model_file, "modelSha256": sha, "llamaBuild": build, "serverArgs": args,
           "installedUtc": datetime.now(timezone.utc).isoformat(timespec="seconds")}, open(out, "w", encoding="utf-8"), indent=2)
EOF
"$venv/bin/python" "$root/tools/pc.py" --state "$state" probe || fail "the model server did not answer a request with a tool call (above)"
"$venv/bin/python" "$root/tools/pc.py" --state "$state" host || fail "the Copilot runtime reports no command sandbox on this machine (above)"
ok "$("$venv/bin/python" -c 'import importlib.metadata as m; print("microsoft-copilot-sdk", m.version("microsoft-copilot-sdk"), "langgraph", m.version("langgraph"))'); config in $state/config.json"
status=PASS
echo "next: ./pc/verify.sh, then ./tools/pc.sh ask \"...\""
