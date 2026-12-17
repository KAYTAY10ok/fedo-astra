"""Security profiles, VPN kill switch, emergency network cut and the state file of the indicators.

Reversibility rule: before Noctis changes something it does not own (a unit, a radio, the default
firewall zone), the previous value is recorded in the baseline; leaving the stricter profile
replays that record and forgets it. Things Noctis does own (drop-ins, nftables tables) are simply
written and removed.
"""

import glob
import json
import os
import pwd
import re
import shutil
import syslog
import time
from pathlib import Path

import noctis_firewall as firewall
import noctis_helper as core
from noctis_helper import HelperError, Lock, UsageError, log, ok, output, run, tool

DEFINITIONS = "/usr/share/noctis/profiles/security"
CONF = "/etc/noctis/security.conf"
OPTIONS = "/etc/noctis/security-options.conf"
EGRESS_LIST = "/etc/noctis/egress.d"
LOCKDOWN_LIST = "/etc/noctis/lockdown.d"

STATE_DIR = "/var/lib/noctis"
BASELINE = f"{STATE_DIR}/security-baseline.json"
APPLIED = f"{STATE_DIR}/security-applied.json"
KILL_STATE = f"{STATE_DIR}/net-kill.json"
KILLSWITCH_STATE = f"{STATE_DIR}/killswitch.json"
EGRESS_STATE = f"{STATE_DIR}/egress-vpn.json"
EGRESS_RULES = f"{STATE_DIR}/nft/egress.nft"
KILLSWITCH_RULES = f"{STATE_DIR}/nft/killswitch.nft"
LIVE_STATE = "/run/noctis/security-state.json"
# Written by noctis-firewall-load when the rules of the kill switch or of lockdown cannot be loaded.
NM_CLOSED = "/run/NetworkManager/conf.d/99-noctis-closed.conf"

RESOLVED_DROPIN = "/etc/systemd/resolved.conf.d/90-noctis-profile.conf"
NM_DROPIN = "/etc/NetworkManager/conf.d/90-noctis-profile.conf"
PINNED_NAMES = "/etc/systemd/resolve/static.d/noctis-killswitch.rr"
USB_RULES = "/etc/usbguard/rules.d/50-noctis-lockdown.conf"
AUTOMOUNT_FILES = {
    "/etc/polkit-1/rules.d/49-noctis-lockdown.rules": """\
// Written by noctis-helper while the lockdown profile is active, removed when leaving it.
// Desktops mount removable media through these udisks actions without asking; now they must ask.
polkit.addRule(function (action, subject) {
    if (/^org\\.freedesktop\\.udisks2\\.(filesystem-mount|encrypted-unlock|loop-setup)/.test(action.id)) {
        return polkit.Result.AUTH_ADMIN;
    }
});
""",
    "/etc/xdg/kded_device_automounterrc": """\
# Written by noctis-helper while the lockdown profile is active, removed when leaving it.
[General][$i]
AutomountEnabled=false
AutomountOnLogin=false
AutomountOnPlugin=false
""",
    "/etc/dconf/db/local.d/50-noctis-lockdown": """\
# Written by noctis-helper while the lockdown profile is active, removed when leaving it.
[org/gnome/desktop/media-handling]
automount=false
automount-open=false
autorun-never=true
""",
    "/etc/dconf/db/local.d/locks/50-noctis-lockdown": """\
/org/gnome/desktop/media-handling/automount
/org/gnome/desktop/media-handling/automount-open
/org/gnome/desktop/media-handling/autorun-never
""",
}

ISOLATED_NETWORK = "noctis-isolated"
ISOLATED_NETWORK_XML = f"{DEFINITIONS}/libvirt/noctis-isolated.xml"

# Programs that announce this computer, or listen to the announcements of others.
DISCOVERY_UNITS = ("avahi-daemon.socket", "avahi-daemon.service", "cups-browsed.service", "passim.service")
ZONE_DISCOVERY = "noctis-lan"
NOCTIS_ZONES = {"noctis", ZONE_DISCOVERY, "noctis-lockdown"}
QUIET_ZONES = NOCTIS_ZONES | {"libvirt", "libvirt-routed", "noctis-isolated", "docker", "podman"}


# --------------------------------------------------------------------- persistent documents


def in_system(system, name):
    """Path of a file in another system tree, or in the running one when system is None."""
    return core.path(name) if system is None else Path(system) / name.lstrip("/")


def current_profile(system=None):
    """Configured profile. An unreadable value counts as the strictest one, so that a damaged
    file can never be used to relax the system without authentication."""
    configuration = in_system(system, CONF)
    if not configuration.exists():
        return "daily"
    value = core.read_conf(configuration).get("PROFILE", "")
    return value if value in core.STRICTNESS else "lockdown"


def killswitch_wanted(system=None):
    values = core.read_conf(in_system(system, CONF))
    if "KILLSWITCH" not in values:
        # The early loader goes by the rules file: a rewritten configuration must not contradict it.
        return in_system(system, KILLSWITCH_RULES).exists()
    return core.conf_bool(values, "KILLSWITCH")


def conf_text(profile, killswitch):
    return (
        "# Written by noctis-helper. Change it with: noctis security apply, noctis vpn killswitch.\n"
        f"PROFILE={profile}\nKILLSWITCH={'on' if killswitch else 'off'}\n"
    )


def write_conf(profile=None, killswitch=None):
    profile = current_profile() if profile is None else profile
    killswitch = killswitch_wanted() if killswitch is None else killswitch
    core.atomic_write(core.path(CONF), conf_text(profile, killswitch))


def options():
    source = core.path(OPTIONS)
    if source.exists():
        core.require_trusted(source)
    values = core.read_conf(source)
    return {
        "lan_discovery": core.conf_bool(values, "LAN_DISCOVERY"),
        "wifi": core.conf_bool(values, "LOCKDOWN_ALLOW_WIFI"),
        "bluetooth": core.conf_bool(values, "LOCKDOWN_ALLOW_BLUETOOTH"),
        "wwan": core.conf_bool(values, "LOCKDOWN_ALLOW_WWAN"),
        "vpn": core.conf_bool(values, "LOCKDOWN_ALLOW_VPN"),
        "offline": core.conf_bool(values, "LOCKDOWN_OFFLINE"),
    }


