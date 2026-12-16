import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components

PanelWindow {
    id: root

    required property var modelData
    readonly property string style: ShellState.bar.style
    readonly property bool floating: style === "floating"
    readonly property bool minimal: style === "minimal"
    readonly property bool atBottom: ShellState.bar.position === "bottom"
    readonly property bool autohide: ShellState.bar.autohide || Ui.barHidden
    readonly property bool revealed: !autohide || hover.hovered || (Ui.active !== "" && Ui.screen === screen)
    readonly property int extent: ShellState.barExtent
    readonly property string center: ShellState.bar.center

    screen: modelData
    implicitHeight: extent
    color: "transparent"
    exclusiveZone: autohide ? 0 : extent
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.namespace: "noctis-bar"
    mask: Region {
        y: root.revealed ? 0 : root.atBottom ? root.height - 2 : 0
        width: root.width
        height: root.revealed ? root.height : 2
    }

    anchors {
        top: !root.atBottom
        bottom: root.atBottom
        left: true
        right: true
    }

    HoverHandler {
        id: hover
    }

    Item {
        id: strip

        width: parent.width
        height: parent.height
        y: root.revealed ? 0 : root.atBottom ? height : -height
        opacity: root.revealed ? 1 : 0

        Behavior on y {
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }

        Rectangle {
            anchors.fill: parent
            visible: !root.floating
            color: Theme.alpha(Theme.bg, root.minimal ? Theme.panelOpacity * (Theme.dark ? 0.7 : 0.92) : Theme.panelOpacity)

            Rectangle {
                width: parent.width
                height: 1
                y: root.atBottom ? 0 : parent.height - 1
                visible: !root.minimal
                color: Theme.line
            }
        }

        Item {
            id: lane

            anchors.fill: parent
            anchors.topMargin: root.floating && !root.atBottom ? 10 : 0
            anchors.bottomMargin: root.floating && root.atBottom ? 10 : 0
            anchors.leftMargin: root.floating ? 14 : 8
            anchors.rightMargin: root.floating ? 14 : 8

            Row {
                id: left

                anchors.verticalCenter: parent.verticalCenter
                spacing: 8

                BarPill {
                    anchors.verticalCenter: parent.verticalCenter
                    sidePadding: capsule ? 4 : 2

                    BarIcon {
                        tip: "Menu " + Brand.name
                        popup: "menu"

                        Logo {
                            size: 17
                        }
                    }
                }

                Loader {
                    anchors.verticalCenter: parent.verticalCenter
                    active: root.center !== "workspaces"
                    visible: active
                    sourceComponent: workspaces
                }

                Loader {
                    anchors.verticalCenter: parent.verticalCenter
                    active: root.center === "workspaces"
                    visible: active
                    sourceComponent: clock
                }

                WindowTitle {
                    anchors.verticalCenter: parent.verticalCenter
                    maxWidth: Math.max(0, middle.x - x - 24)
                }
            }

            Loader {
                id: middle

                anchors.centerIn: parent
                sourceComponent: root.center === "workspaces" ? workspaces : clock
            }

            Row {
                id: right

                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8

                MediaPill {
                    anchors.verticalCenter: parent.verticalCenter
                    // Computed from the neighbours only: depending on its own row would loop.
                    room: (lane.width - middle.width) / 2 - 56 - tray.width - indicators.width - security.width - system.width
                }

                Tray {
                    id: tray

                    anchors.verticalCenter: parent.verticalCenter
                }

                Indicators {
                    id: indicators

                    anchors.verticalCenter: parent.verticalCenter
                }

                SecurityPill {
                    id: security

                    anchors.verticalCenter: parent.verticalCenter
                }

                SystemPill {
                    id: system

                    anchors.verticalCenter: parent.verticalCenter
                }
            }
        }
    }

    Component {
        id: workspaces

        Workspaces {
            screen: root.screen
        }
    }

    Component {
        id: clock

        ClockPill {}
    }
}
