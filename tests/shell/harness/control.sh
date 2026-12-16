#!/bin/bash
# Runs a command inside a session started by session.sh:  control.sh <work-dir> <command...>
# Built-ins: "shot <file> [geometry]", "pointer <command...>" (see pointer.py), "key <wtype args>", "ipc <target> <function> [args]", "errors".
work=$1; shift
. "$work/env.sh"
case ${1:-} in
  shot) if [ -n "${3:-}" ]; then exec grim -g "$3" "$2"; else exec grim "$2"; fi ;;
  key) shift; exec wtype "$@" ;;
  ipc) shift; exec qs -p "$work/shell" ipc call "$@" ;;
  pointer) shift; exec python3 "$(dirname "$0")/pointer.py" send "$work/run/pointer.sock" "$@" ;;
  errors) grep -E 'WARN|ERROR|CRITICAL|exited' "$work/log/qs.log" | sort | uniq -c | sort -rn; exit 0 ;;
  *) exec "$@" ;;
esac
