import QtQuick
import qs.services

// Thin horizontal progress bar.
Rectangle {
    id: root

    property real value: 0
    property color fill: value > 0.92 ? Theme.danger : Theme.accent

    implicitWidth: 120
    implicitHeight: 5
    radius: height / 2
    color: Theme.cardActive

    Rectangle {
        height: parent.height
        radius: parent.radius
        color: root.fill
        width: Math.max(root.value > 0 ? height : 0, parent.width * Math.max(0, Math.min(1, root.value)))

        Behavior on width {
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }
    }
}