def definition(profile):
    """Load and check a profile definition; unknown values are refused rather than guessed."""
    source = core.path(DEFINITIONS) / f"{profile}.json"
    data = core.read_json(source)
    if not isinstance(data, dict):
        raise HelperError(f"Définition du profil « {profile} » illisible : {source}.")
    core.require_trusted(source)
    problems = []
    if data.get("schema") != 1 or data.get("id") != profile:
        problems.append("schema/id")
    if data.get("level") != core.STRICTNESS[profile]:
        problems.append("level")
    if data.get("egress") not in ("open", "restricted", "allowlist"):
        problems.append("egress")
    if data.get("firewall_zone") not in NOCTIS_ZONES:
        problems.append("firewall_zone")
    dns, network = data.get("dns"), data.get("network")
    if not isinstance(dns, dict) or dns.get("over_tls") not in ("no", "opportunistic", "yes") or any(
        dns.get(key) not in ("yes", "no", "resolve") for key in ("llmnr", "mdns")
    ):
        problems.append("dns")
    if (
        not isinstance(network, dict)
        or network.get("wifi_mac") not in ("stable-ssid", "stable", "random")
        or not isinstance(network.get("send_hostname"), bool)
        or network.get("lan_discovery") not in ("optional", "never")
    ):
        problems.append("network")
    units = data.get("stop_units")
    if not isinstance(units, list) or not all(re.fullmatch(r"[a-z0-9@-]+\.(service|socket|path|timer)", str(unit)) for unit in units):
        problems.append("stop_units")
    for key in ("auto_updates", "restrict_radios", "usbguard", "block_automount", "purge_clipboard"):
        if not isinstance(data.get(key), bool):
            problems.append(key)
    if problems:
        raise HelperError(f"Définition du profil « {profile} » invalide ({', '.join(problems)}).")
    return data


class Baseline:
    """Values found before Noctis changed them. Saved before each change, so that an interrupted
    operation can still be undone."""

    def __init__(self):
        self.data = core.read_json(core.path(BASELINE), {}) or {}

    def __contains__(self, key):
        return key in self.data

    def get(self, key, default=None):
        return self.data.get(key, default)

    def remember(self, key, value):
        if key not in self.data:
            self.data[key] = value
            self.save()

    def put(self, key, value):
        self.data[key] = value
        self.save()

    def forget(self, key):
        if key in self.data:
            del self.data[key]
            self.save()

    def save(self):
        core.write_json(core.path(BASELINE), self.data, mode=0o600)


# --------------------------------------------------------------------------- radios and links


def boot_id():
    return core.read_text("/proc/sys/kernel/random/boot_id").strip()


def kill_state():
    """Record of the emergency cut in progress, None when the network was not cut in this boot."""
    data = core.read_json(core.path(KILL_STATE))
    return data if isinstance(data, dict) and data.get("boot_id") == boot_id() else None


def rfkill_devices():
    try:
        document = json.loads(output(["rfkill", "--json", "--output", "ID,TYPE,DEVICE,SOFT,HARD"]) or "{}")
    except ValueError:
        return []
    for value in document.values():
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict) and "id" in item]
    return []


def nm_radio(kind):
    """"enabled", "disabled" or None (NetworkManager not running, or no such hardware)."""
    value = output(["nmcli", "--terse", "--fields", kind.upper(), "radio"], timeout=8)
    return value if value in ("enabled", "disabled") else None


def nm_networking():
    value = output(["nmcli", "networking"], timeout=8)
    return value if value in ("enabled", "disabled") else None


def radio_snapshot():
    """Radio state as the user left it, even while the emergency cut is in force."""
    cut = kill_state()
    if cut:
        return {key: cut.get(key) for key in ("wifi", "wwan", "networking", "rfkill")}
    return {
        "wifi": nm_radio("wifi"),
        "wwan": nm_radio("wwan"),
        "networking": nm_networking(),
        "rfkill": [{"type": item.get("type"), "device": item.get("device"), "soft": item.get("soft")} for item in rfkill_devices()],
    }


def set_nm(key, value):
    """Set wifi, wwan or networking; during a cut only the state to restore later changes."""
    if value not in ("enabled", "disabled"):
        return True
    cut = kill_state()
    if cut:
        cut[key] = value
        core.write_json(core.path(KILL_STATE), cut, mode=0o600)
        return True
    state = "on" if value == "enabled" else "off"
    return ok(["nmcli", "networking", state] if key == "networking" else ["nmcli", "radio", key, state])


def set_rfkill(device_type, device, soft):
    cut = kill_state()
    if cut:
        for item in cut.get("rfkill") or []:
            if item.get("type") == device_type and (device is None or item.get("device") == device):
                item["soft"] = soft
        core.write_json(core.path(KILL_STATE), cut, mode=0o600)
        return True
    action = "unblock" if soft == "unblocked" else "block"
    matches = [item for item in rfkill_devices() if item.get("type") == device_type and (device is None or item.get("device") == device)]
    return all([ok(["rfkill", action, str(int(item["id"]))]) for item in matches])


def active_vpns(extra_interface=None):
    """Activated NetworkManager VPNs with the name of their tunnel interface."""
    found = []
    listing = output(["nmcli", "--terse", "--escape", "yes", "--fields", "UUID,TYPE,DEVICE,STATE,NAME", "connection", "show", "--active"], timeout=8)
    for line in listing.splitlines():
        fields = re.split(r"(?<!\\):", line, maxsplit=4)
        if len(fields) != 5 or fields[1] not in ("vpn", "wireguard") or fields[3] != "activated":
            continue
        uuid, kind, device, _state, name = fields
        if kind == "vpn":
            device = output(["nmcli", "--get-values", "GENERAL.IP-IFACE", "connection", "show", "uuid", uuid], timeout=8) or extra_interface or ""
        found.append({"uuid": uuid, "type": kind, "interface": device, "name": re.sub(r"\\(.)", r"\1", name)})
    return found


# -------------------------------------------------------------------------------- live state


def service_active(unit):
    return output(["systemctl", "is-active", unit], timeout=8) == "active"


def selinux_mode():
    value = core.read_text("/sys/fs/selinux/enforce").strip()
    return {"1": "enforcing", "0": "permissive"}.get(value, "disabled")


def collect_state(early=False):
    """early: before D-Bus and NetworkManager are up, only local facts are read."""
    tables = firewall.loaded_tables()
    vpns = [] if early else active_vpns()
    cut = kill_state() is not None
    wanted = killswitch_wanted()
    state = {
        "profile": current_profile(),
        "selinux": selinux_mode(),
        "firewall": "running" if not early and service_active("firewalld.service") else "stopped",
        "panic": firewall.PANIC in tables,
        "vpn": {
            "active": bool(vpns),
            "name": vpns[0]["name"] if vpns else None,
            "killswitch": wanted and firewall.KILLSWITCH in tables,
        },
        "network_cut": cut,
        "usbguard": "on" if not early and tool("usbguard") and service_active("usbguard.service") else "off",
        "updated": core.now(),
    }
    expected = {firewall.EGRESS} if core.STRICTNESS[state["profile"]] > 0 else set()
    expected |= {firewall.KILLSWITCH} if wanted else set()
    state["degraded"] = sorted(expected - tables)
    refused = len(killswitch_state().get("unapproved", [])) if wanted else 0
    if refused:
        state["killswitch_unapproved"] = refused
    if firewall.EGRESS in tables:
        state["blocked_connections"] = sum(firewall.counters(firewall.EGRESS).values())
    return state


