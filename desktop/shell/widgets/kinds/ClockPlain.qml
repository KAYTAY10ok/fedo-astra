import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    readonly property bool dated: option("date") === true && body.height > 46

    SecondHand {
        active: root.live && root.option("seconds") === true
    }

    Column {
        anchors.centerIn: parent
        spacing: 2

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 6

            Txt {
                id: big

                size: Math.round(Math.max(18, Math.min((root.body.height - (root.dated ? 22 : 0)) * 0.84, root.body.width / (root.option("seconds") === true ? 3.5 : 2.8))))
                font.weight: Font.Light
                font.letterSpacing: -1
                text: Clock.time
            }

            Txt {
                visible: root.option("seconds") === true
                anchors.baseline: big.baseline
                size: Math.round(big.size * 0.34)
                color: Theme.muted
                text: Clock.seconds
            }
        }

        Txt {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.dated
            width: Math.min(implicitWidth, root.body.width)
            color: Theme.fgDim
            text: Clock.longDate
        }
    }
}
