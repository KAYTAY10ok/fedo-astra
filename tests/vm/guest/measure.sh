#!/usr/bin/bash
# Runs as root inside an installed test VM with the desktop open: idle memory and CPU of every graphics profile,
# then with Firefox. One line per sample; memory is MiB "used" = total - available, PSS for the process list.
# Usage (in the guest): bash /mnt/measure.sh USER [SECONDS]
export LC_ALL=C.UTF-8
user=$1 span=${2:-30}
# The environment is read once, from any program of the desktop: the shell itself is restarted below.
environment=()
for p in $(pgrep -u "$user"); do
  grep -qz '^HYPRLAND_INSTANCE_SIGNATURE=' "/proc/$p/environ" 2>/dev/null || continue
  mapfile -d '' -t environment < <(grep -zE '^(HOME|USER|PATH|LANG|XDG_[A-Z_]+|WAYLAND_DISPLAY|DISPLAY|DBUS_SESSION_BUS_ADDRESS|HYPRLAND_INSTANCE_SIGNATURE)=' "/proc/$p/environ")
  break
done
((${#environment[@]})) || { echo "aucune session Hyprland"; exit 1; }
session() { runuser -u "$user" -- env -i "${environment[@]}" "$@"; }
ticks() { awk '/^cpu /{print $2+$3+$4+$7+$8+$9, $2+$3+$4+$5+$6+$7+$8+$9}' /proc/stat; }
used() { awk '/^MemTotal/{t=$2}/^MemAvailable/{a=$2}/^SwapTotal/{s=$2}/^SwapFree/{f=$2}END{printf "%d %d %d", (t-a)/1024, a/1024, (s-f)/1024}' /proc/meminfo; }
settle() { # wait until the machine is calm: under 5 % for 3 checks of 5 s, at most 1 minute
  local calm=0 a b i
  for ((i = 0; i < 12 && calm < 3; i++)); do
    a=($(ticks)); sleep 5; b=($(ticks))
    ((100 * (b[0] - a[0]) < 5 * (b[1] - a[1]))) && calm=$((calm + 1)) || calm=0
  done
  ((calm >= 3)) && echo calme || echo actif
}
sample() {
  local state a b m; state=$(settle); a=($(ticks)); sleep "$span"; b=($(ticks)); m=($(used))
  awk -v n="$1" -v s="$state" -v u="$((b[0] - a[0]))" -v t="$((b[1] - a[1]))" -v c="$(nproc)" -v mu="${m[0]}" -v av="${m[1]}" -v sw="${m[2]}" \
    'BEGIN{printf "%-15s utilisee=%5d Mio disponible=%5d Mio swap=%4d Mio cpu=%5.1f %% de %d coeurs (%s)\n", n, mu, av, sw, 100*u/t, c, s}'
}
top_pss() {
  for p in /proc/[0-9]*; do
    v=$(awk '/^Pss:/{print $2}' "$p/smaps_rollup" 2>/dev/null); [[ -n "$v" ]] && echo "$((v / 1024)) $(cat "$p/comm")"
  done | awk '{s[$2]+=$1}END{for(k in s)print s[k],k}' | sort -rn | head -"${1:-14}"
}
free -m | sed -n 1,3p; nproc
session noctis welcome done > /dev/null; pkill -u "$user" -x qs; sleep 2
session setsid -f qs -p /usr/share/noctis/shell > /dev/null 2>&1
for ((i = 0; i < 20; i++)); do pgrep -u "$user" -x 'qs|quickshell' > /dev/null && break; sleep 1; done
((i < 20)) || { echo "le bureau ne s'est pas relance"; exit 1; }
for p in cinematic mono freeform dev minimal-dark minimal-light cinematic performance; do
  session noctis profile apply "$p" > /tmp/apply.txt 2>&1 || { echo "$p : echec"; tail -3 /tmp/apply.txt; continue; }
  sample "$p"
  [[ $p == cinematic || $p == performance ]] && { echo "  principaux processus (Mio)"; top_pss | sed 's/^/    /'; }
done
session setsid -f firefox --new-window about:license > /dev/null 2>&1; sleep 15
sample "perf+firefox"; top_pss 6 | sed 's/^/    /'
for i in 1 2 3 4 5 6 7 8 9; do session firefox --new-tab about:support > /dev/null 2>&1; sleep 1; done
sample "perf+10onglets"
journalctl -b -k --no-pager | grep -ciE 'out of memory|oom-kill' | sed 's/^/tueur de memoire : /'
