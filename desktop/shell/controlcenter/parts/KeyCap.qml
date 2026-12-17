import QtQuick
import qs.services
import qs.components

// One key of a shortcut.
Rectangle {
    id: root

    property string text: ""

    width: Math.max(26, cap.implicitWidth + 16)
    height: 24
    radius: 6
    color: Theme.cardHover
    border.width: 1
    border.color: Theme.lineStrong

    Txt {
        id: cap

        anchors.centerIn: parent
        size: 11
        font.weight: Font.Medium
        text: root.text
    }
}
