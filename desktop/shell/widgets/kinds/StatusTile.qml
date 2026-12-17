import QtQuick
import qs.services
import qs.components

// State of one protection or service: coloured glyph, name, state in words.
Tile {
    id: root

    property string symbol: "info"
    property string name: ""
    property string status: ""
    property color tone: Theme.fg
    property bool clickable: false
    signal activated

    Icon {
        id: mark

        anchors.verticalCenter: parent.verticalCenter
        name: root.symbol
        size: Math.max(20, Math.min(34, root.body.height * 0.7))
        weight: 1.5
        color: root.tone
    }

    Column {
        anchors.left: mark.right
        anchors.leftMargin: 14
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2

        Txt {
            width: parent.width
            kind: "caption"
            text: root.name
        }

        Txt {
            width: parent.width
            size: 14
            font.weight: Font.DemiBold
            wrapMode: root.body.height > 52 ? Text.Wrap : Text.NoWrap
            maximumLineCount: 2
            text: root.status
        }
    }

    MouseArea {
        parent: root
        anchors.fill: parent
        enabled: root.clickable
        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: root.activated()
    }
}
