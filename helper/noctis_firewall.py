"""nftables rulesets owned by Noctis, and the discovery of VPN endpoints.

Noctis only ever touches its own tables; firewalld keeps "inet firewalld" and is not flushed:

  inet noctis_egress      outbound policy of secure-network and lockdown
  inet noctis_killswitch  nothing leaves outside the VPN
  inet noctis_panic       emergency cut, loopback only, never persisted

A drop or reject is final in netfilter while an accept only ends the chain that issued it, so
independent tables combine as a logical AND and their relative priority does not matter.
"""

import configparser
import ipaddress
import json
import re
from dataclasses import dataclass
from pathlib import Path

import noctis_helper as core
from noctis_helper import HelperError

EGRESS = "noctis_egress"
KILLSWITCH = "noctis_killswitch"
PANIC = "noctis_panic"

TUNNEL_KINDS = '{ "wireguard", "tun" }'

# Without these IPv6 does not work at all; hop limit 255 proves that they never crossed a router.
NEIGHBOUR_DISCOVERY = (
    "ip6 hoplimit 255 icmpv6 type { nd-router-solicit, nd-neighbor-solicit, nd-neighbor-advert } accept",
    "icmpv6 type { mld-listener-report, mld-listener-done, mld2-listener-report } accept",
)
DHCP_CLIENT = (
    "udp sport 68 udp dport 67 accept",
    "udp sport 546 udp dport 547 accept",
)
# Address assignment for local virtual machines; virbr* bridges have no physical port.
DHCP_FOR_GUESTS = 'oifname "virbr*" udp sport 67 udp dport 68 accept'
# "established" alone would keep connections opened before the policy was applied, so only the
# answering side of a connection is accepted on that ground.
ANSWERS = "ct state { established, related } ct direction reply accept"


@dataclass(frozen=True, order=True)
class Endpoint:
    """A VPN server as configured: the host may still be a name."""

    host: str
    proto: str
    port: int


# ------------------------------------------------------------------------------ allow lists

_RULE = re.compile(r"(?P<proto>tcp|udp|icmp|any)\s+(?P<ports>\*|\d{1,5}(?:-\d{1,5})?)(?:\s+(?P<dest>\S+))?")


def parse_allow_rule(line):
    """Translate "<proto> <port|from-to|*> [address|network|*]" into an nftables statement."""
    match = _RULE.fullmatch(line.strip())
    if not match:
        raise HelperError("syntaxe attendue : « protocole port [adresse] », par exemple « tcp 22 192.168.1.10 »")
    proto, ports, dest = match["proto"], match["ports"], match["dest"] or "*"
    if ports != "*":
        numbers = [int(part) for part in ports.split("-")]
        if any(not 1 <= number <= 65535 for number in numbers) or numbers != sorted(numbers):
            raise HelperError("port hors limites ou intervalle inversé")
    if proto in ("any", "icmp") and ports != "*":
        raise HelperError(f"« {proto} » s'utilise avec le port « * »")
    if proto == "any" and dest == "*":
        raise HelperError("« any * » sans destination ouvrirait tout le trafic ; utilisez le profil quotidien")

    target = ""
    family = None
    if dest != "*":
        try:
            network = ipaddress.ip_network(dest, strict=False)
        except ValueError:
            raise HelperError("la destination doit être une adresse ou un réseau IP, pas un nom") from None
        if proto == "any" and network.prefixlen == 0:
            raise HelperError("une destination universelle avec « any » ouvrirait tout le trafic")
        family = network.version
        target = f"{'ip' if family == 4 else 'ip6'} daddr {network.with_prefixlen} "
    if proto == "any":
        return f"{target}accept"
    if proto == "icmp":
        echo = {4: ["icmp type echo-request"], 6: ["icmpv6 type echo-request"]}
        kinds = echo[family] if family else echo[4] + echo[6]
        return "\n".join(f"{target}{kind} accept" for kind in kinds)
    if ports == "*":
        return f"{target}meta l4proto {proto} accept"
    return f"{target}{proto} dport {ports} accept"


def load_allow_list(directory):
    """Read every *.conf of a directory. One bad line refuses the whole list: a typo must not
    silently give a policy different from the one that was written."""
    rules = []
    directory = Path(directory)
    if not directory.is_dir():
        return rules
    for source in sorted(directory.glob("*.conf")):
        core.require_trusted(source)
        for number, line in enumerate(core.read_text(source).splitlines(), 1):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            try:
                rules += parse_allow_rule(line).splitlines()
            except HelperError as error:
                raise HelperError(f"{source}, ligne {number} : {error}.") from None
    return list(dict.fromkeys(rules))


