import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    inset: 14

    MonthView {
        anchors.horizontalCenter: parent.horizontalCenter
        cell: Math.max(24, Math.min(44, root.body.width / 7, (root.body.height - 62) / 6))
    }
}