def refresh(early=False):
    state = collect_state(early)
    core.write_json(core.path(LIVE_STATE), state)
    return state


# ------------------------------------------------------------------------------ VPN servers

# NetworkManager lets any program of the session add a connection. The servers that the rules allow
# are therefore those configured when an administrator turned the kill switch on, or when the
# profile was entered; what is added later waits for the same decision.


def killswitch_state():
    data = core.read_json(core.path(KILLSWITCH_STATE))
    return data if isinstance(data, dict) else {}


def egress_state():
    data = core.read_json(core.path(EGRESS_STATE))
    return data if isinstance(data, dict) else {}


def configured_servers(connections):
    return sorted({(item.host, item.proto, item.port) for connection in connections for item in connection["endpoints"]})


def only_approved(connections, approved):
    """(connections reduced to the approved servers, "host port/protocol" of the others)."""
    accepted = {tuple(item) for item in approved}
    refused = [item for item in configured_servers(connections) if item not in accepted]
    kept = [
        {**connection, "endpoints": [item for item in connection["endpoints"] if (item.host, item.proto, item.port) in accepted]}
        for connection in connections
    ]
    return kept, [f"{host} {port}/{proto}" for host, proto, port in refused]


def resolve_servers(connections, cached_hosts):
    """(endpoints with addresses, names with their addresses, unresolved names). cached_hosts answers
    for names that cannot be resolved now, typically because the rules themselves block DNS."""
    endpoints, hosts, unresolved = set(), {}, set()
    for host, proto, port in configured_servers(connections):
        addresses = hosts.get(host) or cached_hosts.get(host) or firewall.resolve(host)
        if not addresses:
            unresolved.add(host)
            continue
        if addresses != [host]:
            hosts[host] = addresses
        endpoints |= {(address, proto, port) for address in addresses}
    return endpoints, hosts, sorted(unresolved)


def known_hosts():
    """Addresses recorded for the server names that the rules in force allow."""
    return {**egress_state().get("hosts", {}), **(killswitch_state().get("hosts", {}) if killswitch_wanted() else {})}


def pin_names():
    """Answer for these names locally: reconnecting then needs no DNS query outside the tunnel."""
    target = core.path(PINNED_NAMES)
    hosts = known_hosts()
    before = core.read_text(target, None)
    after = firewall.static_records(hosts) if hosts else None
    if before == after:
        return
    if after is None:
        target.unlink(missing_ok=True)
    else:
        core.atomic_write(target, after)
    if service_active("systemd-resolved.service"):
        ok(["systemctl", "reload-or-restart", "systemd-resolved.service"], timeout=40)


# --------------------------------------------------------------------------- closed network


def drop_table(name):
    """Remove a table and return warnings. An unusable nft must not keep the owner from opening the
    network again: this only fails when nft still answers that the table is there."""
    try:
        firewall.delete_table(name)
        return []
    except HelperError as error:
        if name in firewall.loaded_tables():
            raise
        log(f"table {name} not removed: {error}", syslog.LOG_ERR)
        return ["nft est inutilisable : si des règles sont encore chargées, elles disparaîtront au prochain démarrage."]


def network_must_stay_closed():
    """True while rules are missing without which no packet may leave."""
    needed = {firewall.KILLSWITCH} if killswitch_wanted() else set()
    if current_profile() == "lockdown":
        needed.add(firewall.EGRESS)
    return bool(needed and needed - firewall.loaded_tables())


def reopen_networkmanager():
    closed = core.path(NM_CLOSED)
    if closed.exists() and not network_must_stay_closed():
        closed.unlink()
        ok(["systemctl", "try-restart", "NetworkManager.service"], timeout=60)


# ---------------------------------------------------------------------------------- profile


