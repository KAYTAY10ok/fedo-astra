import QtQuick
import qs.services
import qs.components
import qs.securitycenter

Tile {
    id: root

    icon: "globe"
    title: "Connexions actives"
    note: Security.connectionsReady ? String(Security.connections.length) : ""

    readonly property bool idle: Security.connectionsReady && Security.connections.length === 0

    Txt {
        anchors.centerIn: parent
        visible: root.idle
        kind: "caption"
        text: "Aucune connexion active."
    }

    ConnectionList {
        width: parent.width
        visible: root.live
        opacity: root.idle ? 0 : 1
        limit: Math.max(1, Math.floor((root.body.height - 16) / 25))
    }
}
