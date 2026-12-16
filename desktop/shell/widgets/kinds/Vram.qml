import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    readonly property var gpu: SysInfo.gpu
    readonly property bool ready: gpu !== null && gpu.vramTotal > 0 && gpu.vramUsed !== null

    icon: "ram"
    title: "Mémoire graphique"
    note: ready ? Units.percent(gpu.vramUsed / gpu.vramTotal) : ""

    Monitor {
        topics: ["gpu"]
        active: root.live
    }

    Column {
        visible: root.ready
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        spacing: 9

        Txt {
            size: 18
            font.weight: Font.Light
            text: root.ready ? Units.bytes(root.gpu.vramUsed) + " / " + Units.bytes(root.gpu.vramTotal) : ""
        }

        Meter {
            width: parent.width
            value: root.ready ? root.gpu.vramUsed / root.gpu.vramTotal : 0
        }
    }

    Txt {
        anchors.fill: parent
        visible: !root.ready
        wrapMode: Text.Wrap
        kind: "caption"
        verticalAlignment: Text.AlignVCenter
        text: "La carte graphique n'indique pas sa mémoire."
    }
}
