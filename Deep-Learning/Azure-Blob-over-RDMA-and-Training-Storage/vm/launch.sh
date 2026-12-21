#!/usr/bin/env bash
# launch.sh <logname> <command...> : run detached as root, log to /opt/brdma/logs/<logname>.nohup
L=$1; shift
setsid nohup "$@" > "/opt/brdma/logs/$L.nohup" 2>&1 < /dev/null &
echo "LAUNCHED $L pid=$!"
