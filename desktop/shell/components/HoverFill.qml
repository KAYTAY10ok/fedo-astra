import QtQuick
import qs.services

// Pointer feedback shared by every clickable surface.
Rectangle {
    id: root

    required property MouseArea area

    anchors.fill: parent
    radius: (parent as Rectangle)?.radius ?? Theme.radius
    color: !area.enabled || !enabled ? "transparent" : area.pressed ? Theme.cardActive : area.containsMouse ? Theme.cardHover : "transparent"

    Behavior on color {
        ColorAnimation {
            duration: Theme.fast
        }
    }
}
