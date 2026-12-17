pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components

// Session actions over a dimmed, blurred screen. Destructive ones ask for a second press.
PanelWindow {
    id: root

    property bool up: false
    property int index: 0
    property int armed: -1

    function trigger(i: int): void {
        const action = Session.actions[i];
        index = i;
        if (action.confirm && armed !== i) {
            armed = i;
            return;
        }
        Session.run(action.id);
    }

    PointerGuard {
        id: pointer
    }

    screen: Ui.screen
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-popup"
    WlrLayershell.keyboardFocus: up ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    Component.onCompleted: up = Qt.binding(() => Ui.active === "power")

    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.veil
        opacity: root.up ? 1 : 0

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }

        MouseArea {
            anchors.fill: parent
            onClicked: Ui.close()
        }
    }

    Column {
        anchors.centerIn: parent
        spacing: 40
        opacity: root.up ? 1 : 0
        scale: root.up ? 1 : 0.97

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }

        Behavior on scale {
            NumberAnimation {
                duration: Theme.slow
                easing.type: Easing.OutCubic
            }
        }

        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 14

            Avatar {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 84
                height: 84
            }

            Txt {
                anchors.horizontalCenter: parent.horizontalCenter
                kind: "title"
                text: Brand.fullName || Brand.user
            }

            Txt {
                anchors.horizontalCenter: parent.horizontalCenter
                kind: "dim"
                text: Clock.longDate + ", " + Clock.time
            }
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 18

            Repeater {
                model: Session.actions

                Item {
                    id: choice

                    required property var modelData
                    required property int index
                    readonly property bool current: root.index === index
                    readonly property bool asking: root.armed === index

                    width: 128
                    height: 142
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.label

                    Rectangle {
                        id: face

                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 92
                        height: 92
                        radius: Theme.radiusPanel + 6
                        color: choice.asking ? Theme.danger : choice.current ? Theme.accent : Theme.card
                        border.width: 1
                        border.color: choice.current ? "transparent" : Theme.line

                        Behavior on color {
                            ColorAnimation {
                                duration: Theme.fast
                            }
                        }

                        Icon {
                            anchors.centerIn: parent
                            name: choice.modelData.icon
                            size: 34
                            weight: 1.5
                            color: choice.asking ? "#160505" : choice.current ? Theme.accentFg : Theme.fg
                        }
                    }

                    Txt {
                        anchors.top: face.bottom
                        anchors.topMargin: 12
                        anchors.horizontalCenter: parent.horizontalCenter
                        font.weight: choice.current ? Font.DemiBold : Font.Normal
                        color: choice.asking ? Theme.danger : Theme.fg
                        text: choice.asking ? "Confirmer ?" : choice.modelData.label
                    }

                    MouseArea {
                        id: area

                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onPositionChanged: mouse => {
                            if (pointer.moved(area, mouse) && root.index !== choice.index) {
                                root.index = choice.index;
                                root.armed = -1;
                            }
                        }
                        onClicked: root.trigger(choice.index)
                    }
                }
            }
        }

        Txt {
            anchors.horizontalCenter: parent.horizontalCenter
            kind: "caption"
            text: "← → pour choisir · Entrée pour valider · Échap pour annuler"
        }
    }

    Item {
        focus: true
        Keys.onPressed: event => {
            const n = Session.actions.length;
            const letter = Session.actions.findIndex(a => a.key === event.text.toUpperCase());
            event.accepted = true;
            if (event.key === Qt.Key_Escape) {
                if (root.armed >= 0)
                    root.armed = -1;
                else
                    Ui.close();
            } else if (event.key === Qt.Key_Left || event.key === Qt.Key_Backtab) {
                root.index = (root.index + n - 1) % n;
                root.armed = -1;
            } else if (event.key === Qt.Key_Right || event.key === Qt.Key_Tab) {
                root.index = (root.index + 1) % n;
                root.armed = -1;
            } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
                root.trigger(root.index);
            } else if (letter >= 0) {
                root.trigger(letter);
            }
        }
    }
}
