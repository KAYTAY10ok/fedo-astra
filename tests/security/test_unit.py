"""The helper without touching the machine: validation, rulesets, recovery after a failure.

    python3 -B -m unittest -v tests/security/test_unit.py      (root adds "nft -c" and SVG rendering)
"""

import ast
import configparser
import contextlib
import io
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
import zipfile
from pathlib import Path
from unittest import mock

REPOSITORY = Path(__file__).resolve().parents[2]
HELPER = REPOSITORY / "helper"
ROOTFS = REPOSITORY / "system/rootfs"
sys.path.insert(0, str(HELPER))

import noctis_branding as branding  # noqa: E402
import noctis_firewall as firewall  # noqa: E402
import noctis_helper as core  # noqa: E402
import noctis_modules as modules  # noqa: E402
import noctis_security as security  # noqa: E402
import noctis_system as system  # noqa: E402
from noctis_helper import HelperError, UsageError  # noqa: E402

PROFILES = REPOSITORY / "profiles/security"
PUBLIC_KEY = "xTIBaLykqfaSxH7QqVOEg1I40d3RdZ3B5P7bHqv3pWk="


def finished(argv=(), code=0, out="", err=""):
    return subprocess.CompletedProcess(argv, code, out, err)


class Sandbox(unittest.TestCase):
    """Every path of the helper is below a temporary directory, and no program is started."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        for target, value in ((core, {"ROOT": holder.name}), (core.syslog, {"syslog": mock.Mock()})):
            patcher = mock.patch.multiple(target, **value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def file(self, name, content="", mode=0o644):
        target = self.root / name.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        (target.write_bytes if isinstance(content, bytes) else target.write_text)(content)
        target.chmod(mode)
        return target

    def replace(self, target, name, value):
        patcher = mock.patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)
        return value

    def profiles(self):
        for source in PROFILES.glob("*.json"):
            self.file(f"{security.DEFINITIONS}/{source.name}", source.read_text("utf-8"))


# ---------------------------------------------------------------------------------- runtime


class Dispatch(Sandbox):
    def call(self, group, *args, root=True):
        self.replace(core, "harden_process", mock.Mock())
        self.replace(core.os, "geteuid", lambda: 0 if root else 1000)
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            code = core.main(group, list(args))
        lines = shown.getvalue().splitlines()
        self.assertEqual(len(lines), 1, "exactly one JSON document")
        return code, json.loads(lines[0])

    def test_usage_errors(self):
        for group, *args in (
            ("security",), ("security", "net-kill"), ("security", "apply"), ("security", "apply", "daily", "x"), ("security", "apply", "../daily"),
            ("security", "apply", "--help"), ("relax", "apply", "lockdown"), ("vpn", "killswitch"), ("vpn", "killswitch", "ON"), ("kill", "net-kill", "now"),
            ("kill", "net-restore"), ("restore", "net-kill"), ("state", "refresh", "x"), ("system", "boot-mode", "fast"), ("system", "boot-menu"),
            ("system", "boot-menu", "--timeout"), ("system", "boot-menu", "--timeout", "61"), ("system", "boot-menu", "--timeout", "-1"),
            ("system", "boot-menu", "--timeout", "5;reboot"), ("system", "boot-menu", "--default", "osprober-x"),
            ("system", "boot-menu", "--timeout", "5", "--timeout", "6"), ("system", "snapshot-create"), ("system", "snapshot-create", "-x"),
            ("system", "snapshot-create", "a\nb"), ("system", "snapshot-create", "x" * 101), ("system", "snapshot-restore", "0"),
            ("system", "snapshot-restore", "1 2"), ("system", "update-apply", "--assumeno"), ("system", "boot"), ("module", "install"),
            ("module", "install", "../../etc/passwd"), ("module", "install", "A"), ("module", "install", "a" * 60), ("module", "update", "vlc"),
            ("security", "apply", "x" * 600), ("security", "apply", "a\0b"),
        ):
            with self.subTest(f"{group} {args}"):
                code, answer = self.call(group, *args)
                self.assertEqual((code, answer["ok"]), (2, False), answer)
                self.assertTrue(answer["error"])

    def test_needs_root(self):
        code, answer = self.call("kill", "net-kill", root=False)
        self.assertEqual((code, answer["ok"]), (3, False))

    def test_a_crash_still_answers(self):
        self.replace(security, "verb_refresh", mock.Mock(side_effect=RuntimeError("secret detail")))
        code, answer = self.call("state", "refresh")
        self.assertEqual(code, 1)
        self.assertNotIn("secret detail", answer["error"])

    def test_launchers(self):
        """Each launcher is isolated from the caller's environment and opens one group only."""
        for group in core.GROUPS:
            text = (HELPER / f"noctis-helper-{group}").read_text()
            self.assertEqual(text.splitlines()[0], "#!/usr/bin/python3 -I")
            calls = [node for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "main"]
            self.assertEqual([call.args[0].value for call in calls], [group])
            for module, verbs in (core.GROUPS[group],):
                for function in verbs.values():
                    self.assertTrue(callable(getattr(__import__(module), function)), function)
        self.assertEqual({item.name for item in HELPER.glob("noctis-helper-*")}, {f"noctis-helper-{group}" for group in core.GROUPS})

    def test_no_shell_anywhere(self):
        for source in HELPER.glob("*.py"):
            for node in ast.walk(ast.parse(source.read_text("utf-8"))):
                if isinstance(node, ast.keyword) and node.arg == "shell":
                    self.fail(f"{source.name}: shell=")
                if isinstance(node, ast.Attribute) and node.attr in ("system", "popen", "execvp", "getoutput"):
                    self.fail(f"{source.name}: {node.attr}")
                if isinstance(node, ast.Constant) and node.value in ("bash", "sh", "/bin/sh", "/usr/bin/bash", "/bin/bash"):
                    self.fail(f"{source.name}: starts a shell")

    def test_environment_of_programs(self):
        self.replace(core, "ROOT", "")
        with mock.patch.dict(os.environ, {"LD_PRELOAD": "/tmp/x.so", "PYTHONPATH": "/tmp", "PATH": "/tmp"}):
            shown = core.run(["env"]).stdout.splitlines()
        self.assertEqual(sorted(shown), sorted(f"{key}={value}" for key, value in core.ENVIRONMENT.items()))


class Polkit(unittest.TestCase):
    EXPECTED = {
        "security": ("org.noctis.security.apply", "yes"), "relax": ("org.noctis.security.relax", "auth_admin"),
        "kill": ("org.noctis.net.kill", "yes"), "restore": ("org.noctis.net.restore", "auth_admin_keep"),
        "vpn": ("org.noctis.vpn.killswitch", "auth_admin_keep"), "state": ("org.noctis.state.refresh", "yes"),
        "system": ("org.noctis.system.configure", "auth_admin_keep"), "module": ("org.noctis.module.manage", "auth_admin_keep"),
    }

    def test_actions_match_the_contract(self):
        tree = ElementTree.parse(ROOTFS / "usr/share/polkit-1/actions/org.noctis.policy")
        language = "{http://www.w3.org/XML/1998/namespace}lang"
        found = {}
        for action in tree.iter("action"):
            self.assertIn(action.findtext("defaults/allow_any"), ("no", "auth_admin"))
            self.assertEqual(action.findtext("defaults/allow_inactive"), "no")
            for tag in ("description", "message"):
                self.assertEqual([item.get(language) for item in action.findall(tag)], [None, "fr"], action.get("id"))
            annotation = action.find("annotate[@key='org.freedesktop.policykit.exec.path']").text
            found[annotation] = (action.get("id"), action.findtext("defaults/allow_active"))
        self.assertEqual(found, {f"/usr/libexec/noctis/noctis-helper-{group}": value for group, value in self.EXPECTED.items()})

    def test_the_launcher_of_the_boot_has_no_action(self):
        self.assertEqual(set(core.GROUPS) - set(self.EXPECTED), {"boot"})


