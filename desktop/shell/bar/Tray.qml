pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Services.SystemTray
import qs.services
import qs.components

BarPill {
    id: root

    name: "Zone de notification"
    visible: SystemTray.items.values.length > 0
    gap: 2
    sidePadding: 5

    Repeater {
        model: SystemTray.items

        Item {
            id: entry

            required property var modelData
            readonly property string tip: modelData.tooltipTitle || modelData.title || modelData.id

            width: 26
            height: 26
            Accessible.role: Accessible.Button
            Accessible.name: tip

            HoverFill {
                area: area
                radius: 13
            }

            AppIcon {
                anchors.centerIn: parent
                size: 17
                source: Apps.icon(entry.modelData.icon)
                name: entry.tip
            }

            MouseArea {
                id: area

                function menu(): void {
                    if (!entry.modelData.hasMenu)
                        return;
                    Ui.trayItem = entry.modelData;
                    Ui.open("tray", entry.QsWindow.window.screen, entry.mapToItem(null, entry.width / 2, 0).x);
                }

                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                onClicked: mouse => {
                    if (mouse.button === Qt.MiddleButton)
                        entry.modelData.secondaryActivate();
                    else if (mouse.button === Qt.RightButton || entry.modelData.onlyMenu)
                        menu();
                    else
                        entry.modelData.activate();
                }
                onWheel: wheel => entry.modelData.scroll(wheel.angleDelta.y, false)
            }

            Tip {
                text: entry.tip
                shown: area.containsMouse && Ui.active !== "tray"
            }
        }
    }
}
