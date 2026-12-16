import QtQuick
import QtQuick.Shapes
import qs.services

Shape {
    id: root

    property real size: 18
    property color color: Theme.fg

    implicitWidth: size
    implicitHeight: size
    preferredRendererType: Shape.CurveRenderer

    ShapePath {
        strokeColor: root.color
        strokeWidth: Math.max(1.5, root.size / 10)
        fillColor: "transparent"
        capStyle: ShapePath.RoundCap

        PathAngleArc {
            centerX: root.size / 2
            centerY: root.size / 2
            radiusX: root.size / 2 - 1.5
            radiusY: root.size / 2 - 1.5
            startAngle: 0
            sweepAngle: 270
        }
    }

    RotationAnimation on rotation {
        running: root.visible && Theme.animated
        from: 0
        to: 360
        duration: 900
        loops: Animation.Infinite
    }
}