class Files(Sandbox):
    def test_atomic_write(self):
        previous = os.umask(0o077)
        self.addCleanup(os.umask, previous)
        target = self.root / "etc/noctis/new/file"
        core.atomic_write(target, "é\n")
        self.assertEqual((target.read_text("utf-8"), stat.S_IMODE(target.stat().st_mode)), ("é\n", 0o644))
        self.assertEqual(stat.S_IMODE(target.parent.stat().st_mode), 0o755)
        with mock.patch.object(os, "replace", side_effect=OSError(28, "No space left")), self.assertRaises(OSError):
            core.atomic_write(target, "other")
        self.assertEqual((target.read_text("utf-8"), [item.name for item in target.parent.iterdir()]), ("é\n", ["file"]))

    def test_configuration_is_never_executed(self):
        source = self.file("etc/x.conf", "# c\nPROFILE='lockdown'\nA=$(touch /tmp/x)\nKILLSWITCH=on\nbroken\n B = \"x y\" \n")
        self.assertEqual(core.read_conf(source), {"PROFILE": "lockdown", "A": "$(touch /tmp/x)", "KILLSWITCH": "on", "B": "x y"})

    def test_lock(self):
        with core.Lock("security"), self.assertRaises(HelperError):
            core.Lock("security", wait=0.2).__enter__()
        with core.Lock("security", wait=0), core.Lock("packages", wait=0):
            pass

    def test_untrusted_configuration_is_refused(self):
        source = self.file("etc/open.conf", "", 0o666)
        self.replace(core, "ROOT", "")
        with self.assertRaises(HelperError):
            core.require_trusted(source)


# --------------------------------------------------------------------------------- firewall


class Rules(Sandbox):
    def test_accepted_rules(self):
        for line, expected in {
            "tcp 22 192.168.1.10": "ip daddr 192.168.1.10/32 tcp dport 22 accept",
            "tcp 631 192.168.1.7/24": "ip daddr 192.168.1.0/24 tcp dport 631 accept",
            "udp 5000-5010 2001:db8::/32": "ip6 daddr 2001:db8::/32 udp dport 5000-5010 accept",
            "tcp * 10.0.0.1": "ip daddr 10.0.0.1/32 meta l4proto tcp accept",
            "icmp *": "icmp type echo-request accept\nicmpv6 type echo-request accept",
            "any * 10.1.0.0/16": "ip daddr 10.1.0.0/16 accept",
        }.items():
            with self.subTest(line):
                self.assertEqual(firewall.parse_allow_rule(line), expected)

    def test_refused_rules(self):
        for line in (
            "tcp", "tcp http", "tcp 0", "tcp 70000", "tcp 20-10", "sctp 5", "any *", "any * *", "any * 0.0.0.0/0", "any * ::/0", "any 22 10.0.0.1",
            "icmp 8", "tcp 22 example.org", "tcp 22 10.0.0.1 accept", "tcp 22 10.0.0.1;flush", "tcp 22 } chain x {", "tcp 22 10.0.0.1/40",
        ):
            with self.subTest(line), self.assertRaises(HelperError):
                firewall.parse_allow_rule(line)

    def test_one_bad_line_refuses_the_list_and_says_where(self):
        self.file("list/a.conf", "tcp 443 # web\n\ntcp 443\n")
        self.file("list/LISEZMOI", "free text")
        self.assertEqual(firewall.load_allow_list(self.root / "list"), ["tcp dport 443 accept"])
        self.file("list/b.conf", "# x\ntcp 443\nudp x\n")
        with self.assertRaisesRegex(HelperError, r"b\.conf, ligne 3"):
            firewall.load_allow_list(self.root / "list")

    def rulesets(self):
        rules = [line for text in ("tcp 22 192.0.2.1", "icmp *", "any * 2001:db8::/32", "udp 5000-5010", "tcp *") for line in firewall.parse_allow_rule(text).splitlines()]
        servers = [firewall.Endpoint("vpn.example", "udp", 51820), firewall.Endpoint("2001:db8::1", "tcp", 443)]
        yield "panic", firewall.render_panic()
        yield "kill switch", firewall.render_killswitch(["wg0", "tun0", "mon-vpn.1"], [("192.0.2.7", "udp", 51820), ("2001:db8::7", "udp", 51820), ("192.0.2.8", "tcp", 443)])
        yield "kill switch, closed", firewall.render_killswitch([], [])
        yield "kill switch, IPv6 only", firewall.render_killswitch(["wg0"], [("2001:db8::7", "udp", 51820)])
        addresses = [firewall.Endpoint("192.0.2.7", "udp", 51820), firewall.Endpoint("2001:db8::1", "tcp", 443)]
        for mode in ("restricted", "allowlist"):
            for vpn in (False, True):
                yield f"{mode}, vpn={vpn}", firewall.render_egress(mode, rules, servers if mode == "restricted" else addresses, vpn)
                yield f"{mode}, empty, vpn={vpn}", firewall.render_egress(mode, allow_vpn=vpn)
        yield "everything in one transaction", firewall.render_egress("restricted") + firewall.render_killswitch(["wg0"], []) + firewall.render_panic()

    def test_every_ruleset_passes_nft(self):
        if os.geteuid() != 0 or not shutil.which("nft") or not shutil.which("unshare"):
            self.skipTest("needs root and nft")
        scripts = [(source.name, text) for source in HELPER.glob("noctis-*") for text in re.findall(r"<<'NFT'\n(.*?)\nNFT\n", source.read_text("utf-8"), re.S)]
        self.assertEqual(len(scripts), 2, "the rulesets embedded in the scripts were not found")
        for name, ruleset in [*self.rulesets(), *scripts]:
            with self.subTest(name):
                result = subprocess.run(["unshare", "--net", "nft", "-c", "-f", "-"], input=ruleset + "\n", capture_output=True, text=True, check=False)
                self.assertEqual((result.returncode, result.stderr), (0, ""), ruleset)

    def test_policies_are_closed_by_default(self):
        for name, ruleset in self.rulesets():
            with self.subTest(name):
                chains = re.findall(r"type filter hook \w+ priority [^;]+; policy (\w+);", ruleset)
                self.assertTrue(chains and set(chains) == {"drop"})
        closed = firewall.render_killswitch(["wg0"], [])
        self.assertNotIn("dport 53", closed)
        self.assertNotIn("established", closed)

    def test_lockdown_opens_the_vpn_servers_not_their_ports(self):
        text = firewall.render_egress("allowlist", vpn_endpoints=[firewall.Endpoint("192.0.2.7", "tcp", 25), firewall.Endpoint("2001:db8::7", "udp", 53)])
        self.assertIn("    ip daddr 192.0.2.7 tcp dport 25 accept", text)
        self.assertIn("    ip6 daddr 2001:db8::7 udp dport 53 accept", text)
        self.assertIsNone(re.search(r"^\s*(tcp|udp) dport", text, re.M))
        with self.assertRaises(ValueError):
            firewall.render_egress("allowlist", vpn_endpoints=[firewall.Endpoint("vpn.example", "udp", 1)])

    def test_interface_names_cannot_inject_rules(self):
        for name in ('x" accept', "lo", "a" * 16, "", "-x", "wg0;", "wg 0", "é"):
            with self.subTest(name), self.assertRaises(HelperError):
                firewall.render_killswitch([name], [])
        with self.assertRaises(ValueError):
            firewall.render_killswitch([], [("192.0.2.1 accept", "udp", 1)])
        with self.assertRaises(ValueError):
            firewall.render_killswitch([], [("192.0.2.1", "esp", 1)])


