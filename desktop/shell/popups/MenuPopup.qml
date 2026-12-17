pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

PopupSurface {
    id: root

    name: "menu"
    cardWidth: 264
    padding: 8

    // The launcher may have been left in clipboard mode.
    function openApps(): void {
        Ui.launcherMode = "apps";
        Ui.open("launcher", root.screen, -1);
    }

    Column {
        width: parent.width
        spacing: 2

        Item {
            width: parent.width
            height: 64

            Avatar {
                x: 8
                anchors.verticalCenter: parent.verticalCenter
                width: 42
                height: 42
            }

            Column {
                x: 62
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2

                Txt {
                    kind: "heading"
                    width: 170
                    text: Brand.fullName || Brand.user
                }

                Txt {
                    kind: "caption"
                    width: 170
                    text: Brand.name + (ShellState.profileName ? " · " + ShellState.profileName : "")
                }
            }
        }

        Repeater {
            model: [
                { icon: "apps", title: "Applications", run: () => root.openApps() },
                { icon: "overview", title: "Vue d'ensemble", run: () => Ui.open("overview", root.screen, -1) },
                { icon: "image", title: "Fonds d'écran", run: () => Ui.open("wallpapers", root.screen, -1) },
                { icon: "widgets", title: "Disposer les widgets", run: () => Ui.editDesktopWidgets() },
                { icon: "gear", title: "Réglages…", run: () => Ui.openSettings("") },
                null,
                { icon: "lock", title: "Verrouiller", run: () => Session.run("lock") },
                { icon: "power", title: "Session…", run: () => Ui.open("power", root.screen, -1) }
            ]

            Loader {
                id: line

                required property var modelData

                width: parent.width
                sourceComponent: modelData ? action : separator

                Component {
                    id: action

                    ListRow {
                        implicitHeight: 36
                        icon: line.modelData.icon
                        title: line.modelData.title
                        onClicked: line.modelData.run()
                    }
                }

                Component {
                    id: separator

                    Item {
                        implicitHeight: 9

                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            x: 10
                            width: parent.width - 20
                            height: 1
                            color: Theme.line
                        }
                    }
                }
            }
        }
    }
}
