pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// macOS-like control centre: the settings used every day, one click away.
PopupSurface {
    id: root

    name: "quick"
    cardWidth: 396
    padding: 14
    Component.onCompleted: {
        Security.loadVpns();
        Battery.probeProfiles();
    }

    component Tile: Rectangle {
        id: tile

        property string icon: ""
        property string title: ""
        property string detail: ""
        property bool on: false
        property string popup: ""
        signal toggled

        width: (root.cardWidth - root.padding * 2 - 10) / 2
        height: 62
        radius: Theme.radiusCard
        color: Theme.card
        border.width: 1
        border.color: Theme.line

        MouseArea {
            id: area

            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: tile.popup !== "" ? Ui.open(tile.popup, root.screen, Ui.anchorX) : tile.toggled()
        }

        HoverFill {
            area: area
        }

        IconButton {
            id: button

            x: 12
            anchors.verticalCenter: parent.verticalCenter
            size: 36
            filled: !tile.on
            active: tile.on
            icon: tile.icon
            tip: tile.title
            onClicked: tile.toggled()
        }

        Column {
            anchors.left: button.right
            anchors.leftMargin: 11
            anchors.right: parent.right
            anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2

            Txt {
                width: parent.width
                font.weight: Font.DemiBold
                text: tile.title
            }

            Txt {
                width: parent.width
                kind: "caption"
                text: tile.detail
            }
        }
    }

    Column {
        width: parent.width
        spacing: 10

        Grid {
            columns: 2
            spacing: 10

            Tile {
                visible: Net.wifi !== null
                icon: Net.wifiEnabled ? "wifi" : "wifi-off"
                title: "Wi-Fi"
                detail: !Net.wifiEnabled ? "Désactivé" : Net.current ? Net.current.name : "Non connecté"
                on: Net.wifiEnabled
                popup: "network"
                onToggled: Net.setWifi(!Net.wifiEnabled)
            }

            Tile {
                visible: Bt.available
                icon: Bt.icon
                title: "Bluetooth"
                detail: !Bt.enabled ? "Désactivé" : Bt.connected.length > 0 ? Bt.connected[0].name : "Aucun appareil"
                on: Bt.enabled
                popup: "bluetooth"
                onToggled: Bt.setEnabled(!Bt.enabled)
            }

            Tile {
                readonly property string target: Security.vpn.active ? Security.vpn.name : Security.vpns.length > 0 ? Security.vpns[0].name : ""

                visible: target !== ""
                icon: "key"
                title: "VPN"
                detail: Cli.isBusy("vpn-" + target) ? "En cours…" : Security.vpn.active ? Security.vpn.name : "Inactif"
                on: Security.vpn.active === true
                onToggled: Security.setVpn(target, !Security.vpn.active)
            }

            Tile {
                icon: Notifs.dnd ? "bell-off" : "bell"
                title: "Ne pas déranger"
                detail: Notifs.dnd ? "Activé" : "Désactivé"
                on: Notifs.dnd
                onToggled: Notifs.setDnd(!Notifs.dnd)
            }

            Tile {
                icon: "contrast"
                title: "Apparence"
                detail: Theme.dark ? "Sombre" : "Claire"
                on: Theme.dark
                onToggled: Cli.noctis(["theme", "set-scheme", Theme.dark ? "light" : "dark"], null, { key: "scheme", title: "Apparence" })
            }

            Tile {
                icon: Security.icon
                title: "Sécurité"
                detail: Security.levelName
                on: Security.level !== "daily"
                popup: "security"
                onToggled: Ui.open("security", root.screen, Ui.anchorX)
            }
        }

        Card {
            width: parent.width
            padding: 14
            visible: Audio.available || Brightness.available
            implicitHeight: levels.implicitHeight + 28

            Column {
                id: levels

                width: parent.width
                spacing: 12

                component Level: Row {
                    id: level

                    property string icon: ""
                    property string tip: ""
                    property real value: 0
                    property real limit: 1
                    signal moved(real v)
                    signal pressed

                    width: parent.width
                    spacing: 10

                    IconButton {
                        size: 26
                        iconSize: 18
                        icon: level.icon
                        tip: level.tip
                        onClicked: level.pressed()
                    }

                    Slide {
                        width: parent.width - 36
                        anchors.verticalCenter: parent.verticalCenter
                        to: level.limit
                        step: 0.01
                        label: level.tip
                        value: level.value
                        onMoved: v => level.moved(v)
                    }
                }

                Level {
                    visible: Audio.available
                    icon: Audio.icon
                    tip: "Volume"
                    limit: Math.max(1, Audio.limit)
                    value: Audio.muted ? 0 : Audio.volume
                    onMoved: v => Audio.setVolume(Audio.sink, v)
                    onPressed: Audio.toggleMute(Audio.sink)
                }

                Level {
                    visible: Brightness.available
                    icon: "sun"
                    tip: "Luminosité"
                    value: Brightness.value
                    onMoved: v => Brightness.set(v)
                    onPressed: Brightness.set(Brightness.value > 0.5 ? 0.3 : 1)
                }
            }
        }

        Card {
            width: parent.width
            padding: 12
            visible: Media.active
            implicitHeight: player.implicitHeight + 24

            Player {
                id: player

                width: parent.width
                compact: true
            }
        }

        Segmented {
            visible: Battery.profilesAvailable
            width: parent.width
            stretch: true
            options: Battery.profiles
            value: Battery.profile
            onChosen: id => Battery.setProfile(id)
        }

        Row {
            width: parent.width
            spacing: 10

            Btn {
                width: (parent.width - 10) / 2
                icon: "widgets"
                text: "Widgets"
                onClicked: Ui.editDesktopWidgets()
            }

            Btn {
                width: (parent.width - 10) / 2
                icon: "gear"
                text: "Tous les réglages"
                onClicked: Ui.openSettings("")
            }
        }
    }
}