class Transition:
    """Apply one profile. Steps marked critical raise, the others only add a warning.
    approved: the VPN servers accepted earlier; None accepts those that are configured now."""

    def __init__(self, profile, approved=None):
        self.profile = profile
        self.approved = approved
        self.hosts = {}
        self.definition = definition(profile)
        self.level = self.definition["level"]
        self.options = options()
        self.baseline = Baseline()
        self.warnings = []
        self.notes = []
        self.discovery = self.definition["network"]["lan_discovery"] == "optional" and self.options["lan_discovery"]
        self.ruleset = self._ruleset()

    def _ruleset(self):
        mode = self.definition["egress"]
        if mode == "open":
            return None
        strict = mode == "allowlist"
        allow_vpn = self.options["vpn"] if strict else True
        connections = firewall.vpn_connections()
        if self.approved is None:
            self.approved = configured_servers(connections)
        connections, refused = only_approved(connections, self.approved)
        if refused and allow_vpn:
            self.notes.append(
                "Serveurs VPN ajoutés depuis l'activation de ce niveau, non autorisés : " + ", ".join(refused)
                + ". Repassez par le niveau quotidien pour les accepter."
            )
        endpoints = [endpoint for connection in connections for endpoint in connection["endpoints"]]
        if strict and allow_vpn:
            servers, self.hosts, unresolved = resolve_servers(connections, known_hosts())
            endpoints = [firewall.Endpoint(*server) for server in servers]
            self.warnings += [f"Serveur VPN introuvable, il restera bloqué : {host}." for host in unresolved]
        ruleset = firewall.render_egress(
            mode,
            rules=firewall.load_allow_list(core.path(LOCKDOWN_LIST if strict else EGRESS_LIST)),
            vpn_endpoints=endpoints,
            allow_vpn=allow_vpn,
        )
        firewall.check_ruleset(ruleset)
        return ruleset

    def apply(self):
        self.egress()
        self.zone()
        self.units()
        self.dns()
        self.network()
        self.radios()
        self.usb()
        self.automount()
        self.isolated_network()
        self.updates()
        write_conf(profile=self.profile)
        core.write_json(core.path(APPLIED), {"profile": self.profile, "at": core.now()})
        reopen_networkmanager()

    # -- critical steps

    def egress(self):
        saved = core.path(EGRESS_RULES)
        if self.ruleset is None:
            self.warnings += drop_table(firewall.EGRESS)
            saved.unlink(missing_ok=True)
            core.path(EGRESS_STATE).unlink(missing_ok=True)
        else:
            firewall.load_ruleset(self.ruleset)
            core.atomic_write(saved, self.ruleset, mode=0o600)
            core.write_json(core.path(EGRESS_STATE), {"approved": self.approved, "hosts": self.hosts}, mode=0o600)
        pin_names()

    def zone(self):
        if not tool("firewall-cmd"):
            raise HelperError("firewalld n'est pas installé : le pare-feu entrant ne peut pas être garanti.")
        if not service_active("firewalld.service"):
            run(["systemctl", "enable", "--now", "firewalld.service"], timeout=60)
        current = run(["firewall-cmd", "--get-default-zone"], timeout=30).stdout.strip()
        wanted = self.definition["firewall_zone"]
        if self.level == 0:
            if self.discovery:
                wanted = ZONE_DISCOVERY
            if "zone" in self.baseline:
                wanted = self.baseline.get("zone")
                self.notes.append(f"Zone de pare-feu rétablie à votre réglage : {wanted}.")
        elif current not in NOCTIS_ZONES:
            self.baseline.remember("zone", current)
        if current != wanted:
            if wanted not in output(["firewall-cmd", "--get-zones"], timeout=30).split():
                run(["firewall-cmd", "--reload"], timeout=60)
            run(["firewall-cmd", f"--set-default-zone={wanted}"], timeout=60)
        if self.level == 0:
            self.baseline.forget("zone")
        for name in output(["firewall-cmd", "--get-active-zones"], timeout=30).splitlines():
            zone = name.split(" ")[0]
            if name and not name[0].isspace() and zone not in QUIET_ZONES and zone != wanted:
                self.warnings.append(f"Une connexion utilise sa propre zone de pare-feu « {zone} », plus ouverte peut-être que celle du profil.")

    # -- best effort steps

    def units(self):
        wanted = set(self.definition["stop_units"])
        if not self.discovery:
            wanted |= set(DISCOVERY_UNITS)
        if self.definition["restrict_radios"] and not self.options["bluetooth"]:
            wanted.add("bluetooth.service")
        if self.definition["restrict_radios"] and not self.options["wwan"]:
            wanted.add("ModemManager.service")
        record = dict(self.baseline.get("units", {}))

        back = [unit for unit in record if unit not in wanted]
        for unit in back:
            if not ok(["systemctl", "unmask", unit]):
                self.warnings.append(f"{unit} n'a pas pu être réactivé.")
        restart = [unit for unit in back if record[unit].get("active")]
        if restart and not ok(["systemctl", "start", *sorted(restart)], timeout=60):
            self.warnings.append("Certains services n'ont pas redémarré : " + ", ".join(sorted(restart)) + ".")
        for unit in back:
            del record[unit]
        if back:
            self.baseline.put("units", record)

        for unit in sorted(wanted - set(record)):
            facts = dict(
                line.split("=", 1) for line in output(["systemctl", "show", "--property=LoadState,ActiveState", unit]).splitlines() if "=" in line
            )
            if facts.get("LoadState") in (None, "not-found", "masked"):
                continue
            record[unit] = {"active": facts.get("ActiveState") in ("active", "activating", "reloading")}
        self.baseline.put("units", record)
        # Every time, not only for new units: a package update or the user may have started one.
        present = sorted(unit for unit in wanted if unit in record)
        if present and not ok(["systemctl", "mask", "--now", *present], timeout=90):
            self.warnings.append("Certains services n'ont pas pu être arrêtés : voir journalctl -t noctis-helper.")

    def dns(self):
        dropin = core.path(RESOLVED_DROPIN)
        before = core.read_text(dropin, None)
        if self.level == 0:
            dropin.unlink(missing_ok=True)
            after = None
        else:
            settings = self.definition["dns"]
            after = (
                "# Written by noctis-helper while a stricter profile is active, removed by the daily profile.\n"
                f"[Resolve]\nDNSOverTLS={settings['over_tls']}\nLLMNR={settings['llmnr']}\nMulticastDNS={settings['mdns']}\n"
            )
            core.atomic_write(dropin, after)
        if before != after and service_active("systemd-resolved.service"):
            if not ok(["systemctl", "reload-or-restart", "systemd-resolved.service"], timeout=40):
                self.warnings.append("systemd-resolved n'a pas repris sa configuration.")

    def network(self):
        dropin = core.path(NM_DROPIN)
        before = core.read_text(dropin, None)
        if self.level == 0:
            dropin.unlink(missing_ok=True)
            after = None
        else:
            settings = self.definition["network"]
            hostname = int(settings["send_hostname"])
            after = (
                "# Written by noctis-helper while a stricter profile is active, removed by the daily profile.\n"
                "[connection-noctis-profile-wifi]\nmatch-device=type:wifi\n"
                f"wifi.cloned-mac-address={settings['wifi_mac']}\n\n"
                "[connection-noctis-profile]\n"
                f"ipv4.dhcp-send-hostname={hostname}\nipv6.dhcp-send-hostname={hostname}\n"
                "connection.mdns=0\nconnection.llmnr=0\nipv6.ip6-privacy=2\n"
            )
            core.atomic_write(dropin, after)
        if before != after and service_active("NetworkManager.service"):
            if not ok(["nmcli", "general", "reload", "conf"]):
                self.warnings.append("NetworkManager n'a pas rechargé sa configuration.")
            elif self.level:
                self.notes.append("La nouvelle adresse Wi-Fi s'appliquera à la prochaine connexion au réseau.")

    def radios(self):
        strict = self.definition["restrict_radios"]
        offline = strict and self.options["offline"]
        snapshot = radio_snapshot()
        for kind in ("wifi", "wwan"):
            key = f"radio-{kind}"
            if strict and not self.options[kind]:
                if snapshot[kind]:
                    self.baseline.remember(key, snapshot[kind])
                    if not set_nm(kind, "disabled"):
                        self.warnings.append(f"La radio {kind} n'a pas pu être éteinte.")
            elif key in self.baseline:
                set_nm(kind, self.baseline.get(key))
                self.baseline.forget(key)

        if strict and not self.options["bluetooth"]:
            before = [item for item in snapshot["rfkill"] or [] if item.get("type") == "bluetooth"]
            if before:
                self.baseline.remember("bluetooth", before)
                if not set_rfkill("bluetooth", None, "blocked"):
                    self.warnings.append("Le Bluetooth n'a pas pu être bloqué.")
        elif "bluetooth" in self.baseline:
            for item in self.baseline.get("bluetooth"):
                set_rfkill("bluetooth", item.get("device"), item.get("soft"))
            self.baseline.forget("bluetooth")

        if offline:
            if snapshot["networking"]:
                self.baseline.remember("networking", snapshot["networking"])
                set_nm("networking", "disabled")
                self.notes.append("Mode hors ligne : toutes les liaisons réseau sont coupées.")
        elif "networking" in self.baseline:
            set_nm("networking", self.baseline.get("networking"))
            self.baseline.forget("networking")

    def usb(self):
        rules = core.path(USB_RULES)
        if not self.definition["usbguard"]:
            if "usbguard" in self.baseline:
                rules.unlink(missing_ok=True)
                if not self.baseline.get("usbguard").get("enabled"):
                    if not ok(["systemctl", "disable", "--now", "usbguard.service"], timeout=40):
                        self.warnings.append("USBGuard n'a pas pu être arrêté.")
                    authorize_all_usb()
                self.baseline.forget("usbguard")
            return
        if not tool("usbguard"):
            self.warnings.append("USBGuard n'est pas installé : les nouveaux périphériques USB ne sont pas bloqués.")
            return
        if service_active("usbguard.service"):
            # Never rebuild the list here: applying lockdown needs no password, so a device plugged
            # in afterwards must not get authorised by applying the same profile again.
            if "usbguard" not in self.baseline:
                self.notes.append("USBGuard était déjà actif : vos propres règles restent en place.")
            return
        try:
            # Same reason: the devices accepted when lockdown was entered stay the list.
            policy = (core.read_text(rules) if "usbguard" in self.baseline else "") or usb_policy()
        except HelperError as error:
            self.warnings.append(f"USBGuard laissé désactivé : {error}")
            return
        if policy is None:
            self.notes.append("Aucun contrôleur USB détecté : USBGuard n'est pas nécessaire.")
            return
        self.baseline.remember("usbguard", {"enabled": ok(["systemctl", "is-enabled", "--quiet", "usbguard.service"])})
        core.atomic_write(rules, policy, mode=0o600)
        started = ok(["systemctl", "enable", "--now", "usbguard.service"], timeout=40)
        time.sleep(1.0)
        if not started or not service_active("usbguard.service") or blocked_input_devices():
            ok(["systemctl", "disable", "--now", "usbguard.service"], timeout=40)
            rules.unlink(missing_ok=True)
            authorize_all_usb()
            self.baseline.forget("usbguard")
            self.warnings.append("USBGuard aurait bloqué un clavier ou une souris : il a été désactivé.")

    def automount(self):
        changed = False
        for name, content in AUTOMOUNT_FILES.items():
            target = core.path(name)
            if self.definition["block_automount"]:
                if core.read_text(target, None) != content:
                    core.atomic_write(target, content)
                    changed = True
            elif target.exists():
                target.unlink()
                changed = True
        if changed and tool("dconf") and not ok(["dconf", "update"]):
            self.warnings.append("La base dconf n'a pas été mise à jour.")

    def isolated_network(self):
        source = core.path(ISOLATED_NETWORK_XML)
        if not self.definition["restrict_radios"] or not tool("virsh") or not source.exists():
            return
        if not ensure_isolated_network():
            self.warnings.append(f"Le réseau virtuel isolé « {ISOLATED_NETWORK} » n'a pas pu être défini.")

    def updates(self):
        # The installer enables the timer and no profile disables it: when it is off, the owner chose so.
        if self.definition["auto_updates"] and not ok(["systemctl", "is-enabled", "--quiet", "dnf5-automatic.timer"]):
            self.notes.append("Les mises à jour de sécurité automatiques sont désactivées : ce réglage est conservé.")