class Discovery(Sandbox):
    def connection(self, name, text):
        return self.file(f"/etc/NetworkManager/system-connections/{name}.nmconnection", text, 0o600)

    def test_wireguard(self):
        peers = "".join(
            f"[wireguard-peer.{index}{PUBLIC_KEY}]\nendpoint={endpoint}\npreshared-key=PSK\nallowed-ips=0.0.0.0/0;\n"
            for index, endpoint in enumerate(("vpn.example.org:51820", "[2001:db8::5]:443", "192.0.2.5:1", "broken", "192.0.2.5:99999"))
        )
        self.connection("a", f"[connection]\nid=Maison\nuuid=u1\ntype=wireguard\ninterface-name=wg-home\n[wireguard]\nprivate-key=TOPSECRET\n{peers}")
        self.connection("b", "[connection]\nid=Sans uuid 1\ntype=wireguard\ninterface-name=wg1\n")
        self.connection("c", "[connection]\nid=Sans uuid 2\ntype=wireguard\ninterface-name=wg2\n")
        self.connection("d", "[connection]\nid=Wi-Fi\nuuid=u4\ntype=wifi\n")
        self.connection("e", "not a keyfile")
        self.file("/run/NetworkManager/system-connections/a.nmconnection", "[connection]\nid=Maison (session)\nuuid=u1\ntype=wireguard\ninterface-name=wg-run\n")
        found = firewall.vpn_connections()
        self.assertEqual([item["interface"] for item in found], ["wg-run", "wg1", "wg2"], "run wins over etc, and connections without uuid all count")
        self.assertEqual(
            firewall.parse_connection(self.root / "etc/NetworkManager/system-connections/a.nmconnection")["endpoints"],
            [firewall.Endpoint("192.0.2.5", "udp", 1), firewall.Endpoint("2001:db8::5", "udp", 443), firewall.Endpoint("vpn.example.org", "udp", 51820)],
        )
        self.assertNotIn("SECRET", repr(found))

    def test_openvpn(self):
        base = "[connection]\nid=x\nuuid=u\ntype=vpn\n[vpn]\nservice-type=org.freedesktop.NetworkManager.openvpn\n"
        for extra, expected, interface in (
            ("remote=vpn.example.org\n", [("vpn.example.org", "udp", 1194)], ""),
            ("remote=a.example:443:tcp, b.example 2001:db8::1\nport=1195\ndev=tun\n", [("2001:db8::1", "udp", 1195), ("a.example", "tcp", 443), ("b.example", "udp", 1195)], ""),
            ("remote=a.example\nproto-tcp=yes\ndev=bureau0\n", [("a.example", "tcp", 1194)], "bureau0"),
            ("remote=a.example\nproxy-type=socks\nproxy-server=192.0.2.3\n", [("192.0.2.3", "tcp", 1080)], ""),
        ):
            with self.subTest(extra):
                found = firewall.parse_connection(self.connection("o", base + extra))
                self.assertEqual(([(item.host, item.proto, item.port) for item in found["endpoints"]], found["interface"]), (expected, interface))

    def test_wg_quick(self):
        self.file("/etc/wireguard/wg0.conf", "[Interface]\nPrivateKey = TOPSECRET\n[Peer]\nEndpoint = vpn.example.org:51820 # note\nendpoint=[2001:db8::9]:7\n", 0o600)
        found = firewall.vpn_connections()
        self.assertEqual((found[0]["interface"], len(found[0]["endpoints"])), ("wg0", 2))
        self.assertNotIn("SECRET", repr(found))

    def test_resolution_ignores_blockers(self):
        self.replace(core, "output", lambda *_args, **_options: "0.0.0.0 STREAM x\n192.0.2.9 STREAM x\n192.0.2.9 DGRAM\n::1 STREAM\n2001:db8::9%eth0 STREAM")
        self.assertEqual(firewall.resolve("vpn.example.org"), ["192.0.2.9", "2001:db8::9"])
        self.assertEqual(firewall.resolve("2001:DB8::1"), ["2001:db8::1"])

    def test_static_records(self):
        records = json.loads(firewall.static_records({"v.example": ["192.0.2.1", "2001:db8::1"]}))
        self.assertEqual(records[0], {"key": {"type": 1, "name": "v.example"}, "address": [192, 0, 2, 1]})
        self.assertEqual((records[1]["key"]["type"], len(records[1]["address"])), (28, 16))


# --------------------------------------------------------------------------------- security


