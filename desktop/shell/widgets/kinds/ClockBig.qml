import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    readonly property bool dated: option("date") === true && body.height > 90
    readonly property string digits: option("seconds") === true ? Clock.time + ":" + Clock.seconds : Clock.time

    inset: Math.round(Math.min(width, height) * 0.13)

    SecondHand {
        active: root.live && root.option("seconds") === true
    }

    Column {
        anchors.centerIn: parent
        spacing: Math.round(root.body.height * 0.1)

        PixelText {
            id: pixels

            anchors.horizontalCenter: parent.horizontalCenter
            text: root.digits
            cell: Math.max(2, Math.floor(Math.min(root.body.width / cells(root.digits), (root.body.height - (root.dated ? root.body.height * 0.1 + 18 : 0)) / 5)))
            gap: root.option("grid") === true ? Math.max(1, Math.round(cell * 0.16)) : 0
        }

        Txt {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.dated
            size: 13
            color: Theme.fgDim
            text: Clock.longDate
        }
    }
}
