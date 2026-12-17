import QtQuick
import qs.services
import qs.components

StatusTile {
    readonly property bool on: Security.state.firewall === "running"

    symbol: !Security.known ? "shield" : on ? "shield-check" : "shield-off"
    name: "Pare-feu"
    status: Security.cut ? "Tout est coupé" : !Security.known ? "État inconnu" : on ? "Actif" : "Inactif"
    tone: !Security.known ? Theme.fgDim : on ? Theme.fg : Theme.danger
}
