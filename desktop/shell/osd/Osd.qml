import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components

// Volume and brightness feedback. The controller lives in services/OsdState.qml.
PanelWindow {
    id: root

    screen: Ui.focusedScreen
    color: "transparent"
    implicitWidth: 284
    implicitHeight: 60
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-osd"
    mask: Region {}

    anchors.bottom: true
    margins.bottom: 110

    Rectangle {
        anchors.fill: parent
        anchors.margins: 2
        radius: height / 2
        color: Theme.panel
        border.width: 1
        border.color: Theme.line
        opacity: OsdState.shown ? 1 : 0
        scale: OsdState.shown ? 1 : 0.96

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

        Icon {
            x: 22
            anchors.verticalCenter: parent.verticalCenter
            size: 22
            name: OsdState.icon
        }

        Meter {
            x: 58
            width: 148
            height: 6
            anchors.verticalCenter: parent.verticalCenter
            value: OsdState.value
            fill: OsdState.muted ? Theme.muted : Theme.accent
        }

        Txt {
            anchors.right: parent.right
            anchors.rightMargin: 22
            anchors.verticalCenter: parent.verticalCenter
            kind: "mono"
            size: 13
            text: Units.percent(OsdState.value)
        }
    }
}
