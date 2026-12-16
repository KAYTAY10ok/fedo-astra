import QtQuick
import Quickshell
import qs.services
import qs.components

// One indicator inside a pill: glyph and optional short label, opening a popover.
Item {
    id: root

    property string icon: ""
    property string label: ""
    property string tip: ""
    property string popup: ""
    property color tint: Theme.fg
    property int badge: 0
    default property alias extra: slot.data
    readonly property bool active: popup !== "" && Ui.active === popup && Ui.screen === screen
    readonly property var screen: QsWindow.window ? QsWindow.window.screen : null
    signal clicked
    signal secondaryClicked
    signal wheeled(real delta)

    function centerX(): real {
        return mapToItem(null, width / 2, 0).x;
    }

    implicitWidth: Math.max(26, row.implicitWidth + 12)
    implicitHeight: ShellState.bar.style === "minimal" ? 22 : 26
    activeFocusOnTab: false
    Accessible.role: Accessible.Button
    Accessible.name: tip
    Accessible.onPressAction: clicked()
    onClicked: {
        if (popup !== "")
            Ui.toggle(popup, screen, centerX());
    }

    Connections {
        target: Ui
        enabled: root.popup !== "" && root.visible

        function onLocate(name: string): void {
            if (name === root.popup && Ui.screen === root.screen)
                Ui.anchorX = root.centerX();
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: ShellState.bar.style === "floating" ? height / 2 : Theme.radius - 2
        color: root.active ? Theme.cardActive : "transparent"

        HoverFill {
            area: area
        }
    }

    Row {
        id: row

        anchors.centerIn: parent
        spacing: 6

        Icon {
            visible: root.icon !== ""
            anchors.verticalCenter: parent.verticalCenter
            name: root.icon || "info"
            size: 17
            color: root.tint
        }

        Item {
            id: slot

            visible: children.length > 0
            width: childrenRect.width
            height: childrenRect.height
            anchors.verticalCenter: parent.verticalCenter
        }

        Txt {
            anchors.verticalCenter: parent.verticalCenter
            visible: text !== ""
            size: 12
            font.weight: Font.Medium
            color: root.tint
            text: root.label
        }
    }

    Rectangle {
        visible: root.badge > 0
        x: parent.width / 2 + 3
        y: 3
        width: 7
        height: 7
        radius: 3.5
        color: Theme.accent
        border.width: 1
        border.color: Theme.bg
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: mouse => mouse.button === Qt.RightButton ? root.secondaryClicked() : root.clicked()
        onWheel: wheel => root.wheeled(wheel.angleDelta.y)
    }

    Tip {
        text: root.tip
        shown: area.containsMouse && !root.active
    }
}
