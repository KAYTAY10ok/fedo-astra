import QtQuick
import Quickshell.Wayland
import qs.services
import qs.components

BarPill {
    id: root

    property real maxWidth: 400
    readonly property var window: ToplevelManager.activeToplevel
    readonly property string title: window ? window.title || window.appId : ""

    name: "Fenêtre active"
    visible: Prefs.get("barTitle") && title !== "" && maxWidth > 120 && window.activated
    gap: 8
    sidePadding: capsule ? 14 : 8

    AppIcon {
        anchors.verticalCenter: parent.verticalCenter
        size: 16
        source: root.window ? Apps.iconFor(root.window.appId) : ""
        name: root.title
    }

    Txt {
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(implicitWidth, 360, root.maxWidth - 60)
        text: root.title
        size: 12
        font.weight: Font.Medium
    }
}
