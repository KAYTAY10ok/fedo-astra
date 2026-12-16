pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    readonly property int line: 22

    icon: "list"
    title: "Processus"
    note: root.width > 250 ? "processeur   mémoire" : "processeur"

    Monitor {
        topics: ["procs"]
        active: root.live
    }

    Column {
        width: parent.width

        Repeater {
            model: SysInfo.processes.slice(0, Math.max(1, Math.floor(root.body.height / root.line)))

            Item {
                id: row

                required property var modelData

                width: root.body.width
                height: root.line

                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 140
                    size: 12
                    text: row.modelData.name
                }

                Txt {
                    anchors.right: rss.visible ? rss.left : parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    kind: "mono"
                    size: 11
                    color: row.modelData.cpu > 0.5 ? Theme.fg : Theme.fgDim
                    text: (row.modelData.cpu * 100).toFixed(1).replace(".", ",") + " %"
                }

                Txt {
                    id: rss

                    visible: root.width > 250
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    width: 72
                    horizontalAlignment: Text.AlignRight
                    kind: "mono"
                    size: 11
                    color: Theme.fgDim
                    text: Units.bytes(row.modelData.rss)
                }
            }
        }
    }
}
