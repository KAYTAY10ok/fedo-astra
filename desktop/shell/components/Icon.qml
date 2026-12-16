import QtQuick
import QtQuick.Shapes
import qs.services
import "../lib/icons.js" as Icons

Shape {
    id: root

    required property string name
    property real size: 18
    property color color: Theme.fg
    property real weight: 1.7

    implicitWidth: size
    implicitHeight: size
    preferredRendererType: Shape.CurveRenderer

    ShapePath {
        strokeColor: Theme.alpha(root.color, 0.28 * root.color.a)
        strokeWidth: root.weight * root.size / 24
        fillColor: "transparent"
        capStyle: ShapePath.RoundCap
        scale: Qt.size(root.size / 24, root.size / 24)

        PathSvg {
            path: Icons.ghostOf(root.name)
        }
    }

    ShapePath {
        strokeColor: root.color
        strokeWidth: root.weight * root.size / 24
        fillColor: "transparent"
        capStyle: ShapePath.RoundCap
        joinStyle: ShapePath.RoundJoin
        scale: Qt.size(root.size / 24, root.size / 24)

        PathSvg {
            path: Icons.strokeOf(root.name)
        }
    }

    ShapePath {
        strokeColor: "transparent"
        strokeWidth: -1
        fillColor: root.color
        fillRule: ShapePath.WindingFill
        scale: Qt.size(root.size / 24, root.size / 24)

        PathSvg {
            path: Icons.fillOf(root.name)
        }
    }
}
