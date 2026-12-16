pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../lib/sockets.js" as Sockets

// Live outgoing and incoming sockets. Refreshed only while it is on screen.
Column {
    id: root

    property int limit: 6
    property bool held: false
    readonly property var rows: Sockets.group(Security.connections)

    spacing: 3
    onVisibleChanged: sync()
    Component.onCompleted: sync()
    Component.onDestruction: {
        if (held)
            Security.connectionUsers--;
    }

    function sync(): void {
        if (visible === held)
            return;
        held = visible;
        Security.connectionUsers += held ? 1 : -1;
    }

    Repeater {
        model: root.rows.slice(0, root.limit)

        Item {
            id: row

            required property var modelData

            width: root.width
            height: 22

            Txt {
                id: owner

                anchors.verticalCenter: parent.verticalCenter
                width: parent.width * 0.34
                size: 12
                color: row.modelData.process ? Theme.fg : Theme.muted
                text: row.modelData.process || "système"
            }

            Txt {
                x: owner.width + 8
                width: parent.width - owner.width - 66
                anchors.verticalCenter: parent.verticalCenter
                kind: "mono"
                size: 11
                color: Theme.fgDim
                text: row.modelData.host + (row.modelData.port !== "*" ? ":" + row.modelData.port : "")
            }

            Txt {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                kind: "mono"
                size: 11
                color: Theme.muted
                text: row.modelData.protocol + (row.modelData.count > 1 ? " ×" + row.modelData.count : "")
            }
        }
    }

    Txt {
        visible: root.rows.length > root.limit
        kind: "caption"
        color: Theme.muted
        text: "et " + (root.rows.length - root.limit) + " autre(s)"
    }

    Txt {
        visible: Security.connectionsReady && root.rows.length === 0
        kind: "dim"
        text: "Aucune connexion active."
    }
}
