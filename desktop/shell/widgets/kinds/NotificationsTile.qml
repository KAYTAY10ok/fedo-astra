pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    icon: Notifs.dnd ? "bell-off" : "bell"
    title: "Notifications"
    note: Notifs.items.length > 0 ? String(Notifs.items.length) : ""

    ListView {
        anchors.fill: parent
        clip: true
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        spacing: 4
        model: Notifs.items.slice(0, 20)

        delegate: Item {
            id: row

            required property var modelData

            width: ListView.view.width
            height: 42

            Column {
                anchors.left: parent.left
                anchors.right: when.left
                anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1

                Txt {
                    width: parent.width
                    size: 12
                    font.weight: Font.Medium
                    color: row.modelData.critical ? Theme.danger : Theme.fg
                    text: row.modelData.summary || row.modelData.app
                }

                Txt {
                    width: parent.width
                    kind: "caption"
                    text: (row.modelData.body || row.modelData.app).replace(/\n/g, " ")
                }
            }

            Txt {
                id: when

                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                kind: "caption"
                color: Theme.muted
                text: Clock.ago(row.modelData.time)
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (!Notifs.activate(row.modelData))
                        Ui.toggle("notifications", null, -1);
                }
            }
        }
    }

    Txt {
        anchors.centerIn: parent
        visible: Notifs.items.length === 0
        kind: "caption"
        text: "Aucune notification"
    }
}
