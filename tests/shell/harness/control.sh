#!/bin/bash
# Runs a command inside a session started by session.sh:  control.sh <work-dir> <command...>
# Built-ins: "shot <file> [geometry]", "ipc <target> <function> [args]", "errors".
work=$1; shift
. "$work/env.sh"
case ${1:-} in
  shot) if [ -n "${3:-}" ]; then exec grim -g "$3" "$2"; else exec grim "$2"; fi ;;
  ipc) shift; exec qs -p "$work/shell" ipc call "$@" ;;
  errors) grep -E 'WARN|ERROR|CRITICAL|exited' "$work/log/qs.log" | sort | uniq -c | sort -rn; exit 0 ;;
  *) exec "$@" ;;
esac
