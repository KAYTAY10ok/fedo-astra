"""Real packets through the generated rulesets. Needs root, nftables, iproute2 and WireGuard.

    sudo python3 -m unittest -v tests/security/test_netns.py
"""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "helper")]

import noctis_firewall as firewall  # noqa: E402
import noctis_security as security  # noqa: E402
from netns_lab import CLIENT, INNER4, INNER6, NET, ROUTER4, SERVER4, SERVER6, VPN4, VPN_PORT, Lab, sh  # noqa: E402

CLEAR = {
    "IPv4 TCP": ("tcp", SERVER4, 443),
    "IPv4 UDP": ("udp", SERVER4, 8080),
    "IPv4 ping": ("ping", SERVER4),
    "IPv6 TCP": ("tcp", SERVER6, 443),
    "IPv6 UDP": ("udp", SERVER6, 8080),
    "IPv6 ping": ("ping", SERVER6),
    "DNS over UDP": ("udp", SERVER4, 53),
    "DNS over TCP": ("tcp", SERVER4, 53),
    "DNS over IPv6": ("udp", SERVER6, 53),
    "DNS of the router": ("udp", ROUTER4, 53),
    "other port of the VPN server": ("tcp", VPN4, 443),
    "DNS of the VPN server outside the tunnel": ("udp", VPN4, 53),
}
TUNNEL = {
    "tunnel IPv4 TCP": ("tcp", INNER4, 443),
    "tunnel IPv4 ping": ("ping", INNER4),
    "tunnel IPv6 TCP": ("tcp", INNER6, 443),
    "tunnel DNS": ("udp", INNER4, 53),
    "tunnel DNS over IPv6": ("udp", INNER6, 53),
}
ENDPOINTS = [(VPN4, "udp", VPN_PORT)]


def usable():
    return os.geteuid() == 0 and all(shutil.which(name) for name in ("nft", "ip", "wg", "ping"))


