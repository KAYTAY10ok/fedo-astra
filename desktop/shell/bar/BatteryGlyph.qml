import QtQuick
import qs.services
import qs.components

Item {
    id: root

    property color color: Battery.low ? Theme.danger : Theme.fg

    width: 25
    height: 12

    Rectangle {
        width: 22
        height: 12
        radius: 3.5
        color: "transparent"
        border.width: 1
        border.color: Theme.alpha(root.color, 0.6)

        Rectangle {
            x: 2
            y: 2
            height: 8
            radius: 2
            width: Math.max(2, 18 * Battery.level)
            color: root.color
        }
    }

    Rectangle {
        x: 23
        y: 4
        width: 2
        height: 4
        radius: 1
        color: Theme.alpha(root.color, 0.6)
    }

    Icon {
        visible: Battery.charging
        x: 5
        y: 0
        size: 12
        weight: 3
        name: "bolt"
        color: Battery.level > 0.45 ? Theme.bg : root.color
    }
}
