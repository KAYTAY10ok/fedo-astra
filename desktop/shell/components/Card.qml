import QtQuick
import qs.services

Rectangle {
    id: root

    property int padding: 16
    default property alias content: inner.data
    property alias inner: inner

    radius: Theme.radiusCard
    color: Theme.card
    border.width: 1
    border.color: Theme.line
    implicitWidth: inner.childrenRect.width + padding * 2
    implicitHeight: inner.childrenRect.height + padding * 2

    Item {
        id: inner

        anchors.fill: parent
        anchors.margins: root.padding
    }
}