class Profiles(Sandbox):
    def setUp(self):
        super().setUp()
        self.profiles()
        self.replace(security, "active_vpns", lambda *_args: [])

    def test_definitions(self):
        levels = [security.definition(name)["level"] for name in ("daily", "secure-network", "lockdown")]
        self.assertEqual(levels, [0, 1, 2])
        for key, value in (("egress", "everything"), ("firewall_zone", "trusted"), ("stop_units", ["../x"]), ("level", 0), ("usbguard", "yes"), ("dns", None)):
            data = json.loads((PROFILES / "lockdown.json").read_text("utf-8"))
            data[key] = value
            self.file(f"{security.DEFINITIONS}/lockdown.json", json.dumps(data))
            with self.subTest(key), self.assertRaises(HelperError):
                security.definition("lockdown")

    def test_a_damaged_configuration_never_relaxes(self):
        self.assertEqual(security.current_profile(), "daily")
        for text in ("", "PROFILE=\n", "PROFILE=none\n", "garbage"):
            self.file(security.CONF, text)
            self.assertEqual(security.current_profile(), "lockdown", repr(text))
        security.write_conf(profile="secure-network", killswitch=True)
        self.assertEqual((security.current_profile(), security.killswitch_wanted()), ("secure-network", True))
        security.write_conf(killswitch=False)
        self.assertEqual((security.current_profile(), security.killswitch_wanted()), ("secure-network", False))

    def test_the_launcher_without_password_cannot_relax(self):
        self.replace(security, "Transition", mock.Mock(side_effect=AssertionError("must not be reached")))
        for current, target in (("lockdown", "secure-network"), ("lockdown", "daily"), ("secure-network", "daily")):
            security.write_conf(profile=current)
            with self.subTest(f"{current} -> {target}"), self.assertRaises(HelperError) as caught:
                security.verb_apply_stricter([target])
            self.assertEqual(caught.exception.code, 3)

    def test_a_failed_change_returns_to_the_previous_profile(self):
        self.replace(security, "refresh", lambda *_args: {})
        applied = []

        class Fake:
            warnings, notes = [], []

            def __init__(self, profile, _approved=None):
                self.profile = profile
                self.definition = {"purge_clipboard": False}

            def apply(self):
                applied.append(self.profile)
                if self.profile == "lockdown":
                    raise HelperError("nft")

        self.replace(security, "Transition", Fake)
        security.write_conf(profile="secure-network")
        with self.assertRaisesRegex(HelperError, "rétabli"):
            security.verb_apply_stricter(["lockdown"])
        self.assertEqual((applied, security.current_profile()), (["lockdown", "secure-network"], "secure-network"))

    def test_boot_replaces_missing_rules_with_closed_ones(self):
        loaded = []
        self.replace(firewall, "loaded_tables", lambda: {name for text in loaded for name in re.findall(r"^table inet (\w+) \{", text, re.M)})
        self.replace(firewall, "load_ruleset", loaded.append)
        self.replace(firewall, "counters", lambda _name: {})
        security.write_conf(profile="lockdown", killswitch=True)
        closed = self.file(security.NM_CLOSED)
        answer = security.verb_boot_early([])
        self.assertEqual((answer["ok"], len(answer["problems"]), len(loaded)), (True, 2, 2))
        self.assertEqual(answer["state"]["degraded"], [])
        self.assertNotIn("dport 443", "".join(loaded))
        self.assertFalse(closed.exists(), "NetworkManager may manage the devices again once the filter works")
        self.assertEqual(security.verb_boot_early([])["problems"], [])

    def test_boot_reports_what_stays_open(self):
        self.replace(firewall, "loaded_tables", set)
        self.replace(firewall, "load_ruleset", mock.Mock(side_effect=HelperError("nft")))
        security.write_conf(profile="secure-network", killswitch=True)
        closed = self.file(security.NM_CLOSED)
        answer = security.verb_boot_early([])
        self.assertEqual((answer["ok"], answer["state"]["degraded"]), (False, ["noctis_egress", "noctis_killswitch"]))
        self.assertTrue(closed.exists())

    def test_boot_writes_damaged_rules_again(self):
        loaded = []

        def check(text):
            if not text.rstrip().endswith("}"):
                raise HelperError("nft")

        self.replace(firewall, "load_ruleset", loaded.append)
        self.replace(firewall, "loaded_tables", lambda: {firewall.EGRESS, firewall.KILLSWITCH})
        self.replace(firewall, "check_ruleset", mock.Mock(side_effect=check))
        self.replace(security, "collect_state", lambda *_args: {})
        self.file(f"{security.EGRESS_LIST}/essai.conf", "tcp 2222\n")
        self.file(security.APPLIED, json.dumps({"profile": "secure-network"}))
        security.write_conf(profile="secure-network", killswitch=True)
        saved = self.file(security.EGRESS_RULES, "table inet noctis_egress {\n  chain output {")
        killswitch = self.file(security.KILLSWITCH_RULES, "table inet")
        security.verb_boot_late([])
        self.assertIn("2222", saved.read_text())
        self.assertIn(firewall.render_killswitch([], []), loaded)
        self.assertEqual(killswitch.read_text(), firewall.render_killswitch([], []))
        loaded.clear()
        security.verb_boot_late([])
        self.assertFalse([text for text in loaded if "noctis_egress" in text], "valid rules are not touched")

    def test_killswitch_facts(self):
        self.replace(firewall, "resolve", lambda host: {"new.example": ["192.0.2.1"]}.get(host, []))
        connections = [{"interface": "wg0", "endpoints": [firewall.Endpoint(host, "udp", 1) for host in ("new.example", "known.example", "lost.example", "192.0.2.4")]}]
        self.replace(firewall, "resolve", lambda host: {"new.example": ["192.0.2.1"], "192.0.2.4": ["192.0.2.4"]}.get(host, []))
        approved = [(host, "udp", 1) for host in ("192.0.2.4", "known.example", "lost.example", "new.example")]
        facts = security.collect_killswitch(connections, approved, {"known.example": ["2001:db8::2"]}, extra_interface="tun3")
        self.assertEqual(facts, {
            "interfaces": ["tun3", "wg0"], "unresolved": ["lost.example"], "hosts": {"new.example": ["192.0.2.1"], "known.example": ["2001:db8::2"]},
            "endpoints": [["192.0.2.1", "udp", 1], ["192.0.2.4", "udp", 1], ["2001:db8::2", "udp", 1]],
            "approved": [list(item) for item in approved], "unapproved": [],
        })

    def nft(self):
        """nft as a set of loaded tables; "broken" makes every call fail."""
        tables, loaded = set(), []

        def load(text):
            if self.broken:
                raise HelperError("nft")
            loaded.append(text)
            tables.update(re.findall(r"^table inet (\w+) \{", text, re.M))

        def delete(name):
            if self.broken:
                raise HelperError("nft")
            tables.discard(name)

        self.broken = False
        self.replace(firewall, "load_ruleset", load)
        self.replace(firewall, "delete_table", delete)
        self.replace(firewall, "check_ruleset", lambda _text: None)
        self.replace(firewall, "loaded_tables", lambda: set() if self.broken else set(tables))
        self.replace(firewall, "counters", lambda _name: {})
        self.replace(security, "selinux_mode", lambda: "enforcing")
        for step in ("zone", "units", "dns", "network", "radios", "usb", "automount", "isolated_network", "updates"):
            self.replace(security.Transition, step, lambda _self: None)
        return loaded

    def vpn(self, name, remote):
        self.file(f"/etc/NetworkManager/system-connections/{name}.nmconnection",
                  f"[connection]\nid={name}\nuuid={name}\ntype=vpn\npermissions=user:mallory:;\n[vpn]\nservice-type={firewall.OPENVPN_SERVICE}\nremote={remote}\n", 0o600)

    def test_a_program_cannot_open_the_killswitch_by_adding_a_vpn(self):
        loaded = self.nft()
        self.vpn("office", "198.51.100.7:1194:udp")
        self.assertEqual(security.verb_killswitch(["on"])["servers"], 1)
        self.vpn("added", "203.0.113.66:443:tcp")
        self.vpn("office", "198.51.100.7:1194:udp, 203.0.113.67:25:tcp")
        for event in (security.verb_network_event, security.verb_boot_late):
            answer = event([])
            self.assertIn("198.51.100.7 . udp . 1194", loaded[-1])
            self.assertNotIn("203.0.113", "".join(loaded))
            self.assertEqual(answer["state"]["killswitch_unapproved"], 2)
        self.vpn("office", "192.0.2.1:1:udp")
        security.verb_network_event([])
        self.vpn("office", "198.51.100.7:1194:udp")
        security.verb_network_event([])
        self.assertIn("198.51.100.7", loaded[-1], "an approved server that comes back is still approved")
        answer = security.verb_killswitch(["on"])
        self.assertIn("203.0.113.66 . tcp . 443", loaded[-1], "the administrator accepts it")
        self.assertNotIn("killswitch_unapproved", answer["state"])

    def test_a_program_cannot_open_the_outbound_policy_by_adding_a_vpn(self):
        loaded = self.nft()
        self.file(security.OPTIONS, "LOCKDOWN_ALLOW_VPN=yes\n")
        self.replace(firewall, "resolve", lambda host: {"vpn.example": ["198.51.100.9"]}.get(host, [host]))
        self.vpn("office", "198.51.100.7:4443:tcp vpn.example:4444:udp")
        for profile in ("secure-network", "lockdown"):
            security.verb_apply_stricter([profile])
            before = loaded[-1]
            self.assertIn("4443", before)
            self.vpn("added", "203.0.113.66:25:tcp")
            answer = security.verb_apply_stricter([profile])
            self.assertEqual(loaded[-1], before)
            self.assertIn("203.0.113.66 25/tcp", "".join(answer["notes"]))
            (self.root / "etc/NetworkManager/system-connections/added.nmconnection").unlink()
        self.assertIn("ip daddr 198.51.100.9 udp dport 4444 accept", before)
        self.assertIn("vpn.example", (self.root / security.PINNED_NAMES.lstrip("/")).read_text(), "lockdown has no DNS: the name is pinned")
        self.vpn("added", "203.0.113.66:25:tcp")
        security.verb_apply_any(["secure-network"])
        self.assertIn("tcp dport 25 accept", loaded[-1], "an administrator changed the profile")
        security.verb_apply_any(["daily"])
        self.assertFalse((self.root / security.EGRESS_STATE.lstrip("/")).exists() or (self.root / security.PINNED_NAMES.lstrip("/")).exists())

    def test_the_owner_can_leave_without_nft(self):
        self.nft()
        self.vpn("office", "198.51.100.7:1194:udp")
        security.verb_apply_stricter(["lockdown"])
        security.verb_killswitch(["on"])
        self.broken = True
        closed = self.file(security.NM_CLOSED)
        answer = security.verb_killswitch(["off"])
        self.assertTrue(answer["warnings"])
        self.assertFalse(security.killswitch_wanted() or (self.root / security.KILLSWITCH_RULES.lstrip("/")).exists())
        self.assertTrue(closed.exists(), "lockdown still wants its rules")
        self.assertTrue(security.verb_apply_any(["daily"])["warnings"])
        self.assertFalse(closed.exists() or (self.root / security.EGRESS_RULES.lstrip("/")).exists())

    def test_a_table_that_nft_still_shows_is_a_failure(self):
        self.replace(firewall, "delete_table", mock.Mock(side_effect=HelperError("nft")))
        self.replace(firewall, "loaded_tables", lambda: {firewall.KILLSWITCH})
        security.write_conf(killswitch=True)
        with self.assertRaises(HelperError):
            security.verb_killswitch(["off"])
        self.assertTrue(security.killswitch_wanted())

    def test_a_rewritten_configuration_does_not_forget_the_killswitch(self):
        self.file(security.CONF, "PROFILE=daily\n")
        self.assertFalse(security.killswitch_wanted())
        self.file(security.KILLSWITCH_RULES, "x")
        self.assertTrue(security.killswitch_wanted(), "the early loader loads this file")
        security.write_conf(killswitch=False)
        self.assertFalse(security.killswitch_wanted())

    def test_updates_turned_off_by_the_owner_stay_off(self):
        calls = []
        self.replace(security, "ok", lambda argv, **_options: calls.append(argv) or False)
        transition = security.Transition("daily")
        transition.updates()
        self.assertEqual(([argv[1] for argv in calls], len(transition.notes)), (["is-enabled"], 1))

    def test_a_restored_snapshot_never_relaxes(self):
        def state(root, profile, killswitch, server):
            (root / "etc/noctis/egress.d").mkdir(parents=True, exist_ok=True)
            (root / "var/lib/noctis/nft").mkdir(parents=True, exist_ok=True)
            (root / "etc/noctis/security.conf").write_text(security.conf_text(profile, killswitch))
            (root / f"etc/noctis/egress.d/{server}.conf").write_text("tcp 1\n")
            (root / "var/lib/noctis/security-applied.json").write_text(json.dumps({"profile": profile}))
            (root / "var/lib/noctis/security-baseline.json").write_text(json.dumps({"units": {server: {"active": True}}}))
            if profile != "daily":
                (root / "var/lib/noctis/nft/egress.nft").write_text(server)
            if killswitch:
                (root / "var/lib/noctis/nft/killswitch.nft").write_text(server)

        for number, (now, old, expected, carried) in enumerate((
            (("lockdown", True), ("daily", False), ("lockdown", True), True), (("secure-network", False), ("secure-network", False), ("secure-network", False), True),
            (("daily", False), ("lockdown", True), ("lockdown", True), False), (("daily", False), ("daily", False), ("daily", False), False),
            (("secure-network", True), ("lockdown", False), ("lockdown", True), False),
        )):
            with self.subTest(now=now, old=old), tempfile.TemporaryDirectory() as place, mock.patch.object(core, "ROOT", f"{self.root}/{number}"):
                live, restored = Path(core.ROOT), Path(place)
                state(live, *now, "new")
                state(restored, *old, "old")
                notes = security.carry_over(restored)
                self.assertEqual((security.current_profile(restored), security.killswitch_wanted(restored)), expected)
                self.assertEqual(len(notes), sum(before != after for before, after in ((now[0], old[0]), (now[1], old[1]))))
                self.assertEqual((restored / "var/lib/noctis/security-applied.json").exists(), not carried, "the whole profile is applied at the next start")
                self.assertEqual({item.stem for item in (restored / "etc/noctis/egress.d").iterdir()}, {"new" if carried else "old"})
                units = json.loads((restored / "var/lib/noctis/security-baseline.json").read_text())["units"]
                self.assertEqual(set(units), {"new", "old"} if carried else {"old"})
                for name, wanted in (("egress", expected[0] != "daily"), ("killswitch", expected[1])):
                    self.assertEqual((restored / f"var/lib/noctis/nft/{name}.nft").exists(), wanted)
                self.assertEqual(security.current_profile(), now[0], "the running system is not modified")

    @unittest.skipUnless(os.geteuid() == 0 and shutil.which("unshare"), "needs root and unshare")
    def test_the_early_loader_closes_the_network_of_lockdown(self):
        """The real script, with an nft that fails, in a private mount namespace."""
        for text, rules, code, closed in (
            ("PROFILE=lockdown\n", "x", 1, True), ("PROFILE=lockdown\n", "", 1, True), ("garbage\n", "x", 1, True), ("PROFILE=lockdown\n", "x", 0, False),
            ("PROFILE=lockdown\n", "", 0, True), ("PROFILE='secure-network'\n", "x", 1, False), ("PROFILE=daily\nKILLSWITCH=on\n", "", 1, True),
            ("PROFILE=daily\nKILLSWITCH=off\n", "", 1, False), (None, "", 1, False),
        ):
            with self.subTest(text=text, rules=rules, nft=code), tempfile.TemporaryDirectory() as place:
                for name in ("conf", "state/nft", "run"):
                    Path(place, name).mkdir(parents=True)
                if text is not None:
                    Path(place, "conf/security.conf").write_text(text)
                if rules:
                    Path(place, "state/nft/egress.nft").write_text(rules)
                nft = Path(place, "nft")
                nft.write_text(f"#!/usr/bin/bash\nexit {code}\n")
                nft.chmod(0o755)
                script = (
                    'set -e; mkdir -p /etc/noctis /var/lib/noctis /run/NetworkManager\n'
                    'mount --bind "$1/conf" /etc/noctis; mount --bind "$1/state" /var/lib/noctis; mount --bind "$1/run" /run/NetworkManager\n'
                    'mount --bind "$1/nft" "$(readlink -f /usr/sbin/nft)"; bash "$2" || true\n'
                )
                subprocess.run(["unshare", "--mount", "bash", "-c", script, "x", place, str(HELPER / "noctis-firewall-load")], check=True, capture_output=True)
                self.assertEqual(Path(place, "run/conf.d/99-noctis-closed.conf").exists(), closed)

    def test_killswitch_without_vpn_is_refused(self):
        self.replace(firewall, "load_ruleset", mock.Mock(side_effect=AssertionError("must not be reached")))
        with self.assertRaises(HelperError):
            security.verb_killswitch(["on"])
        self.assertFalse(security.killswitch_wanted())

    def test_a_cut_from_another_boot_is_over(self):
        self.file(security.KILL_STATE, json.dumps({"boot_id": "other"}))
        self.assertIsNone(security.kill_state())
        self.file(security.KILL_STATE, json.dumps({"boot_id": security.boot_id()}))
        self.assertIsNotNone(security.kill_state())


