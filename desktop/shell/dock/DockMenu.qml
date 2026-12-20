pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components

// Right-click menu of a dock icon, in a popup surface that closes with the pointer grab.
PopupWindow {
    id: root

    required property var dock
    readonly property var item: dock.menuFor ? dock.menuFor.item : null
    readonly property var point: dock.menuFor ? dock.menuFor.at : Qt.point(0, 0)
    // Clears the plate and a magnified tile.
    readonly property real clearance: dock.unit / 2 + dock.pad + dock.unit * dock.growth + 4

    function close(): void {
        dock.menuFor = null;
    }

    grabFocus: true
    visible: true
    color: "transparent"
    implicitWidth: 240
    implicitHeight: column.implicitHeight + 12
    onVisibleChanged: {
        if (!visible)
            close();
    }
    anchor.window: dock
    anchor.rect.x: dock.side === "left" ? point.x + clearance : dock.side === "right" ? point.x - clearance : point.x
    anchor.rect.y: dock.vertical ? point.y : point.y - clearance
    anchor.edges: dock.side === "left" ? Edges.Right : dock.side === "right" ? Edges.Left : Edges.Top
    anchor.gravity: dock.side === "left" ? Edges.Right : dock.side === "right" ? Edges.Left : Edges.Top

    component Line: ListRow {
        width: column.width
        implicitHeight: 32
    }

    Rectangle {
        anchors.fill: parent
        radius: Theme.radiusCard
        color: Theme.alpha(Theme.bgAlt, 0.97)
        border.width: 1
        border.color: Theme.line

        Column {
            id: column

            x: 6
            y: 6
            width: parent.width - 12

            Repeater {
                model: root.item ? root.item.windows : []

                Line {
                    required property var modelData

                    icon: "window"
                    title: modelData.title || modelData.appId
                    onClicked: {
                        modelData.activate();
                        root.close();
                    }
                }
            }

            Rectangle {
                visible: root.item !== null && root.item.windows.length > 0
                x: 8
                width: parent.width - 16
                height: 1
                color: Theme.line
            }

            Line {
                visible: root.item !== null && root.item.entry !== null
                icon: "plus"
                title: root.item && root.item.windows.length > 0 ? "Nouvelle fenêtre" : "Ouvrir"
                onClicked: {
                    Apps.launch(root.item.entry);
                    root.close();
                }
            }

            Repeater {
                model: root.item && root.item.entry ? root.item.entry.actions : []

                Line {
                    required property var modelData

                    icon: "right"
                    title: modelData.name
                    onClicked: {
                        modelData.execute();
                        root.close();
                    }
                }
            }

            Line {
                visible: root.item !== null && root.item.entry !== null
                icon: "pin"
                title: root.item && root.item.pinned ? "Retirer du Dock" : "Garder dans le Dock"
                onClicked: {
                    root.dock.setPinned(root.item, !root.item.pinned);
                    root.close();
                }
            }

            Line {
                visible: root.item !== null && root.item.windows.length > 0
                icon: "close"
                title: root.item && root.item.windows.length > 1 ? "Fermer les " + root.item.windows.length + " fenêtres" : "Fermer"
                onClicked: {
                    for (const window of root.item.windows)
                        window.close();
                    root.close();
                }
            }
        }
    }
}
