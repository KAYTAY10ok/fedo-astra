import QtQuick
import qs.services
import qs.components

StatusTile {
    readonly property bool enforcing: Security.state.selinux === "enforcing"

    symbol: !Security.known ? "shield" : enforcing ? "shield-lock" : "shield-alert"
    name: "SELinux"
    status: !Security.known ? "État inconnu" : enforcing ? "Appliqué" : Security.state.selinux === "permissive" ? "Permissif : non appliqué" : "Désactivé"
    tone: !Security.known ? Theme.fgDim : enforcing ? Theme.fg : Theme.danger
}