class Usb(Sandbox):
    POLICY = (
        'allow id 1d6b:0002 serial "x" name "xHCI" with-interface 09:00:00\n'
        'allow id 046d:c31c serial "" name "Keyboard" with-interface { 03:01:01 03:00:00 }\n'
    )

    def device(self, node, identity, interface, authorized="1"):
        vendor, product = identity.split(":")
        base = f"{security.USB_SYSFS}/{node}"
        self.file(f"{base}/idVendor", vendor + "\n")
        self.file(f"{base}/idProduct", product + "\n")
        self.file(f"{base}/authorized", authorized + "\n")
        self.file(f"{base}/{node}:1.0/bInterfaceClass", interface + "\n")

    def policy(self, text, code=0):
        self.replace(security, "run", lambda *_args, **_options: finished(code=code, out=text))
        return security.usb_policy()

    def test_policy(self):
        self.assertIsNone(self.policy(self.POLICY), "no USB controller")
        self.device("1-1", "046d:c31c", "03")
        self.assertIn("046d:c31c", self.policy(self.POLICY))
        self.assertIn("allowed-matches", self.policy(self.POLICY), "the only keyboard is on USB")
        self.file("/proc/bus/input/devices", "I: Bus=0011\nP: Phys=isa0060/serio0/input0\nH: Handlers=sysrq kbd event3 \n\n")
        self.assertNotIn("allowed-matches", self.policy(self.POLICY), "laptops have an internal keyboard")

    def test_policy_that_would_lock_the_owner_out(self):
        self.device("1-1", "046d:c31c", "03")
        self.device("1-2", "046d:c077", "03")
        for text, code in ((self.POLICY, 0), ("", 0), (self.POLICY, 1)):
            with self.subTest(code=code), self.assertRaises(HelperError):
                self.policy(text, code)

    def test_blocked_devices_come_back(self):
        self.device("1-1", "046d:c31c", "03", authorized="0")
        self.assertEqual(security.blocked_input_devices(), ["046d:c31c"])
        security.authorize_all_usb()
        self.assertEqual(security.blocked_input_devices(), [])


