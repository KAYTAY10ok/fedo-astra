pragma ComponentBehavior: Bound
import QtQuick
import Quickshell.Networking
import qs.services
import qs.components

// Wired links and Wi-Fi networks; shared by the popover and the settings window.
Column {
    id: root

    property int limit: 8
    property bool scanning: true

    spacing: 10
    Component.onCompleted: Net.scan(scanning)
    Component.onDestruction: Net.scan(false)

    Banner {
        visible: !Net.available
        width: parent.width
        kind: "warning"
        text: "NetworkManager ne répond pas : l'état du réseau est inconnu."
    }

    Banner {
        visible: Security.cut
        width: parent.width
        kind: "danger"
        text: "Les communications sont coupées. Rétablissez-les depuis le centre de sécurité."
    }

    Column {
        width: parent.width
        visible: Net.wired.length > 0
        spacing: 2

        Txt {
            kind: "label"
            text: "Filaire"
            bottomPadding: 4
        }

        Repeater {
            model: Net.wired

            ListRow {
                id: link

                required property var modelData

                width: root.width
                clickable: false
                icon: "ethernet"
                title: modelData.connection || "Ethernet"
                detail: modelData.device + " · " + (modelData.connected ? "connecté" : modelData.state === "unavailable" ? "câble débranché" : "déconnecté")

                Toggle {
                    anchors.verticalCenter: parent.verticalCenter
                    label: "Lien " + link.modelData.device
                    checked: link.modelData.connected
                    enabled: link.modelData.state !== "unavailable" && !Cli.isBusy("link-" + link.modelData.device)
                    onToggled: on => Net.setLink(link.modelData.device, on)
                }
            }
        }
    }

    Item {
        width: parent.width
        height: 24
        visible: Net.wifi !== null

        Txt {
            anchors.verticalCenter: parent.verticalCenter
            kind: "label"
            text: "Wi-Fi"
        }

        Toggle {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            label: "Wi-Fi"
            checked: Net.wifiEnabled
            enabled: Networking.wifiHardwareEnabled
            onToggled: on => Net.setWifi(on)
        }
    }

    Txt {
        visible: Net.wifi !== null && !Networking.wifiHardwareEnabled
        kind: "dim"
        width: parent.width
        wrapMode: Text.Wrap
        text: "Le Wi-Fi est désactivé par un interrupteur matériel ou par rfkill."
    }

    Txt {
        visible: Net.available && Net.wifi === null && Net.wired.length === 0
        kind: "dim"
        text: "Aucune carte réseau détectée."
    }

    Column {
        width: parent.width
        visible: Net.wifi !== null && Net.wifiEnabled
        spacing: 2

        Repeater {
            model: Net.networks.slice(0, root.limit)

            Column {
                id: entry

                required property var modelData
                readonly property bool asking: Net.passwordFor === modelData.name
                readonly property bool joining: Net.connecting === modelData.name || modelData.stateChanging

                width: root.width

                ListRow {
                    width: parent.width
                    selected: entry.modelData.connected
                    icon: entry.modelData.signalStrength > 0.6 ? "wifi" : entry.modelData.signalStrength > 0.3 ? "wifi-mid" : "wifi-low"
                    title: entry.modelData.name
                    detail: entry.modelData.connected ? "Connecté" : entry.joining ? "Connexion…" : entry.modelData.known ? "Enregistré" : ""
                    onClicked: {
                        if (entry.modelData.connected)
                            entry.modelData.disconnect();
                        else if (entry.asking)
                            Net.passwordFor = "";
                        else
                            Net.connectTo(entry.modelData);
                    }

                    Spinner {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: entry.joining
                        size: 15
                    }

                    Icon {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: Net.isSecure(entry.modelData)
                        name: "lock"
                        size: 14
                        color: Theme.fgDim
                    }

                    IconButton {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: entry.modelData.known
                        size: 26
                        icon: "trash"
                        tip: "Oublier ce réseau"
                        onClicked: entry.modelData.forget()
                    }
                }

                Item {
                    width: parent.width
                    height: entry.asking ? form.implicitHeight + 14 : 0
                    visible: entry.asking
                    clip: true

                    Column {
                        id: form

                        x: 8
                        y: 6
                        width: parent.width - 16
                        spacing: 8

                        Txt {
                            visible: Net.isEnterprise(entry.modelData)
                            width: parent.width
                            wrapMode: Text.Wrap
                            kind: "caption"
                            text: "Ce réseau d'entreprise demande un identifiant : créez la connexion avec l'éditeur de NetworkManager."
                        }

                        Row {
                            visible: !Net.isEnterprise(entry.modelData)
                            spacing: 8

                            Field {
                                id: password

                                width: form.width - join.width - 8
                                secret: true
                                placeholder: "Mot de passe"
                                invalid: Net.lastError !== ""
                                onAccepted: join.clicked()
                                onVisibleChanged: {
                                    if (visible)
                                        input.forceActiveFocus();
                                }
                                Component.onCompleted: {
                                    if (entry.asking)
                                        input.forceActiveFocus();
                                }
                            }

                            Btn {
                                id: join

                                kind: "primary"
                                text: "Connecter"
                                busy: Net.connecting === entry.modelData.name
                                enabled: password.text.length >= 8 && !busy
                                onClicked: {
                                    if (password.text.length >= 8)
                                        Net.join(entry.modelData.name, password.text);
                                }
                            }
                        }

                        Txt {
                            visible: Net.lastError !== ""
                            width: parent.width
                            wrapMode: Text.Wrap
                            kind: "caption"
                            color: Theme.danger
                            text: Net.lastError
                        }
                    }
                }
            }
        }

        Txt {
            visible: Net.networks.length === 0
            kind: "dim"
            text: "Recherche de réseaux…"
        }
    }
}
