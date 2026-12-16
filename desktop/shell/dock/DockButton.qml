import QtQuick
import qs.services
import qs.components

// Shell action in the dock, drawn as a glyph on a neutral tile.
Item {
    id: root

    required property var dock
    required property string icon
    property string tip: ""
    signal activated

    width: dock.unit
    height: dock.unit
    Accessible.role: Accessible.Button
    Accessible.name: tip

    Rectangle {
        anchors.centerIn: parent
        width: root.dock.unit * 0.86
        height: width
        radius: width * 0.26
        color: Theme.card
        border.width: 1
        border.color: Theme.line

        HoverFill {
            area: area
        }

        Icon {
            anchors.centerIn: parent
            name: root.icon
            size: root.dock.unit * 0.44
        }
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.activated()
    }

    Tip {
        text: root.tip
        shown: area.containsMouse
        above: true
    }
}