# -------------------------------------------------------------------------------- rulesets


def _table(name, body):
    """Declare, delete, recreate: in one nft transaction this replaces the table atomically."""
    lines = "\n".join(f"  {line}" if line else "" for line in body.strip("\n").splitlines())
    return f"table inet {name}\ndelete table inet {name}\ntable inet {name} {{\n{lines}\n}}\n"


def _chain(name, hook, statements, priority="filter - 5"):
    body = "\n".join(f"  {statement}" for statement in statements)
    return f"chain {name} {{\n  type filter hook {hook} priority {priority}; policy drop;\n{body}\n}}\n"


def render_egress(mode, rules=(), vpn_endpoints=(), allow_vpn=True):
    """Outbound policy. "restricted" = usual secure protocols plus the administrator's list,
    "allowlist" = only the administrator's list, with inbound closed as well.
    vpn_endpoints: "restricted" opens their ports, "allowlist" only these addresses (no names)."""
    if mode not in ("restricted", "allowlist"):
        raise ValueError(mode)
    strict = mode == "allowlist"
    allowed = [ANSWERS, "ct state invalid drop", *NEIGHBOUR_DISCOVERY, *DHCP_CLIENT]
    if not strict:
        allowed += [
            "udp dport { 53, 123, 443, 853 } accept",
            "tcp dport { 53, 443, 853, 4460 } accept",
        ]
    if allow_vpn:
        if not strict:
            allowed += [
                "udp dport { 500, 1194, 4500, 51820 } accept",
                "tcp dport 1194 accept",
                "meta l4proto esp accept",
            ]
        if strict:
            for item in sorted(set(vpn_endpoints)):
                server = ipaddress.ip_address(item.host)
                allowed.append(f"{'ip' if server.version == 4 else 'ip6'} daddr {server.compressed} {item.proto} dport {item.port} accept")
            allowed.append(f"meta oifkind {TUNNEL_KINDS} accept")
        else:
            allowed += [f"{proto} dport {port} accept" for proto, port in sorted({(item.proto, item.port) for item in vpn_endpoints})]
    allowed += list(rules)

    verdict = "drop" if strict else "reject with icmpx admin-prohibited"
    journal = 'limit rate 6/minute burst 5 packets log prefix "noctis-egress: " level info'
    parts = [
        "counter blocked_out { }",
        "counter blocked_forward { }",
        "counter blocked_in { }",
        "",
        "chain allowed {\n" + "\n".join(f"  {rule}" for rule in dict.fromkeys(allowed)) + "\n}\n",
        _chain("output", "output", [
            'oifname "lo" accept',
            "jump allowed",
            DHCP_FOR_GUESTS,
            journal,
            f"counter name blocked_out {verdict}",
        ]),
        _chain("forward", "forward", ["jump allowed", f"counter name blocked_forward {verdict}"]),
    ]
    if strict:
        parts.append(_chain("input", "input", [
            'iifname "lo" accept',
            "ct state { established, related } accept",
            "ip6 hoplimit 255 icmpv6 type { nd-router-advert, nd-neighbor-solicit, nd-neighbor-advert } accept",
            "udp sport 67 udp dport 68 accept",
            "udp sport 547 udp dport 546 accept",
            'iifname "virbr*" udp sport 68 udp dport 67 accept',
            "counter name blocked_in drop",
        ]))
    return _table(EGRESS, "\n".join(parts))


