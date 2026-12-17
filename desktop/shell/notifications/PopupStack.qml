pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components

// Transient stack in a corner of the focused screen. Mapped only while it has something to show.
PanelWindow {
    id: root

    readonly property bool onRight: Prefs.get("notificationSide") !== "left"

    screen: Ui.focusedScreen
    color: "transparent"
    implicitWidth: 388
    implicitHeight: Math.max(1, stack.implicitHeight + 24)
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-notifications"
    mask: Region {
        item: stack
    }

    anchors {
        top: true
        right: root.onRight
        left: !root.onRight
    }

    margins {
        top: ShellState.bar.position === "bottom" ? 4 : ShellState.barExtent + 2
    }

    Column {
        id: stack

        x: 14
        y: 8
        width: parent.width - 28
        spacing: 10

        Repeater {
            model: ScriptModel {
                values: Toasts.items
                objectProp: "id"
            }

            Rectangle {
                id: toast

                required property var modelData

                width: stack.width
                implicitHeight: lines.implicitHeight + 22
                radius: Theme.radiusCard
                color: Theme.panel
                border.width: 1
                border.color: modelData.kind === "error" ? Theme.alpha(Theme.danger, 0.55) : Theme.line

                Icon {
                    x: 14
                    y: 13
                    size: 18
                    name: toast.modelData.kind === "error" ? "warning" : toast.modelData.kind === "ok" ? "check" : "info"
                    color: toast.modelData.kind === "error" ? Theme.danger : toast.modelData.kind === "ok" ? Theme.ok : Theme.fg
                }

                Column {
                    id: lines

                    x: 44
                    y: 11
                    width: parent.width - 58
                    spacing: 3

                    Txt {
                        width: parent.width
                        font.weight: Font.DemiBold
                        wrapMode: Text.Wrap
                        text: toast.modelData.title
                    }

                    Txt {
                        width: parent.width
                        visible: text !== ""
                        kind: "dim"
                        size: 12
                        wrapMode: Text.Wrap
                        maximumLineCount: 6
                        text: toast.modelData.body
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Toasts.dismiss(toast.modelData.id)
                }
            }
        }

        Repeater {
            model: ScriptModel {
                values: Notifs.popups
                objectProp: "key"
            }

            NotificationCard {
                id: card

                required property var modelData

                width: stack.width
                popup: true
                entry: modelData
                // A replaced notification is shown for its full time again.
                onEntryChanged: {
                    if (expiry.running)
                        expiry.restart();
                }

                // expireTimeout is in milliseconds: -1 leaves the choice to us, 0 means never.
                // Critical notifications stay until they are dismissed, as the specification asks.
                Timer {
                    id: expiry

                    readonly property real asked: card.entry.live ? card.entry.live.expireTimeout : -1

                    interval: asked > 0 ? asked : Prefs.get("notificationSeconds") * 1000
                    running: !card.entry.critical && asked !== 0 && !card.hovered
                    onTriggered: Notifs.hidePopup(card.entry.key)
                }
            }
        }
    }
}
