pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import qs.popups

PopupSurface {
    id: root

    name: "notifications"
    cardWidth: 390
    cardHeight: Math.max(240, Math.min(maxCardHeight, header.height + 12 + list.contentHeight + padding * 2))
    Component.onCompleted: Notifs.clearPopups()
    Component.onDestruction: Notifs.markRead()

    PanelTitle {
        id: header

        text: "Notifications"
        page: "notifications"

        IconButton {
            size: 28
            icon: Notifs.dnd ? "bell-off" : "bell"
            active: Notifs.dnd
            tip: "Ne pas déranger"
            onClicked: Notifs.setDnd(!Notifs.dnd)
        }

        Btn {
            anchors.verticalCenter: parent.verticalCenter
            visible: Notifs.items.length > 0
            size: 28
            text: "Tout effacer"
            onClicked: Notifs.clear()
        }
    }

    ListView {
        id: list

        anchors.top: header.bottom
        anchors.topMargin: 12
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        clip: true
        spacing: 8
        boundsBehavior: Flickable.StopAtBounds
        model: Notifs.items
        delegate: NotificationCard {
            required property var modelData

            width: list.width
            entry: modelData
        }
    }

    Empty {
        anchors.centerIn: list
        visible: Notifs.items.length === 0
        icon: Notifs.dnd ? "bell-off" : "bell"
        text: Notifs.dnd ? "Ne pas déranger est activé" : "Aucune notification"
    }
}