# ----------------------------------------------------------------------------------- system


class Pending(Sandbox):
    def test_nothing_changes_between_a_restoration_and_the_restart(self):
        self.replace(system, "root_filesystem", lambda: ["btrfs", "/root.noctis-before-20260101T000000Z", "/dev/x"])
        for verb, arguments in ((system.verb_update_apply, []), (system.verb_update_apply, ["--offline"]), (system.verb_boot_menu, ["--timeout", "3"]),
                                (modules.verb_install, ["essai"]), (modules.verb_remove, ["essai"]), (system.verb_snapshot_create, ["x"])):
            with self.subTest(verb.__name__), self.assertRaisesRegex(HelperError, "attend le redémarrage"):
                verb(arguments)

    def test_the_dnf_guard(self):
        script = ROOTFS / "usr/lib/noctis/dnf-snapshot"
        action = (ROOTFS / "etc/dnf/libdnf5-plugins/actions.d/50-noctis-snapshot.actions").read_text("utf-8")
        self.assertRegex(action, r"(?m)^pre_transaction:::enabled=host-only raise_error=1:/usr/lib/noctis/dnf-snapshot guard$")
        fake = self.file("/bin/findmnt", '#!/usr/bin/bash\necho "$SUBVOLUME"\n', 0o755)
        for subvolume, refused in (("/root", False), ("", False), ("/root.noctis-before-20260101T000000Z", True)):
            found = subprocess.run(["bash", script, "guard"], env={"PATH": f"{fake.parent}:/usr/bin", "SUBVOLUME": subvolume}, capture_output=True, text=True, check=False)
            self.assertEqual((found.returncode, found.stdout.startswith("error=Une restauration"), bool(found.stdout)), (0, refused, refused))

    def test_a_closed_terminal_does_not_stop_the_helper(self):
        before = signal.getsignal(signal.SIGHUP), signal.getsignal(signal.SIGINT)
        with system.exclusive():
            os.kill(os.getpid(), signal.SIGHUP)
            os.kill(os.getpid(), signal.SIGINT)
            inherited = subprocess.run(["grep", "SigIgn", "/proc/self/status"], capture_output=True, text=True, check=True).stdout
        self.assertEqual((signal.getsignal(signal.SIGHUP), signal.getsignal(signal.SIGINT)), before)
        self.assertEqual(int(inherited.split()[1], 16) & 0b11, 0, "the programs it starts keep the usual behaviour")


class Boot(Sandbox):
    DEFAULTS = 'GRUB_TIMEOUT=5\nGRUB_CMDLINE_LINUX="rhgb quiet"\n#GRUB_SAVEDEFAULT=true\nGRUB_DEFAULT=saved\n'
    WINDOWS = "menuentry 'Windows Boot Manager (on /dev/nvme0n1p1)' --class windows --class os $menuentry_id_option 'osprober-efi-1234-ABCD' {\n"
    LINUX = "insmod blscfg\nblscfg\n"

    def setUp(self):
        super().setUp()
        self.defaults = self.file(system.GRUB_DEFAULTS, self.DEFAULTS)
        self.live = self.file(system.GRUB_CFG, "live\n")
        self.menu, self.failing, self.calls = self.LINUX, None, []
        self.replace(system, "run", self.program)
        self.replace(system, "ok", lambda argv, **_options: self.calls.append(argv) or True)

    def program(self, argv, **_options):
        self.calls.append(argv)
        if argv[0] == self.failing:
            raise HelperError(argv[0])
        if argv[0] == "grub2-mkconfig":
            Path(argv[2]).write_text(self.menu)
        return finished()

    def assert_untouched(self):
        self.assertEqual((self.defaults.read_text(), self.live.read_text()), (self.DEFAULTS, "live\n"))
        self.assertEqual([item.name for item in self.live.parent.iterdir()], ["grub.cfg"])

    def test_menu(self):
        answer = system.verb_boot_menu(["--timeout", "8", "--default", "saved"])
        self.assertEqual(answer, {"menu": {"timeout": 8, "default": "saved"}})
        text = self.defaults.read_text()
        self.assertIn('GRUB_CMDLINE_LINUX="rhgb quiet"\n', text)
        self.assertEqual(text.count("GRUB_TIMEOUT="), 1)
        self.assertEqual(text.count("GRUB_SAVEDEFAULT="), 1)
        self.assertEqual(self.live.read_text(), self.LINUX)
        self.assertEqual((self.live.with_name("grub.cfg.noctis-previous").read_text(), Path(f"{self.defaults}.noctis-previous").read_text()), ("live\n", self.DEFAULTS))
        self.assertEqual(stat.S_IMODE(self.live.stat().st_mode), 0o600)
        self.assertEqual(system.verb_boot_menu(["--default", "fedora"])["menu"], {"timeout": 8, "default": "fedora"})

    def test_windows(self):
        with self.assertRaisesRegex(HelperError, "Windows"):
            system.verb_boot_menu(["--default", "windows"])
        self.assert_untouched()
        self.menu += self.WINDOWS
        self.assertEqual(system.verb_boot_menu(["--default", "windows"])["menu"]["default"], "windows")
        self.assertIn("GRUB_DEFAULT=osprober-efi-1234-ABCD\n", self.defaults.read_text())
        self.assertIn("GRUB_DISABLE_OS_PROBER=false\n", self.defaults.read_text())

    def test_failures_leave_the_menu_alone(self):
        for failing in ("grub2-mkconfig", "grub2-script-check"):
            self.failing = failing
            with self.subTest(failing), self.assertRaises(HelperError):
                system.verb_boot_menu(["--timeout", "8"])
            self.assert_untouched()
        self.failing, self.menu = None, "set timeout=5\n"
        with self.assertRaisesRegex(HelperError, "aucun système"):
            system.verb_boot_menu(["--timeout", "8"])
        self.assert_untouched()

    def test_mode_failure_restores_the_animation(self):
        kernel = "7.3.9-300.fc45.x86_64"
        conf = self.file(system.PLYMOUTH_CONF, "[Daemon]\nTheme=noctis-cinematic\n")
        image = self.file(f"/boot/initramfs-{kernel}.img", "old", 0o600)
        self.file(f"/boot/vmlinuz-{kernel}")
        self.file(f"/usr/lib/modules/{kernel}/modules.dep")
        for theme in ("noctis-cinematic", "noctis-minimal"):
            self.file(f"/usr/share/plymouth/themes/{theme}/{theme}.plymouth")
        self.replace(system, "tool", lambda name: f"/usr/bin/{name}")
        content = [f"lib/modules/{kernel}/x usr/share/plymouth/themes/noctis-minimal/x"]
        self.replace(system, "output", lambda *_args, **_options: content[0])

        def program(argv, **_options):
            if argv[0] == "plymouth-set-default-theme":
                conf.write_text(f"[Daemon]\nTheme={argv[1]}\n")
            if argv[0] == "dracut":
                Path(argv[3]).write_text("new")
            return self.program(argv)

        self.replace(system, "run", program)
        self.replace(core, "progress", lambda _message: None)
        for failing, listing in (("dracut", content[0]), (None, "usr/lib/modules"), (None, f"lib/modules/{kernel}/ without theme")):
            self.failing, content[0] = failing, listing
            with self.subTest(failing or listing), self.assertRaises(HelperError):
                system.verb_boot_mode(["performance"])
            self.assertEqual((conf.read_text(), image.read_text()), ("[Daemon]\nTheme=noctis-cinematic\n", "old"))
            self.assertEqual(sorted(item.name for item in image.parent.iterdir()), ["grub2", image.name, f"vmlinuz-{kernel}"])
            self.assert_untouched()
        self.failing, content[0] = None, f"lib/modules/{kernel}/x plymouth/themes/noctis-minimal/x"
        answer = system.verb_boot_mode(["performance"])
        self.assertEqual((answer["kernels"], answer["menu"]["timeout"], image.read_text(), stat.S_IMODE(image.stat().st_mode)), ([kernel], 2, "new", 0o600))

    def test_kernel_order(self):
        names = ["7.3.9-300.fc45.x86_64", "7.3.10-200.fc45.x86_64", "7.2.99-300.fc45.x86_64"]
        self.assertEqual(sorted(names, key=system.version_key, reverse=True), [names[1], names[0], names[2]])

    def test_same_values_as_the_installer(self):
        text = (REPOSITORY / "installer/target/boot.sh").read_text()
        match = re.search(r"GRUB_TIMEOUT .*performance \]\] && echo (\d+) \|\| echo (\d+)", text)
        self.assertEqual((int(match[1]), int(match[2])), (system.BOOT_MODES["performance"]["timeout"], system.BOOT_MODES["cinematic"]["timeout"]))


