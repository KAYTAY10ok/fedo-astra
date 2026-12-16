import QtQuick
import QtQuick.Shapes
import qs.services

// Ring gauge with a value in the middle and a caption below it.
Item {
    id: root

    property real value: 0
    property real size: 72
    property string text: Units.percent(value)
    property string caption: ""
    property string icon: ""
    property color color: value > 0.9 ? Theme.danger : Theme.accent
    property real shown: value
    readonly property real stroke: Math.max(3, size / 15)

    implicitWidth: size
    implicitHeight: size + (caption !== "" ? 22 : 0)

    Behavior on shown {
        NumberAnimation {
            duration: Theme.slow
            easing.type: Easing.OutCubic
        }
    }

    Shape {
        width: root.size
        height: root.size
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeColor: Theme.cardActive
            strokeWidth: root.stroke
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap

            PathAngleArc {
                centerX: root.size / 2
                centerY: root.size / 2
                radiusX: (root.size - root.stroke) / 2
                radiusY: (root.size - root.stroke) / 2
                startAngle: 135
                sweepAngle: 270
            }
        }

        ShapePath {
            strokeColor: root.shown > 0.002 ? root.color : "transparent"
            strokeWidth: root.stroke
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap

            PathAngleArc {
                centerX: root.size / 2
                centerY: root.size / 2
                radiusX: (root.size - root.stroke) / 2
                radiusY: (root.size - root.stroke) / 2
                startAngle: 135
                sweepAngle: 270 * Math.max(0, Math.min(1, root.shown))
            }
        }
    }

    Column {
        width: root.size
        y: (root.size - height) / 2
        spacing: 1

        Icon {
            visible: root.icon !== ""
            anchors.horizontalCenter: parent.horizontalCenter
            name: root.icon || "cpu"
            size: root.size * 0.22
            color: Theme.fgDim
        }

        Txt {
            anchors.horizontalCenter: parent.horizontalCenter
            kind: "mono"
            size: Math.round(root.size * 0.19)
            text: root.text
            font.weight: Font.DemiBold
        }
    }

    Txt {
        visible: root.caption !== ""
        kind: "caption"
        width: root.size
        y: root.size + 4
        horizontalAlignment: Text.AlignHCenter
        text: root.caption
    }
}
