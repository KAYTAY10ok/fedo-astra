pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components
import "steps.js" as Steps
// The steps are loaded by name; this import is what makes Quickshell register their directory.
import "steps"

// First-start assistant. Each step applies its choice as soon as it is made, so that leaving at
// any moment loses nothing. "noctis welcome" remembers that it has been seen.
FloatingWindow {
    id: root

    property int index: 0
    property int furthest: 0
    readonly property var step: Steps.STEPS[index]
    readonly property bool first: index === 0
    readonly property bool last: index === Steps.STEPS.length - 1

    title: "Bienvenue"
    onStepChanged: view.open()
    implicitWidth: 1080
    implicitHeight: 740
    minimumSize: Qt.size(820, 560)
    color: "transparent"
    visible: Ui.welcomeOpen
    // Closing the window is a way to skip the assistant, not a reason to show it at every login.
    onClosed: finish()
    Component.onCompleted: {
        // Chosen once: a window must not change size when the focus moves to another screen.
        const screen = Ui.focusedScreen;
        if (screen) {
            implicitWidth = Math.min(1080, screen.width - 120);
            implicitHeight = Math.min(740, screen.height - 140);
        }
    }

    function go(to: int): void {
        index = Math.max(0, Math.min(Steps.STEPS.length - 1, to));
        furthest = Math.max(furthest, index);
    }

    function finish(): void {
        // shell.qml tells the CLI when the preference changes; it does not when the assistant is run again.
        if (Prefs.get("welcomeDone") === true)
            Cli.noctis(["welcome", "done"], null, { silent: true });
        Prefs.set("welcomeDone", true);
        Ui.welcomeOpen = false;
    }

    FocusScope {
        anchors.fill: parent
        focus: true
        Keys.onPressed: event => {
            if (event.modifiers & Qt.AltModifier && (event.key === Qt.Key_Left || event.key === Qt.Key_Right)) {
                root.go(root.index + (event.key === Qt.Key_Right ? 1 : -1));
                event.accepted = true;
            }
        }

        Rectangle {
            anchors.fill: parent
            color: Theme.alpha(Theme.bg, Math.max(0.88, Theme.panelOpacity))
        }

        Item {
            id: rail

            x: root.first ? -width : 0
            width: 232
            height: parent.height
            opacity: root.first ? 0 : 1
            enabled: !root.first

            Behavior on x {
                NumberAnimation {
                    duration: Theme.slow
                    easing.type: Easing.OutCubic
                }
            }

            Behavior on opacity {
                NumberAnimation {
                    duration: Theme.slow
                }
            }

            Row {
                x: 24
                y: 26
                spacing: 11

                Logo {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 26
                }

                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    kind: "heading"
                    text: Brand.name
                }
            }

            Column {
                x: 14
                y: 84
                width: parent.width - 28
                spacing: 2

                Repeater {
                    model: Steps.STEPS.slice(1)

                    ListRow {
                        id: entry

                        required property var modelData
                        required property int index
                        readonly property int at: index + 1

                        width: parent.width
                        implicitHeight: 38
                        icon: modelData.icon
                        iconColor: selected ? Theme.fg : Theme.fgDim
                        title: modelData.name
                        selected: at === root.index
                        opacity: at <= root.furthest ? 1 : 0.55
                        onClicked: root.go(at)

                        Icon {
                            visible: entry.at < root.furthest && !entry.selected
                            name: "check"
                            size: 14
                            color: Theme.muted
                        }
                    }
                }
            }

            Rectangle {
                anchors.right: parent.right
                width: 1
                height: parent.height
                color: Theme.line
            }
        }

        Loader {
            id: view

            function open(): void {
                setSource("steps/" + root.step.file + ".qml", root.step.title ? { title: root.step.title, detail: root.step.detail } : {});
            }

            x: root.first ? 0 : rail.width
            width: parent.width - x
            anchors.top: parent.top
            anchors.bottom: foot.top
            opacity: status === Loader.Ready ? 1 : 0
            Component.onCompleted: open()

            Behavior on opacity {
                NumberAnimation {
                    duration: Theme.normal
                }
            }

            Connections {
                target: view.item
                ignoreUnknownSignals: true

                function onAdvance(): void {
                    root.go(root.index + 1);
                }

                function onFinish(): void {
                    root.finish();
                }
            }
        }

        Item {
            id: foot

            x: view.x
            width: view.width
            anchors.bottom: parent.bottom
            height: root.first ? 0 : 70
            visible: !root.first

            Rectangle {
                width: parent.width
                height: 1
                color: Theme.line
            }

            Btn {
                anchors.left: parent.left
                anchors.leftMargin: 24
                anchors.verticalCenter: parent.verticalCenter
                visible: !root.last
                kind: "ghost"
                text: "Passer le reste"
                onClicked: root.finish()
            }

            Row {
                anchors.right: parent.right
                anchors.rightMargin: 24
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10

                Btn {
                    text: "Précédent"
                    onClicked: root.go(root.index - 1)
                }

                Btn {
                    kind: "primary"
                    text: root.last ? "Commencer à utiliser " + Brand.name : "Continuer"
                    onClicked: {
                        if (root.last)
                            root.finish();
                        else
                            root.go(root.index + 1);
                    }
                }
            }
        }
    }
}