class Branding(Sandbox):
    SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#fff"/></svg>'

    def test_names(self):
        self.assertEqual(branding.valid_name(" Café Noir & fils "), "Café Noir & fils")
        for name in ("", "a" * 41, 'x"y', "$(id)", "`id`", "a\nb", "-x", "<b>", "a\\b", "{x}"):
            with self.subTest(name), self.assertRaises(UsageError):
                branding.valid_name(name)

    def test_drawings(self):
        self.assertEqual(branding.valid_svg(self.SVG), self.SVG)
        for inner in (
            b"<script/>", b'<a onload="x"/>', b'<image href="file:///etc/shadow"/>', b'<image xlink:href="http://x" xmlns:xlink="http://www.w3.org/1999/xlink"/>',
            b"<style>@import 'x';</style>", b'<rect fill="url(http://x)"/>', b"<style>a{fill:url( 'file:///x')}</style>", b"<foreignObject/>",
        ):
            with self.subTest(inner), self.assertRaises(HelperError):
                branding.valid_svg(self.SVG.replace(b"<circle", inner + b"<circle"))
        for data in (b"", b"<svg/>", b"not xml", b'<!DOCTYPE svg [<!ENTITY a "b">]>' + self.SVG, b"x" * (branding.MAX_LOGO + 1)):
            with self.subTest(data[:20]), self.assertRaises(HelperError):
                branding.valid_svg(data)
        for shipped in ("noctis-mark.svg", "logo/noctis-mark-light.svg"):
            branding.valid_svg((REPOSITORY / "branding" / shipped).read_bytes())

    def test_grub_label(self):
        theme = (REPOSITORY / "boot/grub/noctis/theme.txt").read_text("utf-8")
        changed = branding.replace_label(theme, r"Nuit \1 & jour")
        different = [pair for pair in zip(theme.splitlines(), changed.splitlines(), strict=True) if pair[0] != pair[1]]
        self.assertEqual(different, [('  text = "Noctis"', '  text = "Nuit \\1 & jour"')])

    def test_rendering(self):
        if os.geteuid() != 0 or not (Path("/usr/bin/rsvg-convert").exists() or Path("/usr/bin/magick").exists()):
            self.skipTest("needs root and an SVG renderer")
        real = core.tool
        for program in ("rsvg-convert", "magick"):
            if real(program):
                self.replace(branding, "tool", lambda name, program=program: real(name) if name == program else None)
                with self.subTest(program):
                    self.assertEqual(branding.png_size(branding.render(self.SVG, 96)), (96, 96))


# ---------------------------------------------------------------------------------- modules


