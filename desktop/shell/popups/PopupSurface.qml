import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components

// Popover hanging from the bar. The surface covers the screen to catch outside clicks, but its
// input region leaves the bar free so that another indicator can be opened directly.
PanelWindow {
    id: root

    required property string name
    property real cardWidth: 360
    property real cardHeight: body.childrenRect.height + padding * 2
    property int padding: 16
    property bool centered: false
    property bool up: false
    default property alias content: body.data
    readonly property real maxCardHeight: height - ShellState.barExtent - 24
    readonly property bool below: ShellState.bar.position !== "bottom"

    screen: Ui.screen
    visible: true
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-popup"
    WlrLayershell.keyboardFocus: up ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    mask: Region {
        y: root.below ? ShellState.barExtent : 0
        width: root.up ? root.width : 0
        height: root.up ? root.height - ShellState.barExtent : 0
    }
    Component.onCompleted: up = Qt.binding(() => Ui.active === root.name)

    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.AllButtons
        onPressed: Ui.close()
    }

    Rectangle {
        id: card

        readonly property real margin: ShellState.bar.style === "floating" ? 10 : 6

        width: root.cardWidth
        height: Math.min(root.cardHeight, root.maxCardHeight)
        x: root.centered || Ui.anchorX < 0 ? root.centered || Ui.anchorX >= 0 ? (root.width - width) / 2 : root.width - width - margin : Math.max(margin, Math.min(root.width - width - margin, Ui.anchorX - width / 2))
        y: root.below ? ShellState.barExtent + 6 : root.height - height - ShellState.barExtent - 6
        radius: Theme.radiusPanel
        color: Theme.panel
        border.width: 1
        border.color: Theme.line
        opacity: root.up ? 1 : 0
        clip: true
        transformOrigin: root.below ? Item.Top : Item.Bottom
        scale: root.up ? 1 : 0.97

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.fast
            }
        }

        Behavior on scale {
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        Behavior on height {
            enabled: root.up
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
        }

        FocusScope {
            id: body

            x: root.padding
            y: root.padding
            width: parent.width - root.padding * 2
            height: parent.height - root.padding * 2
            focus: true
            Keys.onEscapePressed: Ui.close()
        }
    }
}
