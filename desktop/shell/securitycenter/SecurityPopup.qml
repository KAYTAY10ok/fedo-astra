pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import qs.popups

PopupSurface {
    id: root

    name: "security"
    cardWidth: 412
    cardHeight: Math.min(maxCardHeight, column.implicitHeight + padding * 2)
    Component.onCompleted: {
        Security.refresh();
        Security.lastCut = null;
    }

    Scroller {
        anchors.fill: parent
        contentHeight: column.implicitHeight

        Column {
            id: column

            width: parent.width - (column.implicitHeight > root.maxCardHeight - root.padding * 2 ? 12 : 0)
            spacing: 16

            PanelTitle {
                text: "Sécurité"
                page: "security"
            }

            Column {
                width: parent.width
                visible: Security.alerts.length > 0
                spacing: 6

                Repeater {
                    model: Security.alerts

                    Banner {
                        required property var modelData

                        width: column.width
                        kind: modelData.kind
                        text: modelData.text
                    }
                }
            }

            CutControl {
                width: parent.width
            }

            Column {
                width: parent.width
                spacing: 8

                Txt {
                    kind: "label"
                    text: "Niveau"
                }

                LevelChooser {
                    width: parent.width
                }
            }

            Column {
                width: parent.width
                spacing: 4

                Txt {
                    kind: "label"
                    text: "VPN"
                }

                VpnPanel {
                    width: parent.width
                }

                ListRow {
                    visible: Net.available
                    width: parent.width
                    clickable: false
                    icon: "offline"
                    title: "Mode hors ligne"
                    detail: "Suspend NetworkManager, réversible sans mot de passe"

                    Toggle {
                        anchors.verticalCenter: parent.verticalCenter
                        label: "Mode hors ligne"
                        checked: !Net.networkingEnabled
                        enabled: !Cli.isBusy("networking") && !Security.cut
                        onToggled: on => Net.setNetworking(!on)
                    }
                }
            }

            Column {
                width: parent.width
                spacing: 8

                Txt {
                    kind: "label"
                    text: "Connexions en cours"
                }

                ConnectionList {
                    width: parent.width
                }
            }
        }
    }
}
