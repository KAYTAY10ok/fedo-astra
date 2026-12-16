#!/bin/bash
# Ends a bench started with "setsid session.sh <work-dir>".
id=$(cat "${1:?work directory}/session-id" 2>/dev/null) || exit 0
pkill -TERM -s "$id"; sleep 0.6; pkill -KILL -s "$id"
exit 0
