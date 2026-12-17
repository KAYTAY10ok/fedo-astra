#!/usr/bin/bash
# Started by noctis-sandbox inside the private network namespace that pasta creates:
#   nat.sh DNS COMMAND...
# Lets the virtual machine reach public IPv4 addresses, and nothing else: not this computer, not
# the local network. COMMAND runs without any right over this namespace, so it cannot undo it.
set -euo pipefail

dns=$1
shift

# Networks that are directly connected count as local even when their addresses are public.
mapfile -t local_networks < <(ip -4 -o route show scope link | awk '$1 ~ /^[0-9.]+(\/[0-9]+)?$/ {print $1}')
local_networks+=(0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 172.16.0.0/12
    192.0.0.0/24 192.0.2.0/24 192.168.0.0/16 198.18.0.0/15 198.51.100.0/24 203.0.113.0/24 224.0.0.0/3)

nft -f - <<RULES
table inet noctis {
    set local_networks {
        type ipv4_addr
        flags interval
        auto-merge
        elements = { $(IFS=,; echo "${local_networks[*]}") }
    }
    chain output {
        type filter hook output priority 0; policy drop;
        oif lo accept
        ip daddr $dns meta l4proto { tcp, udp } th dport 53 accept
        ip daddr @local_networks reject
        meta nfproto ipv4 accept
    }
    chain input {
        type filter hook input priority 0; policy drop;
        iif lo accept
        ct state established,related accept
    }
}
RULES

exec "$@"
