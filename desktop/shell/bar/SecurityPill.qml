import QtQuick
import qs.services
import qs.components

// Always visible, whatever the bar style: security level, VPN and emergency cut.
BarPill {
    id: root

    name: "Sécurité"
    gap: 0
    sidePadding: capsule ? 4 : 2

    BarIcon {
        icon: Security.icon
        label: Security.cut ? "Coupé" : Security.vpn.active ? "VPN" : Security.level === "daily" ? "" : Security.level === "lockdown" ? "Verrouillé" : "Sécurisé"
        tip: "Sécurité : " + Security.levelName + (Security.vpn.active ? " · VPN " + Security.vpn.name : "") + (Security.alerts.length > 0 ? " · " + Security.alerts.length + " alerte(s)" : "")
        popup: "security"
        tint: Security.cut || Security.alarming ? Theme.danger : Theme.fg
    }
}
