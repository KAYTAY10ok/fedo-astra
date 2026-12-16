pragma ComponentBehavior: Bound
import QtQuick
import qs.services

// Small drawing of how a layout arranges windows, with the gaps and radius of a profile.
Item {
    id: root

    property string layout: "dwindle"
    property bool floating: false
    property real gapIn: 2
    property real gapOut: 4
    property real rounding: 3
    property real stroke: 1
    property color fill: Theme.cardActive
    property color lines: Theme.lineStrong
    property real strength: 1

    readonly property var shapes: ({
        dwindle: [[0, 0, 0.5, 1], [0.5, 0, 0.5, 0.5], [0.5, 0.5, 0.25, 0.5], [0.75, 0.5, 0.25, 0.5]],
        master: [[0, 0, 0.58, 1], [0.58, 0, 0.42, 1 / 3], [0.58, 1 / 3, 0.42, 1 / 3], [0.58, 2 / 3, 0.42, 1 / 3]],
        scrolling: [[-0.32, 0, 0.5, 1], [0.18, 0, 0.5, 1], [0.68, 0, 0.5, 1]],
        monocle: [[0, 0, 1, 1]],
        floating: [[0.06, 0.1, 0.5, 0.58], [0.36, 0.28, 0.54, 0.6], [0.62, 0.06, 0.3, 0.36]]
    })
    readonly property var rects: shapes[floating ? "floating" : layout] || shapes.dwindle

    clip: true

    Repeater {
        model: root.rects

        Rectangle {
            required property var modelData
            readonly property real areaWidth: root.width - root.gapOut * 2
            readonly property real areaHeight: root.height - root.gapOut * 2

            x: root.gapOut + modelData[0] * areaWidth + (modelData[0] > 0 ? root.gapIn / 2 : 0)
            y: root.gapOut + modelData[1] * areaHeight + (modelData[1] > 0 ? root.gapIn / 2 : 0)
            width: modelData[2] * areaWidth - (modelData[0] > 0 ? root.gapIn / 2 : 0) - (modelData[0] + modelData[2] < 0.999 ? root.gapIn / 2 : 0)
            height: modelData[3] * areaHeight - (modelData[1] > 0 ? root.gapIn / 2 : 0) - (modelData[1] + modelData[3] < 0.999 ? root.gapIn / 2 : 0)
            radius: Math.min(root.rounding, height / 2)
            color: root.fill
            opacity: root.strength
            border.width: root.stroke
            border.color: root.lines
        }
    }
}
