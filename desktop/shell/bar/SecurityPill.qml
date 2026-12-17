import QtQuick
import qs.services

// Always visible, whatever the bar style: security level, VPN and emergency cut.
BarPill {
    id: root

    name: "Sécurité"
    gap: 0
    sidePadding: capsule ? 4 : 2

    BarIcon {
        icon: Security.icon
        label: Security.cut ? "Réseau coupé" : Security.degraded.length > 0 ? "Incomplet" : Security.level === "lockdown" ? "Verrouillé" : Security.level === "secure-network" ? "Sécurisé" : screen && screen.width >= 1600 ? "Quotidien" : ""
        tip: "Sécurité : " + Security.levelName + (Security.vpn.active ? " · VPN " + Security.vpn.name : "") + (Security.alerts.length > 0 ? " · " + Security.alerts.length + " alerte(s)" : "")
        popup: "security"
        tint: Security.cut || Security.alarming ? Theme.danger : Theme.fg
    }

    BarIcon {
        visible: Security.vpn.active === true
        icon: "key"
        tip: "VPN actif : " + Security.vpn.name + (Security.vpn.killswitch ? " · coupure automatique" : "")
        onClicked: Ui.toggle("security", screen, centerX())
    }
}
