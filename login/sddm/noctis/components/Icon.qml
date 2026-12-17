import QtQuick
import QtQuick.Shapes

// Line icons drawn on a 24 x 24 grid, so the theme needs no image plugin and stays sharp.
Item {
    id: icon

    property string name
    property color color: "#f2f2f2"
    property real size: 20
    property real weight: 1.7

    readonly property var drawings: ({
        "arrow": "M5 12H19M13 6L19 12L13 18",
        "check": "M5 12.5L10 17.5L19 7",
        "chevron": "M7 14.5L12 9.5L17 14.5",
        "eye": "M2.5 12C5 7.5 8.2 5.5 12 5.5S19 7.5 21.5 12C19 16.5 15.8 18.5 12 18.5S5 16.5 2.5 12ZM12 9A3 3 0 1 0 12 15A3 3 0 1 0 12 9Z",
        "eye-off": "M2.5 12C5 7.5 8.2 5.5 12 5.5S19 7.5 21.5 12C19 16.5 15.8 18.5 12 18.5S5 16.5 2.5 12ZM12 9A3 3 0 1 0 12 15A3 3 0 1 0 12 9ZM4.5 19.5L19.5 4.5",
        "keyboard": "M4.5 6.5H19.5A2 2 0 0 1 21.5 8.5V15.5A2 2 0 0 1 19.5 17.5H4.5A2 2 0 0 1 2.5 15.5V8.5A2 2 0 0 1 4.5 6.5ZM6.5 10.2H6.6M10.2 10.2H10.3M13.8 10.2H13.9M17.4 10.2H17.5M8 14H16",
        "power": "M12 3V11.5M6.9 6.4A8 8 0 1 0 17.1 6.4",
        "restart": "M19.5 12A7.5 7.5 0 1 1 16.9 6.3M17.4 2.8V6.8H13.4",
        "session": "M4.5 4.5H19.5A1.5 1.5 0 0 1 21 6V18A1.5 1.5 0 0 1 19.5 19.5H4.5A1.5 1.5 0 0 1 3 18V6A1.5 1.5 0 0 1 4.5 4.5ZM12.5 4.5V19.5M12.5 12H21",
        "spinner": "M12 4A8 8 0 0 1 20 12",
        "suspend": "M20 14.2A8.2 8.2 0 1 1 9.8 4A6.6 6.6 0 0 0 20 14.2Z",
        "user": "M12 4A4 4 0 1 0 12 12A4 4 0 1 0 12 4ZM4.5 20C5.3 16.6 8.3 15 12 15S18.7 16.6 19.5 20"
    })

    implicitWidth: size
    implicitHeight: size

    Shape {
        width: 24
        height: 24
        preferredRendererType: Shape.CurveRenderer
        transform: Scale {
            xScale: icon.size / 24
            yScale: icon.size / 24
        }

        ShapePath {
            strokeColor: icon.color
            strokeWidth: icon.weight
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin

            PathSvg {
                path: icon.drawings[icon.name] || ""
            }
        }
    }
}