def render_killswitch(interfaces, endpoints):
    """Only loopback, the tunnel interfaces and the encrypted transport towards the VPN servers.

    There is intentionally no "established" rule for physical links: a connection that started
    inside the tunnel must die with it instead of continuing in the clear.
    endpoints: iterable of (ip address, protocol, port)."""
    names = sorted({valid_interface(name) for name in interfaces})
    v4, v6 = [], []
    for address, proto, port in sorted(set(endpoints)):
        parsed = ipaddress.ip_address(address)
        if proto not in ("udp", "tcp") or not 1 <= int(port) <= 65535:
            raise ValueError(f"{proto}/{port}")
        (v4 if parsed.version == 4 else v6).append(f"{parsed.compressed} . {proto} . {int(port)}")

    def elements(items):
        return f" elements = {{ {', '.join(items)} }};" if items else ""

    quoted = [f'"{name}"' for name in names]
    tunnel = f"meta %skind {TUNNEL_KINDS} %sname @tunnels"
    body = "\n".join([
        f"set tunnels {{ type ifname;{elements(quoted)} }}",
        f"set servers4 {{ type ipv4_addr . inet_proto . inet_service;{elements(v4)} }}",
        f"set servers6 {{ type ipv6_addr . inet_proto . inet_service;{elements(v6)} }}",
        "counter blocked_out { }",
        "counter blocked_forward { }",
        "",
        _chain("output", "output", [
            'oifname "lo" accept',
            tunnel % ("oif", "oif") + " accept",
            "ip daddr . meta l4proto . th dport @servers4 accept",
            "ip6 daddr . meta l4proto . th dport @servers6 accept",
            *DHCP_CLIENT,
            *NEIGHBOUR_DISCOVERY,
            DHCP_FOR_GUESTS,
            'oifname "virbr*" meta oifkind "bridge" ct direction reply accept',
            "counter name blocked_out reject with icmpx admin-prohibited",
        ], priority="filter - 10"),
        _chain("forward", "forward", [
            tunnel % ("oif", "oif") + " accept",
            tunnel % ("iif", "iif") + " ct direction reply accept",
            "counter name blocked_forward reject with icmpx admin-prohibited",
        ], priority="filter - 10"),
    ])
    return _table(KILLSWITCH, body)


def render_panic():
    chains = [
        _chain("input", "prerouting", ['iifname "lo" accept'], priority="raw"),
        _chain("output", "output", ['oifname "lo" accept'], priority="raw"),
        _chain("forward", "forward", [], priority="filter - 20"),
    ]
    return _table(PANIC, "\n".join(chains))


def valid_interface(name):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}", name) or name == "lo":
        raise HelperError(f"Nom d'interface VPN refusé : {name[:15]!r}.")
    return name


# ---------------------------------------------------------------------------------- nft I/O


def check_ruleset(ruleset):
    core.run(["nft", "-c", "-f", "-"], stdin=ruleset, timeout=20)


def load_ruleset(ruleset):
    core.run(["nft", "-f", "-"], stdin=ruleset, timeout=20)


def delete_table(name):
    core.run(["nft", "-f", "-"], stdin=f"table inet {name}\ndelete table inet {name}\n", timeout=20)


def loaded_tables():
    """Names of the loaded Noctis tables."""
    try:
        document = json.loads(core.output(["nft", "-j", "list", "tables"]) or "{}")
    except ValueError:
        return set()
    names = {item["table"]["name"] for item in document.get("nftables", []) if "table" in item}
    return {name for name in names if name.startswith("noctis_")}


def counters(name):
    try:
        document = json.loads(core.output(["nft", "-j", "list", "counters", "table", "inet", name]) or "{}")
    except ValueError:
        return {}
    return {item["counter"]["name"]: item["counter"]["packets"] for item in document.get("nftables", []) if "counter" in item}


# ----------------------------------------------------------------------------- VPN discovery

KEYFILE_DIRECTORIES = (
    "/run/NetworkManager/system-connections",
    "/etc/NetworkManager/system-connections",
    "/usr/lib/NetworkManager/system-connections",
)
OPENVPN_SERVICE = "org.freedesktop.NetworkManager.openvpn"


def split_host_port(value, default_port):
    """Accept host, host:port, [v6]:port and bare IPv6 addresses."""
    value = value.strip()
    if value.startswith("["):
        host, _, rest = value[1:].partition("]")
        port = rest.lstrip(":")
    elif value.count(":") == 1:
        host, port = value.split(":")
    else:
        host, port = value, ""
    number = int(port) if port.isdigit() else default_port
    if not host or number is None or not 1 <= number <= 65535:
        return None
    if not re.fullmatch(r"[A-Za-z0-9._:%-]{1,253}", host):
        return None
    return host.split("%", 1)[0], number


def _keyfile(source):
    parser = configparser.RawConfigParser(
        strict=False, delimiters=("=",), comment_prefixes=("#",), empty_lines_in_values=False, default_section="\0"
    )
    parser.optionxform = str
    try:
        parser.read_string(core.read_text(source))
    except configparser.Error:
        return None
    return parser


