import QtQuick
import qs.services
import qs.components

StatusTile {
    symbol: "key"
    name: Security.vpn.killswitch ? "VPN · coupure armée" : "VPN"
    status: !Security.known ? "État inconnu" : Security.vpn.active ? Security.vpn.name || "Connecté" : "Déconnecté"
    tone: Security.vpn.active ? Theme.fg : Security.vpn.killswitch ? Theme.warning : Theme.fgDim
}