class Catalogue(Sandbox):
    REPO = {
        "id": "essai", "name": "Essai", "baseurl": "https://example.org/$releasever/$basearch", "fingerprints": ["A" * 40], "repo_gpgcheck": True,
        "gpgkey": "file:///usr/share/noctis/keys/modules/essai.asc", "includepkgs": ["essai*"],
    }

    def module(self, **values):
        data = {"schema": 1, "id": "essai", "name": "Essai", "kind": "dnf", "packages": ["essai"], **values}
        self.file(f"{modules.CATALOGUE}/essai.json", json.dumps(data))
        return modules.load_module("essai")

    def test_accepted(self):
        self.module()
        self.module(kind="repo+dnf", repo=self.REPO, extra_repos=[{**self.REPO, "id": "autre"}], swap=[{"remove": "a", "install": "b"}])
        archive = {"kind": "archive", "url": "https://example.org/x-1.zip", "sha256": "0" * 64}
        self.module(**archive, format="zip", install_dir="/opt/noctis/essai", exec="bin/essai", packages=[])
        self.module(**archive, format="rpm", signed=False, extra_files=[{"url": "https://example.org/y.rpm", "sha256": "1" * 64}])

    def test_refused(self):
        archive = {"kind": "archive", "url": "https://example.org/x.zip", "sha256": "0" * 64, "format": "zip", "install_dir": "/opt/noctis/x", "exec": "x"}
        repo = {"kind": "repo+dnf"}
        for values in (
            {"schema": 2}, {"id": "autre"}, {"kind": "shell"}, {"kind": "flatpak"}, {"packages": []}, {"packages": ["--nogpgcheck"]}, {"packages": ["a b"]},
            {"packages": ["/etc/passwd"]}, {"packages": ["https://x/y.rpm"]}, {"packages": "x"},
            repo, {**repo, "repo": {**self.REPO, "id": "fedora"}}, {**repo, "repo": {**self.REPO, "fingerprints": []}},
            {**repo, "repo": {**self.REPO, "baseurl": "http://example.org/"}}, {**repo, "repo": {**self.REPO, "baseurl": "https://x/\ngpgcheck=0"}},
            {**repo, "repo": {**self.REPO, "name": "x\ngpgcheck=0"}}, {**repo, "repo": {**self.REPO, "gpgkey": "https://example.org/key"}},
            {**repo, "repo": {**self.REPO, "gpgkey": "file:///usr/share/noctis/keys/modules/../../x.asc"}}, {**repo, "repo": self.REPO, "swap": [{"remove": "-x", "install": "b"}]},
            {**archive, "sha256": "x"}, {**archive, "url": "http://example.org/x.zip"}, {**archive, "url": "https://user@example.org/x"}, {**archive, "format": "tar"},
            {**archive, "requires": ["-x"]}, {**archive, "requires": "x"}, {**archive, "install_dir": "/opt/noctis/../x"}, {**archive, "install_dir": "/usr"}, {**archive, "exec": "../x"}, {**archive, "extra_files": [{"url": "x"}]},
        ):
            with self.subTest(values), self.assertRaises(HelperError):
                self.module(**values)

    def test_the_shipped_catalogue_is_accepted(self):
        for source in sorted((REPOSITORY / "modules").glob("*.json")):
            data = json.loads(source.read_text("utf-8"))
            if data.get("kind") in ("dnf", "repo+dnf", "archive"):
                self.file(f"{modules.CATALOGUE}/{source.name}", json.dumps(data))
                with self.subTest(source.name):
                    modules.load_module(source.stem)

    def test_repository_file(self):
        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(modules.render_repo(self.REPO))
        section = parser["essai"]
        self.assertEqual((section["gpgcheck"], section["repo_gpgcheck"], section["gpgkey"], section["includepkgs"]), ("1", "1", self.REPO["gpgkey"], "essai*"))

    @unittest.skipUnless(Path("/usr/bin/gpg").exists(), "needs gpg")
    def test_key_fingerprint(self):
        source = REPOSITORY / "installer/keys/copr-sdegler-hyprland.asc"
        pinned = "64BBBF013D1CA5E4BE5B0552C043104207862204"
        self.assertEqual(modules.key_fingerprints(source), {pinned})
        self.file("/usr/share/noctis/keys/modules/essai.asc", source.read_bytes())
        modules.check_key({**self.REPO, "fingerprints": [pinned]})
        for wrong in (["A" * 40], [pinned, "A" * 40]):
            with self.subTest(wrong), self.assertRaises(HelperError):
                modules.check_key({**self.REPO, "fingerprints": wrong})

    def archive(self, *entries):
        target = self.root / "x.zip"
        with zipfile.ZipFile(target, "w") as bundle:
            for name, mode in entries:
                item = zipfile.ZipInfo(name)
                item.external_attr = mode << 16
                bundle.writestr(item, b"content")
        destination = self.root / "out"
        shutil.rmtree(destination, ignore_errors=True)
        destination.mkdir()
        modules.extract_zip(target, destination)
        return {str(item.relative_to(destination)): stat.S_IMODE(item.stat().st_mode) for item in destination.rglob("*") if item.is_file()}

    def test_archives(self):
        found = self.archive(("app-1/", 0o40755), ("app-1/bin/app", 0o104755), ("app-1/data.txt", 0o100666), ("README", 0o100644))
        self.assertEqual(found, {"bin/app": 0o755, "data.txt": 0o644}, "no setuid bit, nothing writable by others, first component dropped")
        for entry in (("app/../../x", 0o100644), ("/etc/x", 0o100644), ("app/link", 0o120777), ("app\\..\\x", 0o100644), ("app/fifo", 0o010644), ("app/a\nb", 0o100644)):
            with self.subTest(entry), self.assertRaises(HelperError):
                self.archive(entry)

    def test_wrong_hash_is_refused(self):
        def curl(argv, stdout, **options):
            self.assertEqual((options["user"], options["extra_groups"]), ("nobody", []))
            self.assertIn("=https", argv)
            stdout.write(b"other content")
            stdout.flush()
            return finished(argv, err=b"")

        self.replace(modules.subprocess, "run", curl)
        with self.assertRaisesRegex(HelperError, "SHA-256"):
            modules.download("https://example.org/x", "0" * 64, self.root / "x")

    def test_a_failing_scriptlet_is_not_a_failed_installation(self):
        installed = set()
        failure = HelperError("DNF", detail="Transaction failed: Rpm transaction failed.")
        self.replace(modules, "is_installed", lambda name: name in installed)
        self.replace(modules, "dnf", mock.Mock(side_effect=failure))
        with self.assertRaises(HelperError):
            modules.install_packages(["a", "b"])

        def scriptlet(*_args, **_options):
            installed.update("ab")
            raise failure

        self.replace(modules, "dnf", scriptlet)
        self.assertEqual(len(modules.install_packages(["a", "b"])), 1)
        with self.assertRaises(HelperError):
            modules.install_packages(["a", "b"])

    def test_an_interrupted_installation_can_be_undone_or_resumed(self):
        installed, key = {"shared"}, "A" * 40
        trusted = set()
        self.replace(modules, "is_installed", lambda name: name in installed)
        self.replace(modules, "check_key", lambda _repo: None)
        self.replace(modules, "trusted_keys", lambda: set(trusted))
        self.module(kind="repo+dnf", repo=self.REPO, packages=["essai", "shared"])

        def killed(*_args, **_options):
            installed.add("essai")
            trusted.add(key)
            raise KeyboardInterrupt

        self.replace(modules, "dnf", killed)
        with self.assertRaises(KeyboardInterrupt):
            modules.verb_install(["essai"])
        record = modules.records()["essai"]
        self.assertEqual((record["added"], record["repos"], record["keys"]), (["essai"], ["essai"], [key]))
        modules.dnf = lambda *_args, **_options: finished()
        self.assertEqual(modules.verb_install(["essai"])["added"], ["essai"], "a second installation does not take the package for the owner's")
        self.assertEqual(modules.records()["essai"]["keys"], [key])

    def test_a_refused_installation_leaves_no_record(self):
        self.replace(modules, "is_installed", lambda _name: False)
        self.replace(modules, "dnf", mock.Mock(side_effect=HelperError("DNF", detail="x")))
        self.module()
        with self.assertRaises(HelperError):
            modules.verb_install(["essai"])
        self.assertEqual(modules.records(), {})

    def test_removal_only_touches_what_the_module_added(self):
        removed, keys = [], []
        self.replace(modules, "ok", lambda argv, **_options: keys.append(argv[2]) or True if argv[0] == "rpmkeys" else True)
        self.replace(modules, "run", lambda *_args, **_options: finished())
        self.replace(modules, "dnf", lambda *args, **_options: removed.append(args) or finished())
        self.file(modules.RECORD, json.dumps({"essai": {"packages": ["a", "b"], "added": ["b"], "repos": ["r1", "r2"], "keys": ["A" * 40, "B" * 40]},
                                             "autre": {"repos": ["r2"], "added": [], "keys": ["B" * 40]}}))
        for repo in ("r1", "r2"):
            self.file(str(modules.repo_file(repo)).removeprefix(core.ROOT))
        self.assertEqual(modules.verb_remove(["essai"])["removed"], ["b"])
        self.assertEqual((removed, list(modules.records())), ([("remove", "b")], ["autre"]))
        self.assertEqual((modules.repo_file("r1").exists(), modules.repo_file("r2").exists()), (False, True), "a shared repository stays")
        self.assertEqual(keys, ["a" * 40], "the key of a removed repository is no longer trusted, a shared one stays")
        with self.assertRaises(HelperError):
            modules.verb_remove(["essai"])


class Units(unittest.TestCase):
    def test_the_path_unit_does_not_wait_for_a_service(self):
        """It starts before basic.target: waiting for a service is a cycle, and systemd then drops a
        random job of the boot."""
        text = (ROOTFS / "usr/lib/systemd/system/noctis-killswitch.path").read_text()
        self.assertIsNone(re.search(r"^After=.*\.service", text, re.M))

    def test_templates_are_valid_options(self):
        text = (PROFILES / "templates/security-options.conf").read_text("utf-8")
        with tempfile.NamedTemporaryFile("w", suffix=".conf", encoding="utf-8") as handle:
            handle.write(re.sub(r"^#([A-Z_]+)=no$", r"\1=yes", text, flags=re.M))
            handle.flush()
            with mock.patch.object(security, "OPTIONS", handle.name), mock.patch.object(core, "require_trusted"):
                self.assertEqual(set(security.options().values()), {True}, "an option of the template is not read by the helper")

    def test_examples_of_the_templates_are_valid(self):
        for name in ("egress.txt", "lockdown.txt"):
            lines = re.findall(r"^    ((?:tcp|udp|icmp|any) .*)$", (PROFILES / "templates" / name).read_text("utf-8"), re.M)
            self.assertTrue(lines)
            for line in lines:
                with self.subTest(line):
                    firewall.parse_allow_rule(re.sub(r"\s*#.*", "", line))


if __name__ == "__main__":
    unittest.main(verbosity=2)