def parse_connection(source):
    """Describe a WireGuard or OpenVPN keyfile, or return None for anything else."""
    parser = _keyfile(source)
    if parser is None or not parser.has_section("connection"):
        return None
    get = lambda section, key, default="": parser.get(section, key, fallback=default).strip()
    kind = get("connection", "type")
    endpoints = []
    if kind == "wireguard":
        for section in parser.sections():
            if section.startswith("wireguard-peer."):
                pair = split_host_port(get(section, "endpoint"), None) if get(section, "endpoint") else None
                if pair:
                    endpoints.append(Endpoint(pair[0], "udp", pair[1]))
        interface = get("connection", "interface-name")
    elif kind == "vpn" and get("vpn", "service-type") == OPENVPN_SERVICE:
        endpoints = _openvpn_endpoints(lambda key: get("vpn", key))
        interface = get("vpn", "dev") or get("vpn", "tap-dev")
        if interface in ("tun", "tap"):
            interface = ""
    else:
        return None
    return {
        "uuid": get("connection", "uuid"),
        "name": get("connection", "id"),
        "type": kind,
        "interface": interface,
        "endpoints": sorted(set(endpoints)),
    }


def _openvpn_endpoints(get):
    port = int(get("port")) if get("port").isdigit() else 1194
    proto = "tcp" if get("proto-tcp") == "yes" else "udp"
    if get("proxy-type") in ("http", "socks") and get("proxy-server"):
        proxy_port = get("proxy-port")
        pair = split_host_port(get("proxy-server"), int(proxy_port) if proxy_port.isdigit() else 1080)
        return [Endpoint(pair[0], "tcp", pair[1])] if pair else []
    found = []
    for item in re.split(r"[\s,]+", get("remote")):
        if not item:
            continue
        item_proto = proto
        match = re.fullmatch(r"(.+?):(udp|tcp)(?:4|6|-client|4-client|6-client)?", item)
        if match:
            item, item_proto = match[1], match[2]
        pair = split_host_port(item, port)
        if pair:
            found.append(Endpoint(pair[0], item_proto, pair[1]))
    return found


def _wg_quick(source):
    endpoints = []
    for line in core.read_text(source).splitlines():
        key, _, value = line.split("#", 1)[0].partition("=")
        if key.strip().lower() == "endpoint":
            pair = split_host_port(value, None)
            if pair:
                endpoints.append(Endpoint(pair[0], "udp", pair[1]))
    return {"uuid": "", "name": source.stem, "type": "wg-quick", "interface": source.stem, "endpoints": sorted(set(endpoints))}


def vpn_connections():
    """Every WireGuard and OpenVPN configuration of the machine. Private keys are never returned."""
    found, seen = [], set()
    for directory in KEYFILE_DIRECTORIES:
        for source in sorted(core.path(directory).glob("*.nmconnection")):
            connection = parse_connection(source)
            # A keyfile written by hand may have no uuid: NetworkManager derives one from its path.
            identity = connection and (connection["uuid"] or str(source))
            if connection and identity not in seen:
                seen.add(identity)
                found.append(connection)
    for source in sorted(core.path("/etc/wireguard").glob("*.conf")):
        found.append(_wg_quick(source))
    return found


def resolve(host):
    """Addresses of a VPN server through the system resolver (glibc, hence systemd-resolved)."""
    try:
        return [ipaddress.ip_address(host).compressed]
    except ValueError:
        pass
    found = []
    for line in core.output(["getent", "ahosts", host], timeout=12).splitlines():
        try:
            address = ipaddress.ip_address(line.split()[0].split("%")[0])
        except (ValueError, IndexError):
            continue
        # A pinned 0.0.0.0 or loopback answer is a DNS blocker, not a server.
        if not (address.is_unspecified or address.is_loopback or address.is_multicast):
            found.append(address.compressed)
    return list(dict.fromkeys(found))


def static_records(hosts):
    """systemd.rr(5) document pinning VPN server names, so that reconnecting needs no DNS query
    outside the tunnel."""
    records = []
    for name in sorted(hosts):
        for address in hosts[name]:
            parsed = ipaddress.ip_address(address)
            records.append({"key": {"type": 1 if parsed.version == 4 else 28, "name": name}, "address": list(parsed.packed)})
    return json.dumps(records, indent=1) + "\n"
