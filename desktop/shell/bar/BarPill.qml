import QtQuick
import qs.services
import qs.components

// Group of indicators. Draws its own capsule in the floating style only.
Item {
    id: root

    property string name: ""
    property bool interactive: false
    property bool active: false
    property real gap: 8
    property real sidePadding: ShellState.bar.style === "floating" ? 12 : 8
    readonly property bool capsule: ShellState.bar.style === "floating"
    readonly property bool hovered: area.containsMouse
    default property alias content: row.data
    signal clicked(var mouse)
    signal wheeled(real delta)

    function centerX(): real {
        return mapToItem(null, width / 2, 0).x;
    }

    implicitWidth: row.implicitWidth + sidePadding * 2
    implicitHeight: ShellState.bar.style === "floating" ? 34 : ShellState.bar.style === "minimal" ? 22 : 26
    Accessible.role: interactive ? Accessible.Button : Accessible.Grouping
    Accessible.name: name

    Rectangle {
        id: face

        anchors.fill: parent
        radius: root.capsule ? height / 2 : Theme.radius - 2
        color: root.capsule ? Theme.alpha(Theme.bg, Math.min(1, Prefs.get("panelOpacity") * 0.9)) : "transparent"
        border.width: root.capsule ? 1 : 0
        border.color: root.active ? Theme.lineStrong : Theme.line

        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            visible: root.active
            color: Theme.cardHover
        }

        HoverFill {
            area: area
        }
    }

    MouseArea {
        id: area

        anchors.fill: parent
        enabled: root.interactive
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        cursorShape: root.interactive ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: mouse => root.clicked(mouse)
        onWheel: wheel => root.wheeled(wheel.angleDelta.y)
    }

    Row {
        id: row

        anchors.centerIn: parent
        spacing: root.gap
    }
}
