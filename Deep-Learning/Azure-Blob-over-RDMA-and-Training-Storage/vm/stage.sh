#!/usr/bin/env bash
# stage.sh <storage account> [command...]: install the uploaded scripts under /opt/brdma, write the BlobFuse2
# configs and launch one command detached (run as root).
set -e
ACC=${1:?usage: stage.sh <storage account> [command...]}; shift
mkdir -p /opt/brdma/logs /opt/brdma/results /opt/brdma/env
cp -r /tmp/brdma_src/* /opt/brdma/
chmod +x /opt/brdma/*.sh
for c in data ckpt; do
  sed -e "s/__ACC__/$ACC/g" -e "s/__CONTAINER__/$c/" /opt/brdma/bf2.yaml.tpl > /opt/brdma/bf2_$c.yaml
done
sed -e "s/__ACC__/$ACC/g" -e "s/__CONTAINER__/data/" /opt/brdma/bf2_fc.yaml.tpl > /opt/brdma/bf2_data_fc.yaml
grep -H container /opt/brdma/bf2_*.yaml
if [ -n "${1:-}" ]; then
  setsid nohup "$@" > "/opt/brdma/logs/$(basename "$1").nohup" 2>&1 < /dev/null &
  echo "LAUNCHED $* pid=$!"
fi
