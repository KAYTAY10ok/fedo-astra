"""The installed helper against real systemd, NetworkManager, firewalld and resolved.

Changes the machine it runs on: only for a disposable container or virtual machine that has the
payload installed. Run as root, with a reboot after each part except the last:

    NOCTIS_DISPOSABLE=1 python3 integration_test.py first
    NOCTIS_DISPOSABLE=1 python3 integration_test.py after-reboot
    NOCTIS_DISPOSABLE=1 python3 integration_test.py damage
    NOCTIS_DISPOSABLE=1 python3 integration_test.py after-damage
    NOCTIS_DISPOSABLE=1 python3 integration_test.py without-nft
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

LIBEXEC = Path("/usr/libexec/noctis")
STATE = Path("/run/noctis/security-state.json")
RULES = Path("/var/lib/noctis/nft")
NM_CLOSED = Path("/run/NetworkManager/conf.d/99-noctis-closed.conf")
failures = []


def sh(*argv, check=False):
    result = subprocess.run(argv, capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL)
    if check and result.returncode:
        sys.exit(f"{' '.join(argv)}: {result.stderr}")
    return result.stdout.strip()


def helper(group, *args):
    result = subprocess.run([str(LIBEXEC / f"noctis-helper-{group}"), *args], capture_output=True, text=True, check=False)
    lines = result.stdout.strip().splitlines()
    assert len(lines) == 1, f"one JSON line expected, got {result.stdout!r} {result.stderr!r}"
    return result.returncode, json.loads(lines[0])


def check(what, condition, detail=""):
    print(("ok    " if condition else "FAIL  ") + what + (f"  [{detail}]" if detail != "" else ""), flush=True)
    if not condition:
        failures.append(what)


def tables():
    return {item["table"]["name"] for item in json.loads(sh("nft", "-j", "list", "tables"))["nftables"] if "table" in item} - {"firewalld"}


def live():
    return json.loads(STATE.read_text())


def facts():
    """Everything a profile may change. The same facts must come back when leaving lockdown."""
    files = {}
    for top in ("/etc/systemd", "/etc/NetworkManager", "/etc/polkit-1", "/etc/xdg", "/etc/dconf", "/etc/usbguard", "/etc/firewalld"):
        for item in sorted(Path(top).rglob("*")):
            if item.is_symlink():
                files[str(item)] = os.readlink(item)
            # dconf rewrites its compiled database, firewalld its backup copies.
            elif item.is_file() and item.suffix != ".old" and item.parent != Path("/etc/dconf/db"):
                files[str(item)] = hashlib.sha256(item.read_bytes()).hexdigest()
    units = ("cups.socket", "cups.path", "cups.service", "sshd.service", "avahi-daemon.service", "avahi-daemon.socket", "bluetooth.service",
             "ModemManager.service", "usbguard.service", "dnf5-automatic.timer", "systemd-resolved.service", "NetworkManager.service")
    return {
        "files": files,
        "units": {unit: (sh("systemctl", "is-enabled", unit), sh("systemctl", "is-active", unit)) for unit in units},
        "zone": sh("firewall-cmd", "--get-default-zone"),
        "networking": sh("nmcli", "networking"),
        "radio": sh("nmcli", "-t", "radio"),
        "rfkill": sh("rfkill", "--noheadings", "--output", "ID,SOFT"),
        "links": sh("nmcli", "-t", "-f", "DEVICE,STATE", "device"),
        "tables": sorted(tables()),
    }


def differences(before, after):
    found = []
    for key in before:
        if before[key] == after[key]:
            continue
        if isinstance(before[key], dict):
            names = set(before[key]) | set(after[key])
            found += [f"{key}:{name} {before[key].get(name)} -> {after[key].get(name)}" for name in sorted(names) if before[key].get(name) != after[key].get(name)]
        else:
            found.append(f"{key}: {before[key]} -> {after[key]}")
    return found


def address(device="dum0"):
    return "10.55.0.2" in sh("ip", "-4", "address", "show", "dev", device, "up")


def prepare():
    for name in ("cable", "Domicile", "Travail"):
        subprocess.run(["nmcli", "connection", "delete", name], capture_output=True, check=False)
    sh("nmcli", "connection", "add", "type", "dummy", "ifname", "dum0", "con-name", "cable", "ipv4.method", "manual",
       "ipv4.addresses", "10.55.0.2/24", "ipv4.gateway", "10.55.0.1", "ipv6.method", "manual", "ipv6.addresses", "fd55::2/64", check=True)
    sh("nmcli", "connection", "up", "cable", check=True)
    private, peer = sh("wg", "genkey"), sh("wg", "genkey")
    public = subprocess.run(["wg", "pubkey"], input=peer, capture_output=True, text=True, check=True).stdout.strip()
    for name, interface, endpoint in (("Domicile", "wg-home", "203.0.113.9:51820"), ("Travail", "wg-work", "vpn.noctis.test:4433")):
        target = Path(f"/etc/NetworkManager/system-connections/{name}.nmconnection")
        target.write_text(
            f"[connection]\nid={name}\ntype=wireguard\nautoconnect=false\ninterface-name={interface}\n\n[wireguard]\nprivate-key={private}\n\n"
            f"[wireguard-peer.{public}]\nendpoint={endpoint}\nallowed-ips=10.98.0.0/24;\n\n[ipv4]\nmethod=manual\naddress1=10.98.0.2/24\n\n[ipv6]\nmethod=disabled\n"
        )
        target.chmod(0o600)
    hosts = Path("/etc/hosts")
    if "vpn.noctis.test" not in hosts.read_text():
        hosts.write_text(hosts.read_text() + "198.51.100.23 vpn.noctis.test\n2001:db8::23 vpn.noctis.test\n")
    sh("nmcli", "connection", "reload", check=True)
    time.sleep(2)


def profiles():
    code, answer = helper("relax", "apply", "daily")
    check("daily applies", code == 0 and answer["ok"], answer.get("warnings"))
    before = facts()
    code, answer = helper("security", "apply", "secure-network")
    check("secure-network applies without relaxing rights", code == 0 and answer["profile"] == "secure-network", answer.get("warnings"))
    check("outbound policy loaded", tables() == {"noctis_egress"}, tables())
    check("state file follows", live()["profile"] == "secure-network" and live()["degraded"] == [])
    status = sh("resolvectl", "status").splitlines()[:6]
    check("LLMNR and mDNS are off in resolved", any("-LLMNR" in line and "-mDNS" in line for line in status), " ".join(status))
    configuration = sh("NetworkManager", "--print-config")
    check("NetworkManager uses a random Wi-Fi address", "wifi.cloned-mac-address=random" in configuration)
    again = facts()
    code, _ = helper("security", "apply", "secure-network")
    check("applying twice changes nothing", code == 0 and facts() == again, differences(again, facts()))

    code, answer = helper("security", "apply", "daily")
    check("the launcher without password refuses to relax", code == 3 and not answer["ok"], answer["error"])
    code, answer = helper("security", "apply", "lockdown")
    check("lockdown applies", code == 0, (answer.get("warnings"), answer.get("notes"), answer.get("error")))
    check("lockdown zone", sh("firewall-cmd", "--get-default-zone") == "noctis-lockdown")
    rules = sh("nft", "list", "table", "inet", "noctis_egress")
    check("lockdown opens no port by itself", "dport { 53" not in rules and "dport 443" not in rules and "hook input" in rules)
    check("printing is masked", sh("systemctl", "is-enabled", "cups.service") in ("masked", "not-found", ""))
    check("automount needs an administrator", Path("/etc/polkit-1/rules.d/49-noctis-lockdown.rules").exists())
    check("USBGuard state is coherent", live()["usbguard"] in ("on", "off"), answer.get("warnings"))
    code, answer = helper("security", "apply", "secure-network")
    check("leaving lockdown needs the other launcher", code == 3)
    code, answer = helper("relax", "apply", "lockdown")
    check("the relaxing launcher does not enter lockdown", code == 2)
    code, answer = helper("relax", "apply", "daily")
    check("back to daily", code == 0, answer.get("warnings"))
    time.sleep(1)
    check("the previous state is back, exactly", facts() == before, differences(before, facts()))

    code, _ = helper("security", "apply", "lockdown")
    Path("/etc/noctis/egress.d/faute.conf").write_text("tcp 443\ntcp http\n")
    code, answer = helper("relax", "apply", "secure-network")
    check("a wrong exception refuses the whole change", code == 1 and "ligne 2" in answer["error"], answer["error"])
    check("and lockdown stays in force", live()["profile"] == "lockdown" and "noctis_egress" in tables())
    Path("/etc/noctis/egress.d/faute.conf").unlink()
    helper("relax", "apply", "daily")


def killswitch():
    code, answer = helper("vpn", "killswitch", "on")
    check("kill switch on", code == 0, (answer.get("interfaces"), answer.get("servers"), answer.get("warnings"), answer.get("error")))
    rules = sh("nft", "list", "table", "inet", "noctis_killswitch")
    check("both servers are allowed, names resolved in IPv4 and IPv6",
          all(text in rules for text in ("203.0.113.9 . udp . 51820", "198.51.100.23 . udp . 4433", "2001:db8::23 . udp . 4433")))
    pinned = json.loads(Path("/etc/systemd/resolve/static.d/noctis-killswitch.rr").read_text())
    check("server names are pinned in resolved", {item["key"]["name"] for item in pinned} == {"vpn.noctis.test"})
    check("state shows the kill switch", live()["vpn"]["killswitch"] is True and live()["vpn"]["active"] is False)
    sh("nmcli", "connection", "up", "Domicile", check=True)
    time.sleep(2)
    check("state follows a VPN that connects (dispatcher)", live()["vpn"] == {"active": True, "killswitch": True, "name": "Domicile"}, live()["vpn"])

    source = Path("/etc/NetworkManager/system-connections/Travail.nmconnection")
    source.write_text(source.read_text().replace(":4433", ":4500"))
    source.chmod(0o600)
    time.sleep(3)
    rules = sh("nft", "list", "table", "inet", "noctis_killswitch")
    check("a server added later stays blocked (path unit)", ". udp . 4500" not in rules and live().get("killswitch_unapproved") == 1, live())
    code, _ = helper("vpn", "killswitch", "on")
    check("until an administrator turns the kill switch on again", code == 0 and "198.51.100.23 . udp . 4500" in sh("nft", "list", "table", "inet", "noctis_killswitch"))


def emergency():
    check("the cable is up before the cut", address())
    code, answer = helper("kill", "net-kill")
    check("net-kill reports a verified cut", code == 0 and answer["verified"] and answer["cut"],
          {key: answer.get(key) for key in ("verified", "remaining_interfaces", "remaining_radios", "warnings")})
    addresses = [link for link in json.loads(sh("ip", "-json", "address", "show", "up")) if link["ifname"] != "lo" and link.get("addr_info")]
    check("no interface except loopback has an address", not addresses, addresses)
    check("panic table loaded, NetworkManager off", "noctis_panic" in tables() and sh("nmcli", "networking") == "disabled")
    check("state shows the cut", live()["network_cut"] and live()["panic"])
    code, answer = helper("kill", "net-kill")
    check("a second cut is harmless", code == 0 and answer["verified"])
    code, answer = helper("restore", "net-restore")
    check("net-restore", code == 0 and answer["restored"], answer.get("warnings"))
    time.sleep(2)
    check("the cable is back", address() and "noctis_panic" not in tables() and sh("nmcli", "networking") == "enabled")
    check("the VPN that was connected is back", "Domicile" in sh("nmcli", "-t", "-f", "NAME", "connection", "show", "--active"))
    check("the kill switch stayed loaded", "noctis_killswitch" in tables())
    result = subprocess.run([str(LIBEXEC / "noctis-tty-net-kill")], capture_output=True, text=True, check=False)
    check("console script cuts", result.returncode == 0 and "Réseau coupé" in result.stdout and not address())


def concurrency():
    """Two helpers at once: both finish and the result is one of the two profiles, complete."""
    running = [subprocess.Popen([str(LIBEXEC / "noctis-helper-relax"), "apply", name], stdout=subprocess.PIPE, text=True) for name in ("daily", "secure-network")]
    answers = [json.loads(process.communicate()[0]) for process in running]
    check("concurrent changes are serialised", all(answer["ok"] for answer in answers) and live()["degraded"] == [])
    check("the profile and the rules agree", (live()["profile"] == "secure-network") == ("noctis_egress" in tables()))


def first():
    prepare()
    profiles()
    concurrency()
    helper("relax", "apply", "daily")
    killswitch()
    helper("security", "apply", "secure-network")
    emergency()
    print("now reboot without restoring the network")


def wait_boot():
    for _ in range(30):
        if sh("systemctl", "is-active", "noctis-security-late.service") not in ("activating", "inactive"):
            break
        time.sleep(1)
    time.sleep(2)


def boot_journal():
    return sh("journalctl", "--boot", "--output=cat", "--no-pager", "_SYSTEMD_UNIT=noctis-security.service", "+", "SYSLOG_IDENTIFIER=noctis-helper")


def after_reboot():
    wait_boot()
    check("boot units succeeded", sh("systemctl", "is-active", "noctis-security.service", "noctis-security-late.service") == "active\nactive")
    check("a reboot ends the cut", "noctis_panic" not in tables() and sh("nmcli", "networking") == "enabled" and not live()["network_cut"])
    check("the cable is back after the reboot", address())
    check("outbound policy and kill switch are back", {"noctis_egress", "noctis_killswitch"} <= tables(), tables())
    check("profile kept", live()["profile"] == "secure-network" and live()["vpn"]["killswitch"] and live()["degraded"] == [], live())

    def moment(unit, name):
        return int(sh("systemctl", "show", unit, "--property", name, "--value") or 0)

    rules, manager = moment("noctis-security.service", "ActiveEnterTimestampMonotonic"), moment("NetworkManager.service", "ExecMainStartTimestampMonotonic")
    check("filters were loaded before NetworkManager started", 0 < rules < manager, f"{(manager - rules) / 1000:.0f} ms")
    code, answer = helper("vpn", "killswitch", "off")
    check("kill switch off", code == 0 and "noctis_killswitch" not in tables() and not Path("/etc/systemd/resolve/static.d/noctis-killswitch.rr").exists())
    sh("systemctl", "stop", "firewalld.service")
    time.sleep(2)
    check("state shows that firewalld stopped", live()["firewall"] == "stopped")
    sh("systemctl", "start", "firewalld.service")
    time.sleep(2)
    check("state shows that firewalld is back", live()["firewall"] == "running")
    code, answer = helper("relax", "apply", "daily")
    check("daily", code == 0 and tables() == set(), answer.get("warnings"))


def damage():
    """Strict profile with one exception, kill switch on, then both saved rulesets cut in the middle."""
    prepare()
    Path("/etc/noctis/egress.d/essai.conf").write_text("tcp 2222\n")
    helper("security", "apply", "secure-network")
    code, answer = helper("vpn", "killswitch", "on")
    check("profile and kill switch are on", code == 0 and tables() == {"noctis_egress", "noctis_killswitch"}, answer.get("error", ""))
    for name in ("egress.nft", "killswitch.nft"):
        content = (RULES / name).read_text()
        (RULES / name).write_text(content[: len(content) // 2])
        refused = subprocess.run(["nft", "-c", "-f", str(RULES / name)], capture_output=True, check=False).returncode != 0
        check(f"{name} is damaged", refused)
    print("now reboot")


def after_damage():
    wait_boot()
    journal = boot_journal()
    check("the machine started", sh("systemctl", "is-active", "multi-user.target") == "active", sh("systemctl", "is-system-running"))
    check("early boot blocked everything instead of the damaged kill switch", "kill switch ruleset unusable: blocking all traffic" in journal)
    check("early boot loaded the built-in outbound policy", "loaded instead: built-in restricted outbound policy" in journal)
    check("nothing is degraded", tables() == {"noctis_egress", "noctis_killswitch"} and live()["degraded"] == [], live())
    check("the exception of the owner is back", "2222" in sh("nft", "list", "table", "inet", "noctis_egress"))
    check("the VPN servers are allowed again", "203.0.113.9 . udp . 51820" in sh("nft", "list", "table", "inet", "noctis_killswitch"))
    repaired = [subprocess.run(["nft", "-c", "-f", str(RULES / name)], capture_output=True, check=False).returncode for name in ("egress.nft", "killswitch.nft")]
    check("both files were written again", repaired == [0, 0])
    check("NetworkManager runs the cable", address() and not NM_CLOSED.exists())
    nft = Path(shutil.which("nft"))
    nft.rename(nft.with_name("nft.away"))
    print("nft is now missing, reboot")


def without_nft():
    wait_boot()
    check("the machine started without nft", sh("systemctl", "is-active", "multi-user.target") == "active", sh("systemctl", "is-system-running"))
    check("NetworkManager leaves every device alone", NM_CLOSED.exists() and not address(), sh("nmcli", "-t", "-f", "DEVICE,STATE", "device"))
    check("the state says which rules are missing", live()["degraded"] == ["noctis_egress", "noctis_killswitch"] and not live()["vpn"]["killswitch"], live())
    away = next(Path(item) / "nft.away" for item in ("/usr/bin", "/usr/sbin") if (Path(item) / "nft.away").exists())
    away.rename(away.with_name("nft"))
    code, answer = helper("vpn", "killswitch", "on")
    time.sleep(2)
    check("once nft is back, the kill switch reopens the devices", code == 0 and address() and not NM_CLOSED.exists() and "noctis_killswitch" in tables(), answer.get("error", ""))
    helper("vpn", "killswitch", "off")
    Path("/etc/noctis/egress.d/essai.conf").unlink()
    code, answer = helper("relax", "apply", "daily")
    check("daily", code == 0 and tables() == set(), answer.get("warnings"))


if __name__ == "__main__":
    if os.environ.get("NOCTIS_DISPOSABLE") != "1" or os.geteuid() != 0 or len(sys.argv) != 2:
        sys.exit(__doc__)
    {"first": first, "after-reboot": after_reboot, "damage": damage, "after-damage": after_damage, "without-nft": without_nft}[sys.argv[1]]()
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)
