import QtQuick
import qs.services
import qs.components

PopupSurface {
    id: root

    name: "battery"
    cardWidth: 372

    Column {
        width: parent.width
        spacing: 14

        PanelTitle {
            text: "Énergie"
            page: "power"
        }

        Txt {
            visible: !Battery.present
            width: parent.width
            wrapMode: Text.Wrap
            kind: "dim"
            text: "Aucune batterie détectée : l'ordinateur est alimenté par le secteur."
        }

        Row {
            visible: Battery.present
            width: parent.width
            spacing: 18

            Gauge {
                size: 84
                value: Battery.level
                color: Battery.low ? Theme.danger : Theme.accent
            }

            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4

                Txt {
                    kind: "heading"
                    text: Battery.charging ? "Branché" : "Sur batterie"
                }

                Txt {
                    kind: "dim"
                    text: Battery.statusText
                }

                Txt {
                    kind: "dim"
                    visible: Battery.watts > 0
                    text: Battery.watts.toFixed(1).replace(".", ",") + " W"
                }
            }
        }

        PowerProfileChooser {
            width: parent.width
        }
    }
}
