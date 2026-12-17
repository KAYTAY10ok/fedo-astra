pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// One notification, in the popup stack or in the history.
Rectangle {
    id: root

    required property var entry
    property bool popup: false
    property bool expanded: false
    readonly property var actions: entry.live ? entry.live.actions.filter(a => a.identifier !== "default") : []
    // "notify-send -i name" arrives as a picture too.
    readonly property bool named: String(entry.image || "").startsWith("image://icon/")
    readonly property string picture: named ? "" : entry.image || ""
    readonly property bool hovered: hover.hovered

    implicitHeight: content.implicitHeight + 24
    radius: Theme.radiusCard
    color: popup ? Theme.panel : Theme.card
    border.width: 1
    border.color: entry.critical ? Theme.alpha(Theme.danger, 0.6) : Theme.line

    HoverHandler {
        id: hover
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: mouse => {
            if (mouse.button === Qt.MiddleButton)
                Notifs.dismiss(root.entry.key);
            else if (!Notifs.activate(root.entry))
                root.expanded = !root.expanded;
        }
    }

    Item {
        id: content

        x: 14
        y: 12
        width: parent.width - 28
        implicitHeight: Math.max(icon.height, text.implicitHeight)

        Item {
            id: icon

            width: 36
            height: 36

            Cover {
                anchors.fill: parent
                visible: root.picture !== ""
                source: root.picture
                fallback: "bell"
            }

            AppIcon {
                anchors.fill: parent
                visible: root.picture === ""
                size: 36
                source: (root.named ? Apps.icon(root.entry.image) : "") || Apps.icon(root.entry.icon) || (root.entry.app ? Apps.icon(root.entry.app.toLowerCase()) : "")
                name: root.entry.app
            }
        }

        Column {
            id: text

            anchors.left: icon.right
            anchors.leftMargin: 12
            anchors.right: parent.right
            spacing: 3

            Item {
                width: parent.width
                height: 16

                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 100
                    kind: "caption"
                    text: root.entry.app
                }

                Txt {
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !close.visible
                    kind: "caption"
                    color: Theme.muted
                    text: Clock.ago(root.entry.time)
                }

                IconButton {
                    id: close

                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    visible: root.hovered
                    size: 22
                    icon: "close"
                    tip: "Fermer"
                    onClicked: Notifs.dismiss(root.entry.key)
                }
            }

            Txt {
                width: parent.width
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
                maximumLineCount: 2
                text: root.entry.summary
            }

            Txt {
                width: parent.width
                visible: text !== ""
                kind: "dim"
                size: 12
                lineHeight: 1.15
                wrapMode: Text.Wrap
                maximumLineCount: root.expanded ? 14 : 3
                text: root.entry.body
            }

            Flow {
                width: parent.width
                visible: root.actions.length > 0
                spacing: 6
                topPadding: 5

                Repeater {
                    model: root.actions

                    Btn {
                        required property var modelData

                        size: 28
                        text: modelData.text
                        onClicked: Notifs.invoke(root.entry, modelData)
                    }
                }
            }
        }
    }
}
