import QtQuick
import qs.services
import qs.components

// One big number with its recent history.
Tile {
    id: root

    property string value: ""
    property string detail: ""
    property var history: []
    property var secondHistory: []
    property real ceiling: 1
    // Smallest full scale used when `ceiling` is 0 (automatic).
    property real floor: 1
    property bool ready: true
    property string missing: "Aucun capteur disponible"
    readonly property bool graphed: ready && option("graph") === true && body.height - number.height >= 20

    Txt {
        id: number

        width: parent.width
        visible: root.ready
        size: Math.round(Math.max(16, Math.min(46, root.body.height * (root.option("graph") === true ? 0.42 : 0.5), root.body.width / 5.6)))
        font.weight: Font.Light
        font.letterSpacing: -0.5
        text: root.value
    }

    Txt {
        id: small

        visible: root.ready && root.detail !== "" && (root.graphed ? root.body.height - number.height >= 52 : root.body.height - number.height >= 14)
        anchors.top: number.bottom
        width: parent.width
        kind: "caption"
        text: root.detail
    }

    Spark {
        visible: root.graphed
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.top: small.visible ? small.bottom : number.bottom
        anchors.topMargin: 6
        values: root.graphed ? root.history : []
        max: root.ceiling
        floor: root.floor
    }

    Spark {
        visible: root.graphed && root.secondHistory.length > 0
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.top: small.visible ? small.bottom : number.bottom
        anchors.topMargin: 6
        values: root.graphed ? root.secondHistory : []
        max: root.ceiling
        floor: root.floor
        filled: false
        color: Theme.muted
    }

    Txt {
        anchors.fill: parent
        visible: !root.ready
        wrapMode: Text.Wrap
        kind: "caption"
        verticalAlignment: Text.AlignVCenter
        text: root.missing
    }
}
