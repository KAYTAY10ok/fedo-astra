"""Two network namespaces joined by a virtual cable, to observe what really leaves a machine.

"client" receives the rulesets of Noctis. "net" plays the local router, a server on the Internet
(IPv4 and IPv6, HTTP, HTTPS, DNS) and a WireGuard server. "net" also counts, in its own nftables
table, every packet that reaches it outside the encrypted transport: that counter is the proof,
independent from what the client believes. The namespaces of the host are never modified.
"""

import json
import os
import subprocess
import sys
import textwrap

CLIENT, NET = f"noctis-c-{os.getpid()}", f"noctis-n-{os.getpid()}"
ROUTER4, ROUTER6 = "192.0.2.1", "2001:db8::1"
SERVER4, SERVER6 = "203.0.113.10", "2001:db8:1::10"
VPN4, VPN_PORT = "198.51.100.7", 51820
INNER4, INNER6 = "10.99.0.1", "fd99::1"

# One socket per address: a UDP answer sent from a wildcard socket would come from another address.
SERVER = textwrap.dedent("""
    import selectors, socket, sys
    chosen = selectors.DefaultSelector()
    for address in sys.argv[1:]:
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        for port in (22, 53, 80, 443, 8080):
            for kind in (socket.SOCK_DGRAM, socket.SOCK_STREAM):
                s = socket.socket(family, kind)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((address, port))
                if kind == socket.SOCK_STREAM:
                    s.listen()
                chosen.register(s, selectors.EVENT_READ, "listen" if kind == socket.SOCK_STREAM else "udp")
    print("ready", flush=True)
    while True:
        for key, _ in chosen.select():
            if key.data == "listen":
                peer, _ = key.fileobj.accept()
                chosen.register(peer, selectors.EVENT_READ, "stream")
            elif key.data == "udp":
                data, peer = key.fileobj.recvfrom(2048)
                key.fileobj.sendto(b"echo " + data, peer)
            else:
                try:
                    data = key.fileobj.recv(2048)
                except OSError:
                    data = b""
                if data:
                    key.fileobj.sendall(b"echo " + data)
                else:
                    chosen.unregister(key.fileobj)
                    key.fileobj.close()
""")

PROBE = textwrap.dedent("""
    import socket, sys
    kind, address, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    s = socket.socket(family, socket.SOCK_STREAM if kind == "tcp" else socket.SOCK_DGRAM)
    s.settimeout(1.5)
    try:
        s.connect((address, port))
        s.sendall(b"noctis")
        sys.exit(0 if s.recv(64) == b"echo noctis" else 1)
    except OSError:
        sys.exit(1)
""")

# A connection opened before the ruleset: says whether the server still answers after a newline.
PERSISTENT = textwrap.dedent("""
    import socket, sys
    s = socket.create_connection((sys.argv[1], int(sys.argv[2])), 3)
    s.settimeout(2)
    for step in ("first", "second"):
        try:
            s.sendall(step.encode())
            print("answered" if s.recv(64) else "closed", flush=True)
        except OSError:
            print("silent", flush=True)
        sys.stdin.readline()
""")


def sh(*argv, check=True, stdin=None):
    result = subprocess.run([str(item) for item in argv], input=stdin, capture_output=True, text=True, check=False, timeout=60)
    if check and result.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, argv))}: {result.stderr.strip()}")
    return result