@unittest.skipUnless(usable(), "needs root, nft, ip, wg and ping")
class Namespaces(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = cls.enterClassContext(Lab())

    def setUp(self):
        self.lab.reset()
        sh("ip", "-n", CLIENT, "link", "delete", "wg0", check=False)

    def load(self, ruleset):
        self.lab.nft(CLIENT, ruleset)
        self.lab.reset_counters()

    def expect(self, probes, reachable):
        for name, probe in probes.items():
            with self.subTest(name):
                self.assertEqual(self.lab.probe(*probe), reachable, f"{name}: expected {'an answer' if reachable else 'nothing'}")

    def test_0_without_rules_everything_answers(self):
        """The laboratory works, otherwise "blocked" below would prove nothing."""
        self.lab.tunnel_up()
        self.expect(CLEAR | TUNNEL, True)
        self.assertGreater(self.lab.leaked(), 0)

    def test_1_killswitch_blocks_everything_outside_the_tunnel(self):
        self.load(firewall.render_killswitch(["wg0"], ENDPOINTS))
        self.expect(CLEAR, False)
        self.assertEqual(self.lab.leaked(), 0)
        self.assertGreaterEqual(self.lab.counters(CLIENT, "noctis_killswitch")["blocked_out"], len(CLEAR))

        self.lab.tunnel_up()
        self.expect(TUNNEL, True)
        self.expect(CLEAR, False)
        self.assertTrue(self.lab.probe("tcp", "127.0.0.1", 9) is False and self.lab.probe("ping", "127.0.0.1"))
        self.assertGreater(self.lab.counters(NET, "watch")["encrypted"], 0)
        self.assertEqual(self.lab.leaked(), 0)

    def test_2_killswitch_has_no_gap_while_the_tunnel_reconnects(self):
        self.load(firewall.render_killswitch(["wg0"], ENDPOINTS))
        for _ in range(3):
            self.lab.tunnel_up()
            self.expect({"tunnel": TUNNEL["tunnel IPv4 TCP"]}, True)
            self.lab.tunnel_down()
            # Without the tunnel its addresses follow the default route: they must not leave in clear.
            self.expect({"tunnel address, tunnel down": TUNNEL["tunnel DNS"], "IPv4 TCP": CLEAR["IPv4 TCP"], "DNS": CLEAR["DNS over IPv6"]}, False)
        self.assertEqual(self.lab.leaked(), 0)

    def test_3_killswitch_is_replaced_without_a_gap(self):
        """A generator of traffic runs while the table is replaced 60 times."""
        ruleset = firewall.render_killswitch(["wg0"], ENDPOINTS)
        self.load(ruleset)
        flood = subprocess.Popen(
            ["ip", "netns", "exec", CLIENT, sys.executable, "-I", "-c",
             f"import socket\ns=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)\nprint('go',flush=True)\nn=0\n"
             f"while True:\n try: s.sendto(b'x',('{SERVER4}',53))\n except OSError: pass\n"],
            stdout=subprocess.PIPE, text=True)
        try:
            flood.stdout.readline()
            for _ in range(60):
                self.lab.nft(CLIENT, ruleset)
        finally:
            flood.kill()
            flood.wait()
            flood.stdout.close()
        self.assertEqual(self.lab.leaked(), 0)

    def test_4_killswitch_stops_connections_opened_before(self):
        connection = self.lab.persistent(SERVER4, 443)
        try:
            self.assertEqual(connection.stdout.readline().strip(), "answered")
            self.load(firewall.render_killswitch(["wg0"], ENDPOINTS))
            connection.stdin.write("\n")
            connection.stdin.flush()
            self.assertEqual(connection.stdout.readline().strip(), "silent")
            self.assertEqual(self.lab.leaked(), 0)
        finally:
            connection.kill()
            connection.communicate()

    def test_5_killswitch_wants_a_real_tunnel_not_a_name(self):
        """An ordinary interface that carries the name of the tunnel stays blocked."""
        self.load(firewall.render_killswitch(["eth0"], ENDPOINTS))
        self.expect({"IPv4 TCP": CLEAR["IPv4 TCP"], "DNS": CLEAR["DNS over UDP"]}, False)
        self.assertEqual(self.lab.leaked(), 0)

    def test_6_panic_drops_everything_but_loopback(self):
        self.lab.tunnel_up()
        self.assertTrue(self.lab.probe("ping", "192.0.2.2", namespace=NET))
        self.load(firewall.render_panic())
        self.expect(CLEAR | TUNNEL, False)
        self.assertFalse(self.lab.probe("ping", "192.0.2.2", namespace=NET), "incoming packets must be dropped")
        self.assertTrue(self.lab.probe("ping", "127.0.0.1") and self.lab.probe("ping", "::1"), "loopback must keep working")
        watch = self.lab.counters(NET, "watch")
        self.assertEqual((watch["clear"], watch["encrypted"]), (0, 0))

    def test_7_restricted_policy(self):
        rules = firewall.parse_allow_rule(f"tcp 22 {SERVER4}").splitlines()
        self.load(firewall.render_egress("restricted", rules=rules, vpn_endpoints=[firewall.Endpoint("vpn.example", "udp", VPN_PORT)]))
        self.expect({
            "HTTPS": ("tcp", SERVER4, 443), "HTTPS over IPv6": ("tcp", SERVER6, 443), "DNS": ("udp", SERVER4, 53),
            "exception": ("tcp", SERVER4, 22),
        }, True)
        self.expect({
            "HTTP": ("tcp", SERVER4, 80), "other UDP": ("udp", SERVER4, 8080), "SSH elsewhere": ("tcp", ROUTER4, 22),
            "SSH over IPv6": ("tcp", SERVER6, 22), "ping": ("ping", SERVER4),
        }, False)
        self.assertGreater(self.lab.counters(CLIENT, "noctis_egress")["blocked_out"], 0)

    def test_8_allow_list_policy(self):
        rules = firewall.parse_allow_rule(f"tcp 443 {SERVER4}").splitlines()
        self.load(firewall.render_egress("allowlist", rules=rules, allow_vpn=False))
        self.expect({"listed server": ("tcp", SERVER4, 443)}, True)
        self.expect({
            "same port elsewhere": ("tcp", ROUTER4, 443), "other port": ("tcp", SERVER4, 80), "DNS": ("udp", SERVER4, 53),
            "IPv6": ("tcp", SERVER6, 443), "ping": ("ping", SERVER4),
        }, False)
        self.assertFalse(self.lab.probe("ping", "192.0.2.2", namespace=NET), "incoming packets must be dropped")

    def test_a_tunnel_gets_its_routes_back_after_the_emergency_cut(self):
        """wg-quick keeps its default route in a table of its own, which the kernel empties when the link goes down."""
        self.lab.tunnel_up()
        for family in ("-4", "-6"):
            sh("ip", "-n", CLIENT, family, "route", "add", "default", "dev", "wg0", "table", "51820")
            sh("ip", "-n", CLIENT, family, "rule", "add", "not", "fwmark", "51820", "table", "51820")
        sh("ip", "netns", "exec", CLIENT, "wg", "set", "wg0", "fwmark", "51820")
        code = (
            "import json, sys; sys.path.insert(0, sys.argv[1]); import noctis_security as s; links = []\n"
            "record = {'manual': s.manual_links()}; s.cut_links(links); down = s.interfaces_up()\n"
            "print(json.dumps([links, down, s.restore_manual_links({**record, 'links': links})]))"
        )
        paths = {"IPv4": ("-4", "1.1.1.1"), "IPv6": ("-6", "2606:4700:4700::1111")}

        def seen():
            routes = {name: sh("ip", "-n", CLIENT, family, "route", "get", address).stdout for name, (family, address) in paths.items()}
            main = [sh("ip", "-n", CLIENT, family, "route", "show", "default").stdout.split() for family in ("-4", "-6")]
            return {name: " dev wg0 " in text for name, text in routes.items()}, main

        try:
            before = seen()
            self.assertEqual(before[0], {"IPv4": True, "IPv6": True})
            answer = json.loads(sh("ip", "netns", "exec", CLIENT, sys.executable, "-B", "-c", code, str(Path(security.__file__).parent)).stdout)
            self.assertEqual((sorted(answer[0]), answer[1:]), (["eth0", "wg0"], [[], []]))
            self.assertEqual(seen(), before)
            self.expect({"tunnel": TUNNEL["tunnel IPv4 TCP"], "tunnel IPv6": TUNNEL["tunnel IPv6 TCP"]}, True)
        finally:
            for family in ("-4", "-6"):
                sh("ip", "-n", CLIENT, family, "rule", "delete", "not", "fwmark", "51820", "table", "51820", check=False)

    def test_9_independent_tables_add_up(self):
        """The kill switch, the profile policy and the emergency cut never open what another closes."""
        self.lab.tunnel_up()
        self.load(firewall.render_egress("restricted") + firewall.render_killswitch(["wg0"], ENDPOINTS))
        self.expect({"tunnel HTTPS": ("tcp", INNER4, 443), "tunnel DNS": ("udp", INNER4, 53)}, True)
        self.expect({"tunnel HTTP": ("tcp", INNER4, 80), "HTTPS in clear": ("tcp", SERVER4, 443)}, False)
        self.lab.nft(CLIENT, firewall.render_panic())
        self.expect({"tunnel HTTPS": ("tcp", INNER4, 443)}, False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
