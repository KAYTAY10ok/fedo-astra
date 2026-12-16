pragma ComponentBehavior: Bound
import QtQuick
import qs.services

// Weather from Open-Meteo. Explains what is sent before the user turns it on.
Item {
    id: root

    property bool forecast: true
    property bool held: false
    readonly property bool wanted: visible && Weather.enabled

    implicitHeight: Weather.enabled ? on.implicitHeight : off.implicitHeight
    onWantedChanged: sync()
    Component.onCompleted: sync()
    Component.onDestruction: {
        if (held)
            Weather.users--;
    }

    function sync(): void {
        if (wanted === held)
            return;
        held = wanted;
        Weather.users += held ? 1 : -1;
    }

    Column {
        id: off

        visible: !Weather.enabled
        width: parent.width
        spacing: 10

        Row {
            spacing: 8

            Icon {
                name: "cloud-sun"
                size: 18
                color: Theme.fgDim
            }

            Txt {
                kind: "heading"
                text: "Météo"
            }

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                kind: "label"
                text: "Service Internet"
            }
        }

        Txt {
            width: parent.width
            wrapMode: Text.Wrap
            kind: "caption"
            text: "Désactivée. Si vous l'activez, le nom de la ville est envoyé à Open-Meteo en HTTPS ; aucune localisation automatique."
        }

        Row {
            spacing: 8

            Field {
                id: city

                width: root.width - enable.width - 8
                placeholder: "Votre ville"
                onAccepted: text => Weather.enable(text)
            }

            Btn {
                id: enable

                text: "Activer"
                busy: Weather.loading
                enabled: city.text.trim() !== "" && !busy
                onClicked: Weather.enable(city.text)
            }
        }

        Txt {
            visible: Weather.error !== ""
            kind: "caption"
            color: Theme.danger
            text: Weather.error
        }
    }

    Column {
        id: on

        visible: Weather.enabled
        width: parent.width
        spacing: 12

        Item {
            width: parent.width
            height: 46

            Icon {
                id: sky

                anchors.verticalCenter: parent.verticalCenter
                name: Weather.now ? Weather.now.sky.icon : "cloud"
                size: 38
                weight: 1.3
            }

            Column {
                anchors.left: sky.right
                anchors.leftMargin: 12
                anchors.right: degrees.left
                anchors.verticalCenter: parent.verticalCenter

                Txt {
                    width: parent.width
                    font.weight: Font.DemiBold
                    text: Weather.place ? Weather.place.name : ""
                }

                Txt {
                    width: parent.width
                    kind: "caption"
                    text: Weather.error !== "" ? Weather.error : Weather.now ? Weather.now.sky.text + " · " + Weather.now.wind + " km/h" : "Chargement…"
                }
            }

            Txt {
                id: degrees

                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                kind: "title"
                size: 30
                font.weight: Font.Light
                text: Weather.now ? Weather.now.temperature + "°" : ""
            }
        }

        Row {
            visible: root.forecast && Weather.days.length > 0
            width: parent.width

            Repeater {
                model: Weather.days

                Column {
                    id: day

                    required property var modelData

                    width: root.width / 5
                    spacing: 4

                    Txt {
                        anchors.horizontalCenter: parent.horizontalCenter
                        kind: "caption"
                        text: Clock.capital(new Date(day.modelData.date + "T12:00:00").toLocaleDateString(Clock.locale, "ddd"))
                    }

                    Icon {
                        anchors.horizontalCenter: parent.horizontalCenter
                        name: day.modelData.sky.icon
                        size: 18
                    }

                    Txt {
                        anchors.horizontalCenter: parent.horizontalCenter
                        kind: "mono"
                        size: 11
                        text: day.modelData.max + "° " + day.modelData.min + "°"
                    }
                }
            }
        }

        Row {
            spacing: 8

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                kind: "caption"
                color: Theme.muted
                text: "Open-Meteo, service Internet"
            }

            Btn {
                kind: "ghost"
                size: 22
                text: "Désactiver"
                onClicked: Weather.disable()
            }
        }
    }
}