class Lab:
    def __init__(self):
        self.server = None

    def __enter__(self):
        for name in (CLIENT, NET):
            sh("ip", "netns", "add", name)
            sh("ip", "-n", name, "link", "set", "lo", "up")
        try:
            sh("ip", "-n", CLIENT, "link", "add", "eth0", "type", "veth", "peer", "name", "lan0", "netns", NET)
            for name, device, v4, v6 in ((CLIENT, "eth0", "192.0.2.2/24", "2001:db8::2/64"), (NET, "lan0", f"{ROUTER4}/24", f"{ROUTER6}/64")):
                sh("ip", "-n", name, "address", "add", v4, "dev", device)
                sh("ip", "-n", name, "address", "add", v6, "dev", device, "nodad")
                sh("ip", "-n", name, "link", "set", device, "up")
            for address in (f"{SERVER4}/32", f"{SERVER6}/128", f"{VPN4}/32"):
                sh("ip", "-n", NET, "address", "add", address, "dev", "lo")
            sh("ip", "-n", CLIENT, "route", "add", "default", "via", ROUTER4)
            sh("ip", "-n", CLIENT, "route", "add", "default", "via", ROUTER6)
            self.keys = {name: self._keypair() for name in ("client", "server")}
            self.wireguard(NET, "wg-server", "server", "client", f"{INNER4}/24", f"{INNER6}/64", listen=VPN_PORT)
            self.nft(NET, f"""
                table inet watch {{
                  counter clear {{ }}
                  counter encrypted {{ }}
                  chain seen {{
                    type filter hook prerouting priority raw; policy accept;
                    iifname != "lan0" accept
                    ip daddr {VPN4} udp dport {VPN_PORT} counter name encrypted accept
                    icmpv6 type {{ nd-neighbor-solicit, nd-neighbor-advert, nd-router-solicit, mld2-listener-report }} accept
                    counter name clear
                  }}
                }}""")
            self.server = subprocess.Popen(
                ["ip", "netns", "exec", NET, sys.executable, "-I", "-c", SERVER,
                 ROUTER4, SERVER4, VPN4, INNER4, ROUTER6, SERVER6, INNER6], stdout=subprocess.PIPE, text=True
            )
            if self.server.stdout.readline().strip() != "ready":
                raise RuntimeError("the test server did not start")
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_exc):
        if self.server:
            self.server.kill()
            self.server.wait()
            self.server.stdout.close()
        for name in (CLIENT, NET):
            sh("ip", "netns", "delete", name, check=False)

    @staticmethod
    def _keypair():
        private = sh("wg", "genkey").stdout.strip()
        return private, sh("wg", "pubkey", stdin=private + "\n").stdout.strip()

    def wireguard(self, namespace, name, own, peer, v4, v6, listen=None, endpoint=None):
        sh("ip", "-n", namespace, "link", "add", name, "type", "wireguard")
        command = ["ip", "netns", "exec", namespace, "wg", "set", name, "private-key", "/dev/stdin"]
        if listen:
            command += ["listen-port", listen]
        command += ["peer", self.keys[peer][1], "allowed-ips", "0.0.0.0/0,::/0" if endpoint else "10.99.0.2/32,fd99::2/128"]
        if endpoint:
            command += ["endpoint", endpoint]
        sh(*command, stdin=self.keys[own][0] + "\n")
        sh("ip", "-n", namespace, "address", "add", v4, "dev", name)
        sh("ip", "-n", namespace, "address", "add", v6, "dev", name, "nodad")
        sh("ip", "-n", namespace, "link", "set", name, "up")

    def tunnel_up(self, name="wg0"):
        self.wireguard(CLIENT, name, "client", "server", "10.99.0.2/24", "fd99::2/64", endpoint=f"{VPN4}:{VPN_PORT}")

    def tunnel_down(self, name="wg0"):
        sh("ip", "-n", CLIENT, "link", "delete", name)

    @staticmethod
    def nft(namespace, ruleset):
        sh("ip", "netns", "exec", namespace, "nft", "-f", "-", stdin=textwrap.dedent(ruleset))

    def reset(self):
        """Back to a client without any ruleset, and counters at zero."""
        sh("ip", "netns", "exec", CLIENT, "nft", "flush", "ruleset")
        self.reset_counters()

    @staticmethod
    def reset_counters():
        sh("ip", "netns", "exec", NET, "nft", "reset", "counters")

    @staticmethod
    def counters(namespace, table):
        document = json.loads(sh("ip", "netns", "exec", namespace, "nft", "-j", "list", "counters", "table", "inet", table).stdout)
        return {item["counter"]["name"]: item["counter"]["packets"] for item in document["nftables"] if "counter" in item}

    def leaked(self):
        """Packets that reached the outside in the clear since the last reset."""
        return self.counters(NET, "watch")["clear"]

    @staticmethod
    def probe(kind, address, port=0, namespace=CLIENT):
        if kind == "ping":
            return sh("ip", "netns", "exec", namespace, "ping", "-n", "-c", "1", "-W", "1", address, check=False).returncode == 0
        return sh("ip", "netns", "exec", namespace, sys.executable, "-I", "-c", PROBE, kind, address, port, check=False).returncode == 0

    @staticmethod
    def persistent(address, port):
        return subprocess.Popen(
            ["ip", "netns", "exec", CLIENT, sys.executable, "-I", "-c", PERSISTENT, address, str(port)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )
