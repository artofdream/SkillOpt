#!/bin/sh
# Start the num_ctx shim, then hand over to SkillOpt's own CLI.
# Usage: entry.sh train [train.py args...]   |   entry.sh eval [eval_only.py args...]
#        entry.sh <any other command>       (run as-is, e.g. a shell)
set -e
python /opt/skillopt-ollama/proxy.py &
sleep 1
case "$1" in
  train) shift; exec python scripts/train.py "$@" ;;
  eval)  shift; exec python scripts/eval_only.py "$@" ;;
  "")    exec python scripts/train.py --help ;;
  *)     exec "$@" ;;
esac
