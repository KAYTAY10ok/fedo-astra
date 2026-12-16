import QtQuick
import qs.services
import qs.components
import qs.securitycenter

Tile {
    id: root

    icon: "globe"
    title: "Connexions actives"
    note: Security.connectionsReady ? String(Security.connections.length) : ""

    ConnectionList {
        width: parent.width
        visible: root.live
        limit: Math.max(1, Math.floor((root.body.height - 16) / 25))
    }
}