def ensure_isolated_network():
    uri = ["virsh", "--connect", "network:///system"]
    if ok([*uri, "net-info", ISOLATED_NETWORK], timeout=15):
        return True
    return ok([*uri, "net-define", str(core.path(ISOLATED_NETWORK_XML))], timeout=15)


# -- USB

USB_SYSFS = "/sys/bus/usb/devices"
KEYBOARD_FALLBACK = (
    "# No other keyboard exists on this machine: accept one if none is present, so that replacing a\n"
    "# broken keyboard does not lock the owner out.\n"
    "allow with-interface one-of { 03:00:01 03:01:01 } if !allowed-matches(with-interface one-of { 03:00:01 03:01:01 })\n"
)


def usb_devices():
    """vendor:product, authorisation and interface classes of every connected USB device."""
    devices = []
    for node in sorted(core.path(USB_SYSFS).glob("*")):
        vendor, product = core.read_text(node / "idVendor").strip(), core.read_text(node / "idProduct").strip()
        if not vendor or not product:
            continue
        classes = {core.read_text(Path(item)).strip() for item in glob.glob(f"{node}/{node.name}:*/bInterfaceClass")}
        devices.append({
            "id": f"{vendor}:{product}",
            "input": "03" in classes,
            "authorized": core.read_text(node / "authorized").strip() != "0",
            "node": node,
        })
    return devices


def internal_keyboard():
    """True when a keyboard is wired otherwise than by USB (laptops)."""
    for block in core.read_text(core.path("/proc/bus/input/devices")).split("\n\n"):
        if re.search(r"^H: .*\bkbd\b", block, re.M) and re.search(r"^P: Phys=(isa0060|i2c|spi)", block, re.M):
            return True
    return False


def usb_policy():
    devices = usb_devices()
    if not devices:
        return None
    generated = run(["usbguard", "generate-policy"], check=False, timeout=30)
    rules = [line for line in generated.stdout.splitlines() if line.startswith("allow ")]
    if generated.returncode != 0 or not rules:
        raise HelperError("la liste des périphériques branchés n'a pas pu être établie.")
    covered = set(re.findall(r"^allow id ([0-9a-f]{4}:[0-9a-f]{4})", "\n".join(rules), re.M))
    missing = sorted({device["id"] for device in devices if device["input"]} - covered)
    if missing:
        raise HelperError(f"un clavier ou une souris manque dans la liste ({', '.join(missing)}).")
    header = "# Written by noctis-helper when lockdown was entered: the devices connected at that moment.\n"
    return header + "\n".join(rules) + "\n" + ("" if internal_keyboard() else KEYBOARD_FALLBACK)


def blocked_input_devices():
    return [device["id"] for device in usb_devices() if device["input"] and not device["authorized"]]


def authorize_all_usb():
    """The kernel keeps refusing devices that USBGuard blocked until somebody authorises them."""
    for device in usb_devices():
        if not device["authorized"]:
            try:
                (device["node"] / "authorized").write_text("1", encoding="ascii")
            except OSError as error:
                log(f"cannot authorise USB device {device['id']}: {error.strerror}", syslog.LOG_WARNING)


# -- clipboard


def purge_clipboard(uid):
    """Wipe cliphist, the Wayland selection and Klipper with the rights of the session's user."""
    if uid is None or uid < 1000:
        return False
    try:
        account = pwd.getpwuid(uid)
    except KeyError:
        return False
    runtime = f"/run/user/{uid}"
    environment = {
        "PATH": "/usr/bin",
        "HOME": account.pw_dir,
        "USER": account.pw_name,
        "LANG": "C.UTF-8",
        "XDG_RUNTIME_DIR": runtime,
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={runtime}/bus",
    }
    identity = {"user": uid, "group": account.pw_gid, "extra_groups": [], "env": environment, "check": False, "timeout": 8}
    done = run(["cliphist", "wipe"], **identity).returncode == 0
    for socket_path in sorted(glob.glob(f"{runtime}/wayland-[0-9]*")):
        if not socket_path.endswith(".lock"):
            environment["WAYLAND_DISPLAY"] = os.path.basename(socket_path)
            done = run(["wl-copy", "--clear"], **identity).returncode == 0 or done
            run(["wl-copy", "--primary", "--clear"], **identity)
            break
    klipper = run(["busctl", "--user", "call", "org.kde.klipper", "/klipper", "org.kde.klipper.klipper", "clearClipboardHistory"], **identity)
    return done or klipper.returncode == 0


