import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    icon: "bolt"
    title: "Batterie"
    note: Battery.present && Battery.watts > 0.05 ? Battery.watts.toFixed(1).replace(".", ",") + " W" : ""

    Column {
        visible: Battery.present
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        spacing: 8

        Row {
            width: parent.width
            spacing: 12

            Txt {
                id: level

                size: 24
                font.weight: Font.Light
                text: Units.percent(Battery.level)
            }

            Txt {
                anchors.baseline: level.baseline
                width: parent.width - level.width - 12
                kind: "caption"
                text: Battery.statusText
            }
        }

        Meter {
            width: parent.width
            value: Battery.level
            fill: Battery.low ? Theme.danger : Theme.accent
        }
    }

    Txt {
        anchors.fill: parent
        visible: !Battery.present
        kind: "caption"
        text: "Cette machine n'a pas de batterie."
    }
}
