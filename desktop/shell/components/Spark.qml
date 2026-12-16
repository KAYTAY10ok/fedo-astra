import QtQuick
import QtQuick.Shapes
import qs.services

// Filled sparkline. `values` are scaled to `max`, or to their own maximum when max is 0.
Item {
    id: root

    property var values: []
    property real max: 1
    property real floor: 1
    property int slots: SysInfo.historyLength
    property color color: Theme.accent
    property bool filled: true
    property real weight: 1.5

    implicitWidth: 120
    implicitHeight: 36
    clip: true

    readonly property string line: {
        const n = values.length;
        if (n < 2 || width <= 0)
            return "";
        const top = max > 0 ? max : Math.max(floor, ...values);
        const dx = width / (slots - 1);
        const usable = height - weight * 2;
        return values.map((v, i) => (i === 0 ? "M" : "L") + (width - (n - 1 - i) * dx).toFixed(1) + " " + (height - weight - Math.max(0, Math.min(1, v / top)) * usable).toFixed(1)).join("");
    }

    Shape {
        anchors.fill: parent
        visible: root.line !== ""
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeColor: "transparent"
            strokeWidth: -1
            fillGradient: LinearGradient {
                y1: 0
                y2: root.height

                GradientStop {
                    position: 0
                    color: Theme.alpha(root.color, root.filled ? 0.32 : 0)
                }

                GradientStop {
                    position: 1
                    color: Theme.alpha(root.color, root.filled ? 0.03 : 0)
                }
            }

            PathSvg {
                path: root.line === "" ? "" : root.line + "L" + root.width + " " + root.height + "L" + (root.width - (root.values.length - 1) * root.width / (root.slots - 1)).toFixed(1) + " " + root.height + "Z"
            }
        }

        ShapePath {
            strokeColor: root.color
            strokeWidth: root.weight
            fillColor: "transparent"
            joinStyle: ShapePath.RoundJoin

            PathSvg {
                path: root.line
            }
        }
    }
}