# -- verbs


def target_argument(args, allowed):
    if len(args) != 1:
        raise UsageError("Indiquez un seul profil : " + ", ".join(allowed) + ".")
    if args[0] not in allowed:
        raise UsageError("Profil inconnu ou non autorisé ici. Profils acceptés : " + ", ".join(allowed) + ".")
    return args[0]


def apply_profile(target, may_relax):
    with Lock("security"):
        previous = current_profile()
        if not may_relax and core.STRICTNESS[target] < core.STRICTNESS[previous]:
            raise HelperError("Assouplir la protection demande l'autorisation d'un administrateur.", code=3)
        approved = egress_state().get("approved")
        # Applying the same profile again needs no password: it must not accept new VPN servers.
        entering = may_relax or core.STRICTNESS[target] > core.STRICTNESS[previous]
        transition = Transition(target, None if entering else approved)
        try:
            transition.apply()
        except HelperError as error:
            log(f"profile {target} failed, returning to {previous}: {error}", syslog.LOG_ERR)
            restored = _return_to(previous, approved)
            refresh()
            suffix = " L'état précédent a été rétabli." if restored else " L'état précédent n'a pas pu être entièrement rétabli."
            raise HelperError(str(error) + suffix, **error.details) from None
        if transition.definition["purge_clipboard"] and previous != target:
            if not purge_clipboard(core.caller_uid()):
                transition.notes.append("L'historique du presse-papiers n'a pas été trouvé pour cette session.")
        if selinux_mode() != "enforcing":
            transition.warnings.append("SELinux n'est pas en mode « enforcing » : la protection du système est réduite.")
        for warning in transition.warnings:
            log(f"profile {target}: {warning}", syslog.LOG_WARNING)
        state = refresh()
        return {"profile": target, "previous": previous, "warnings": transition.warnings, "notes": transition.notes, "state": state}


def _return_to(previous, approved):
    try:
        Transition(previous, approved).apply()
        return True
    except HelperError as error:
        log(f"cannot return to {previous}: {error}", syslog.LOG_CRIT)
        return False


def verb_apply_stricter(args):
    return apply_profile(target_argument(args, ("daily", "secure-network", "lockdown")), may_relax=False)


def verb_apply_any(args):
    return apply_profile(target_argument(args, ("daily", "secure-network")), may_relax=True)


def verb_refresh(args):
    core.no_arguments(args)
    return {"state": refresh()}


# ------------------------------------------------------------------------------- kill switch


def collect_killswitch(connections, approved, cached_hosts, extra_interface=None):
    """What the ruleset needs, in the form saved in KILLSWITCH_STATE."""
    connections, refused = only_approved(connections, approved)
    endpoints, hosts, unresolved = resolve_servers(connections, cached_hosts)
    interfaces = {connection["interface"] for connection in connections if connection["interface"]}
    interfaces |= {vpn["interface"] for vpn in active_vpns(extra_interface) if vpn["interface"]}
    if extra_interface:
        interfaces.add(extra_interface)
    return {
        "interfaces": sorted(interfaces),
        "endpoints": sorted([address, proto, port] for address, proto, port in endpoints),
        "hosts": hosts,
        "unresolved": unresolved,
        "approved": [list(item) for item in approved],
        "unapproved": refused,
    }


def install_killswitch(facts):
    ruleset = firewall.render_killswitch(facts["interfaces"], [tuple(item) for item in facts["endpoints"]])
    # Persist first: if the machine stops between the two steps, the next boot is still closed.
    core.atomic_write(core.path(KILLSWITCH_RULES), ruleset, mode=0o600)
    firewall.load_ruleset(ruleset)
    core.write_json(core.path(KILLSWITCH_STATE), facts, mode=0o600)
    pin_names()
    reopen_networkmanager()


def verb_killswitch(args):
    if args not in (["on"], ["off"]):
        raise UsageError("Utilisation : killswitch on|off.")
    with Lock("security"):
        if args == ["off"]:
            warnings = drop_table(firewall.KILLSWITCH)
            for name in (KILLSWITCH_RULES, KILLSWITCH_STATE):
                core.path(name).unlink(missing_ok=True)
            write_conf(killswitch=False)
            pin_names()
            reopen_networkmanager()
            return {"killswitch": False, "warnings": warnings, "state": refresh()}

        connections = firewall.vpn_connections()
        if not connections:
            raise HelperError("Aucune connexion WireGuard ou OpenVPN n'est configurée : le coupe-circuit bloquerait tout.")
        facts = collect_killswitch(connections, configured_servers(connections), known_hosts())
        if not facts["endpoints"]:
            raise HelperError("Aucun serveur VPN n'a pu être résolu : vérifiez la connexion Internet puis réessayez.")
        already = killswitch_wanted()
        write_conf(killswitch=True)
        try:
            install_killswitch(facts)
        except HelperError:
            if not already:
                core.path(KILLSWITCH_RULES).unlink(missing_ok=True)
                write_conf(killswitch=False)
            raise
        log("kill switch on, VPN servers: " + ", ".join(f"{host} {port}/{proto}" for host, proto, port in facts["approved"]), syslog.LOG_NOTICE)
        state = refresh()
        warnings = [f"Serveur VPN introuvable, il restera bloqué : {host}." for host in facts["unresolved"]]
        if not state["vpn"]["active"]:
            warnings.append("Aucun VPN n'est connecté : Internet reste coupé tant que le tunnel n'est pas établi.")
        return {"killswitch": True, "interfaces": facts["interfaces"], "servers": len(facts["endpoints"]), "warnings": warnings, "state": state}


def sync_killswitch(extra_interface=None, reload=False):
    """Follow a tunnel interface that appeared, disappeared or was added to a connection. Servers that
    the administrator has not seen stay blocked until the kill switch is turned on again."""
    if not killswitch_wanted():
        return
    before = killswitch_state()
    facts = collect_killswitch(firewall.vpn_connections(), before.get("approved", []), before.get("hosts", {}), extra_interface)
    if facts["unapproved"] and facts["unapproved"] != before.get("unapproved"):
        log("kill switch: VPN servers added later stay blocked: " + ", ".join(facts["unapproved"]), syslog.LOG_WARNING)
    if reload or facts != before or firewall.KILLSWITCH not in firewall.loaded_tables():
        install_killswitch(facts)


# ---------------------------------------------------------------------------- emergency cut


