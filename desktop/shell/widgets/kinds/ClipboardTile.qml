pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import Quickshell.Io

// Recent clipboard entries. "wl-paste --watch" signals changes, so nothing is polled.
Tile {
    id: root

    icon: "clipboard"
    title: "Presse-papiers"
    onLiveChanged: {
        if (live)
            Clipboard.refresh();
    }
    Component.onCompleted: Clipboard.refresh()

    Process {
        command: ["wl-paste", "--watch", "echo"]
        running: root.live
        stdout: SplitParser {
            onRead: settle.restart()
        }
    }

    Timer {
        id: settle

        // Leaves cliphist the time to store the new entry.
        interval: 400
        onTriggered: Clipboard.refresh()
    }

    Column {
        width: parent.width

        Repeater {
            model: Clipboard.items.slice(0, Math.max(1, Math.floor(root.body.height / 28)))

            Item {
                id: row

                required property var modelData

                width: root.body.width
                height: 28

                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: 5
                    color: area.containsMouse ? Theme.cardHover : "transparent"
                }

                Icon {
                    id: glyph

                    x: 6
                    anchors.verticalCenter: parent.verticalCenter
                    name: row.modelData.image ? "image" : "copy"
                    size: 13
                    color: Theme.fgDim
                }

                Txt {
                    anchors.left: glyph.right
                    anchors.leftMargin: 9
                    anchors.right: parent.right
                    anchors.rightMargin: 6
                    anchors.verticalCenter: parent.verticalCenter
                    size: 12
                    text: row.modelData.text.replace(/\s+/g, " ")
                }

                MouseArea {
                    id: area

                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Clipboard.copy(row.modelData)
                }
            }
        }
    }

    Txt {
        anchors.fill: parent
        visible: Clipboard.items.length === 0
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
        kind: "caption"
        text: Clipboard.available ? "L'historique est vide." : "cliphist n'est pas installé."
    }
}
