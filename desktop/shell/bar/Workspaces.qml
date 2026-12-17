pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Hyprland
import qs.services
import qs.components

BarPill {
    id: root

    required property var screen
    readonly property var monitor: Hyprland.monitors.values.find(m => m.name === screen?.name) || null
    readonly property var existing: Hyprland.workspaces.values.filter(w => w.id > 0 && (!w.monitor || !monitor || w.monitor === monitor))
    readonly property int activeId: monitor && monitor.activeWorkspace ? monitor.activeWorkspace.id : 1
    // At least four slots, plus every workspace in use on this monitor.
    readonly property var ids: {
        const set = new Set(existing.map(w => w.id));
        set.add(activeId);
        if (Quickshell.screens.length < 2) {
            for (let i = 1; i <= 4; i++)
                set.add(i);
        }
        return [...set].sort((a, b) => a - b);
    }

    name: "Espaces de travail"
    visible: Hypr.available
    sidePadding: capsule ? 5 : 2
    gap: 3
    onWheeled: delta => {
        const at = ids.indexOf(activeId) + (delta < 0 ? 1 : -1);
        if (ids[at] !== undefined)
            Hypr.focusWorkspace(ids[at]);
    }

    Repeater {
        model: root.ids

        Rectangle {
            id: slot

            required property int modelData
            readonly property var workspace: root.existing.find(w => w.id === modelData) || null
            readonly property bool current: modelData === root.activeId
            readonly property bool occupied: workspace !== null && workspace.toplevels.values.length > 0

            width: current ? 34 : 24
            height: root.capsule ? 24 : 20
            radius: root.capsule ? 12 : Theme.radius - 2
            color: current ? Theme.accent : workspace && workspace.urgent ? Theme.alpha(Theme.danger, 0.35) : "transparent"
            Accessible.role: Accessible.Button
            Accessible.name: "Espace " + modelData

            Behavior on width {
                NumberAnimation {
                    duration: Theme.normal
                    easing.type: Easing.OutCubic
                }
            }

            HoverFill {
                area: area
                visible: !slot.current
            }

            Txt {
                anchors.centerIn: parent
                size: 12
                font.weight: slot.current ? Font.Bold : Font.Medium
                color: slot.current ? Theme.accentFg : slot.occupied ? Theme.fg : Theme.muted
                text: slot.modelData
            }

            MouseArea {
                id: area

                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: Hypr.focusWorkspace(slot.modelData)
                onWheel: wheel => root.wheeled(wheel.angleDelta.y)
            }
        }
    }
}