def interfaces_up():
    """Interfaces other than loopback that have both a carrier and an address."""
    found = []
    try:
        links = json.loads(output(["ip", "-json", "address", "show"]) or "[]")
    except ValueError:
        links = []
    for link in links:
        name = link.get("ifname", "")
        if not name or "LOOPBACK" in link.get("flags", []):
            continue
        if "LOWER_UP" in link.get("flags", []) and link.get("addr_info"):
            found.append(name)
    return found


def manual_links():
    """IPv6 addresses and routes of the links that NetworkManager does not manage (wg-quick, for
    example): the kernel forgets both when a link goes down."""
    managed = set()
    for line in output(["nmcli", "--terse", "--escape", "no", "--fields", "STATE,DEVICE", "device"], timeout=8).splitlines():
        state, _, name = line.partition(":")
        if state != "unmanaged" and "externally" not in state:
            managed.add(name)
    found = {}
    for name in interfaces_up():
        if name in managed:
            continue
        listing = output(["ip", "-6", "-oneline", "address", "show", "dev", name, "scope", "global", "permanent"])
        routes = []
        for family in ("-4", "-6"):
            for line in output(["ip", family, "route", "show", "table", "all", "dev", name]).splitlines():
                # The kernel puts its own routes back by itself.
                if not re.search(r"\bproto (kernel|ra)\b", line):
                    routes.append([family, *(word for word in line.split() if word not in ("linkdown", "dead"))])
        found[name] = {"addresses": re.findall(r" inet6 (\S+)", listing), "routes": routes}
    return found


def restore_manual_links(record):
    warnings = []
    for name in record.get("links") or []:
        if not Path(f"/sys/class/net/{name}").exists():
            continue
        saved = (record.get("manual") or {}).get(name, {})
        done = [ok(["ip", "link", "set", "dev", name, "up"])]
        done += [ok(["ip", "-6", "address", "replace", address, "dev", name, "nodad"]) for address in saved.get("addresses", [])]
        done += [ok(["ip", family, "route", "replace", *route, "dev", name]) for family, *route in saved.get("routes", [])]
        if not all(done):
            warnings.append(f"La liaison « {name} » n'a pas retrouvé toutes ses routes : si c'est un VPN, relancez-le avant d'utiliser Internet.")
    return warnings


def cut_links(record):
    """Second pass: whatever NetworkManager does not manage (wg-quick, bridges, manual links)."""
    for name in interfaces_up():
        if ok(["ip", "link", "set", "dev", name, "down"]):
            record.append(name)


def verb_net_kill(args):
    core.no_arguments(args)
    # Before waiting for any lock: the packet filter alone already stops every exchange.
    problems = []
    try:
        firewall.load_ruleset(firewall.render_panic())
    except HelperError as error:
        problems.append(f"Table nftables de coupure non chargée : {error}")
    try:
        lock = Lock("security", wait=5.0).__enter__()
    except HelperError as error:
        ok(["nmcli", "networking", "off"])
        filtered = firewall.PANIC in firewall.loaded_tables()
        return {"cut": filtered, "verified": False, "packet_filter": filtered, "warnings": [*problems, str(error)], "state": refresh()}
    try:
        return _net_kill(problems)
    finally:
        lock.__exit__()


def _net_kill(problems):
    record = kill_state()
    if record is None:
        snapshot = radio_snapshot()
        record = {
            "boot_id": boot_id(),
            "at": core.now(),
            **snapshot,
            "vpns": [{"uuid": vpn["uuid"], "name": vpn["name"]} for vpn in active_vpns()],
            "links": [],
            "manual": manual_links(),
        }
        core.write_json(core.path(KILL_STATE), record, mode=0o600)
    for vpn in active_vpns():
        ok(["nmcli", "--wait", "5", "connection", "down", "uuid", vpn["uuid"]], timeout=10)
    if tool("nmcli") and record.get("networking"):
        if not ok(["nmcli", "networking", "off"]):
            problems.append("NetworkManager n'a pas coupé ses liaisons.")
        ok(["nmcli", "radio", "all", "off"])
    if rfkill_devices() and not ok(["rfkill", "block", "all"]):
        problems.append("rfkill n'a pas pu éteindre les radios.")

    links = []
    deadline = time.monotonic() + 5
    while interfaces_up() and time.monotonic() < deadline:
        time.sleep(0.25)
        cut_links(links)
    record["links"] = sorted(set(record.get("links", [])) | set(links))
    core.write_json(core.path(KILL_STATE), record, mode=0o600)

    remaining = interfaces_up()
    radios = sorted({str(item.get("type")) for item in rfkill_devices() if item.get("soft") != "blocked" and item.get("hard") != "blocked"})
    filtered = firewall.PANIC in firewall.loaded_tables()
    verified = filtered and not remaining and not radios
    if remaining:
        problems.append("Interfaces encore actives : " + ", ".join(remaining) + ".")
    if radios:
        problems.append("Radios encore allumées : " + ", ".join(radios) + ".")
    state = refresh()
    result = {
        "cut": filtered or not remaining,
        "verified": verified,
        "packet_filter": filtered,
        "remaining_interfaces": remaining,
        "remaining_radios": radios,
        "warnings": problems,
        "state": state,
    }
    log(f"network cut: filter={filtered} interfaces={remaining} radios={radios}", syslog.LOG_NOTICE)
    if not result["cut"]:
        return {"ok": False, "error": "La coupure n'a pas pu être garantie : débranchez le câble et coupez la box.", **result}
    return result


def restore_links(record):
    """Put the radios and NetworkManager back as recorded."""
    warnings = []
    for item in record.get("rfkill") or []:
        if not set_rfkill(item.get("type"), item.get("device"), item.get("soft") or "unblocked"):
            warnings.append(f"La radio {item.get('type')} n'a pas pu être rétablie.")
    for key in ("wifi", "wwan", "networking"):
        if not set_nm(key, record.get(key)):
            warnings.append("NetworkManager n'a pas rétabli l'état précédent du réseau.")
    return warnings


def wait_connected(seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if output(["nmcli", "--terse", "--fields", "STATE", "general"], timeout=8).startswith("connected"):
            return True
        time.sleep(0.5)
    return False


def verb_net_restore(args):
    core.no_arguments(args)
    with Lock("security"):
        record = kill_state()
        default = {"networking": "enabled"}
        if record is None and current_profile() != "lockdown":
            default["wifi"] = "enabled"
        # Forget the cut first: the setters below then act on the hardware instead of the record.
        core.path(KILL_STATE).unlink(missing_ok=True)
        # Tunnels get their routes back before the filter opens: nothing may leave beside them.
        warnings = restore_manual_links(record or {})
        warnings += drop_table(firewall.PANIC)
        warnings += restore_links(record or default)
        refresh()
    # Unlocked: bringing a tunnel up triggers the dispatcher, which needs the lock for the kill switch.
    vpns = [vpn for vpn in (record or {}).get("vpns", []) if re.fullmatch(r"[0-9a-f-]{36}", str(vpn.get("uuid")))]
    if vpns and not wait_connected(15):
        warnings.append("Le VPN n'a pas été reconnecté : aucun réseau disponible pour l'instant.")
    elif vpns:
        for vpn in vpns:
            if not ok(["nmcli", "--wait", "15", "connection", "up", "uuid", vpn["uuid"]], timeout=20):
                warnings.append(f"Le VPN « {vpn.get('name')} » n'a pas pu être reconnecté automatiquement.")
    return {"restored": True, "warnings": warnings, "state": refresh()}


# ------------------------------------------------------------------------------------- boot


def verb_boot_early(args):
    """Early boot. The loader script has already fed the saved rulesets to nft; this is the safety
    net for a missing or damaged file, then the first version of the state file."""
    core.no_arguments(args)
    tables = firewall.loaded_tables()
    profile = current_profile()
    missing = []
    if core.STRICTNESS[profile] > 0 and firewall.EGRESS not in tables:
        mode = "allowlist" if profile == "lockdown" else "restricted"
        missing.append((f"built-in {mode} outbound policy", firewall.render_egress(mode, allow_vpn=mode == "restricted")))
    if killswitch_wanted() and firewall.KILLSWITCH not in tables:
        missing.append(("closed kill switch", firewall.render_killswitch([], [])))
    problems = []
    for what, ruleset in missing:
        try:
            firewall.load_ruleset(ruleset)
            problems.append(f"saved rules unusable, loaded instead: {what}")
        except HelperError as error:
            problems.append(f"cannot load: {what} ({error})")
        log(problems[-1], syslog.LOG_ERR)
    if not network_must_stay_closed():
        core.path(NM_CLOSED).unlink(missing_ok=True)
    return {"ok": not any(item.startswith("cannot") for item in problems), "problems": problems, "state": refresh(early=True)}


def repair_egress(profile):
    """After a start with a damaged file the built-in policy is loaded, which knows nothing of the
    exceptions chosen by the owner: write the file again from its sources."""
    saved = core.read_text(core.path(EGRESS_RULES), "")
    try:
        if f"table inet {firewall.EGRESS} {{" in saved:
            firewall.check_ruleset(saved)
            return
    except HelperError:
        pass
    try:
        Transition(profile, egress_state().get("approved")).egress()
        log("outbound policy rebuilt, its saved copy was unusable", syslog.LOG_WARNING)
    except HelperError as error:
        log(f"outbound policy not rebuilt, the built-in one stays: {error}", syslog.LOG_ERR)


def verb_boot_late(args):
    """Later boot, once NetworkManager runs. A reboot always ends an emergency cut, although
    NetworkManager and systemd-rfkill both remember their last state."""
    core.no_arguments(args)
    with Lock("security"):
        record = core.read_json(core.path(KILL_STATE))
        if isinstance(record, dict) and record.get("boot_id") != boot_id():
            core.path(KILL_STATE).unlink(missing_ok=True)
            restore_links(record)
            log("emergency network cut cleared by the reboot", syslog.LOG_NOTICE)
        profile = current_profile()
        applied = core.read_json(core.path(APPLIED), {}) or {}
        if applied.get("profile") != profile:
            # Nothing is recorded at the first start; a restored snapshot brings its list along.
            transition = Transition(profile, egress_state().get("approved"))
            transition.apply()
            for warning in transition.warnings:
                log(f"profile {profile}: {warning}", syslog.LOG_WARNING)
        else:
            if core.STRICTNESS[profile] > 0:
                repair_egress(profile)
            if profile == "lockdown":
                # A radio added while the machine was off has no remembered "blocked" state.
                Transition(profile, egress_state().get("approved")).radios()
        # The early loader may have had to load a ruleset that blocks the VPN servers too.
        sync_killswitch(reload=True)
        return {"state": refresh()}


def verb_network_event(args):
    core.no_arguments(args)
    interface = core.event_interface()
    with Lock("security"):
        sync_killswitch(interface)
        return {"state": refresh()}


# ------------------------------------------------------------------------ restored snapshot


def copy_into(system, name):
    """Replace a file of another system tree by the one in use, with its mode and SELinux label."""
    source, target = core.path(name), in_system(system, name)
    target.unlink(missing_ok=True)
    if not source.exists():
        return
    for parent in reversed(target.parents):
        if not parent.exists():
            parent.mkdir()
            shutil.copystat(core.path(f"/{parent.relative_to(system)}"), parent)
    shutil.copy2(source, target)


def carry_over(system):
    """Called before a restored snapshot becomes the system of the next start. Protection can only
    get stricter that way: the stricter of both profiles stays, and so does the kill switch.
    Returns what the user has to know."""
    with Lock("security"):
        profile, killswitch = current_profile(), killswitch_wanted()
        old_profile, old_killswitch = current_profile(system), killswitch_wanted(system)
        notes = []
        if core.STRICTNESS[profile] >= max(1, core.STRICTNESS[old_profile]):
            for directory in (EGRESS_LIST, LOCKDOWN_LIST):
                names = {item.name for place in (core.path(directory), in_system(system, directory)) for item in place.glob("*.conf")}
                for name in sorted(names):
                    copy_into(system, f"{directory}/{name}")
            for name in (OPTIONS, EGRESS_RULES, EGRESS_STATE, USB_RULES, NM_DROPIN, RESOLVED_DROPIN):
                copy_into(system, name)
            # What leaving the profile has to give back, in either state.
            before = core.read_json(in_system(system, BASELINE), {}) or {}
            now = core.read_json(core.path(BASELINE), {}) or {}
            merged = {**before, **now, "units": {**before.get("units", {}), **now.get("units", {})}}
            core.write_json(in_system(system, BASELINE), merged, mode=0o600)
            # The next start then applies the whole profile: services, radios, firewall zone, USB.
            in_system(system, APPLIED).unlink(missing_ok=True)
            if profile != old_profile:
                notes.append("Le niveau de sécurité actuel, plus strict que celui de l'instantané, est conservé.")
        elif profile != old_profile:
            profile = old_profile
            notes.append("L'instantané rétablit un niveau de sécurité plus strict que l'actuel.")
        if killswitch:
            copy_into(system, KILLSWITCH_RULES)
            copy_into(system, KILLSWITCH_STATE)
            if not old_killswitch:
                notes.append("Le coupe-circuit VPN, absent de l'instantané, reste activé.")
        elif old_killswitch:
            notes.append("L'instantané réactive le coupe-circuit VPN.")
        configuration = in_system(system, CONF)
        if not configuration.exists():
            copy_into(system, CONF)
        core.ensure_directory(configuration.parent)
        configuration.write_text(conf_text(profile, killswitch or old_killswitch), encoding="utf-8")
        configuration.chmod(0o644)
        return notes
